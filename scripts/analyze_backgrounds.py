"""Screen ASDID ZIPs for controlled, light neutral backgrounds; never change dataset/."""
import argparse
import csv
import html
import io
import json
import random
import zipfile
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps
from tqdm import tqdm

ROOT = Path(__file__).resolve().parent.parent
CLASSES = {'healthy': 'saudavel', 'soybean_rust': 'ferrugem_asiatica', 'target_spot': 'mancha_alvo'}
EXTENSIONS = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp'}


def inspect_image(raw, size, saturation, brightness, edge_min, area_min):
    with Image.open(io.BytesIO(raw)) as im:
        # JPEG decoder can reduce work before full decoding.
        im.draft('RGB', (size * 2, size * 2))
        im = ImageOps.exif_transpose(im).convert('RGB')
        im.thumbnail((size, size), Image.Resampling.LANCZOS)
        rgb = np.asarray(im)
    h, w = rgb.shape[:2]
    if min(h, w) < 8:
        raise ValueError('Image too small')
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    neutral = ((hsv[:, :, 1] <= saturation) & (hsv[:, :, 2] >= brightness)).astype(np.uint8)
    # Only count neutral pixels connected to an actual image edge.
    n, labels = cv2.connectedComponents(neutral, connectivity=8)
    touching = np.unique(np.concatenate((labels[0], labels[-1], labels[:, 0], labels[:, -1])))
    touching = touching[touching != 0]
    background = np.isin(labels, touching)
    dy, dx = max(1, round(h * .12)), max(1, round(w * .12))
    edge = np.ones((h, w), dtype=bool)
    edge[dy:h-dy, dx:w-dx] = False
    edge_ratio = float(background[edge].mean())
    area_ratio = float(background.mean())
    # Require some non-background content; flag borderline cases for review.
    if edge_ratio >= edge_min and area_min <= area_ratio <= .95:
        status = 'candidata'
    elif edge_ratio >= edge_min * .65 and area_ratio >= area_min * .65 and area_ratio <= .98:
        status = 'revisar'
    else:
        status = 'rejeitada'
    return rgb, edge_ratio, area_ratio, status


def gallery(output, rows, page_size=100):
    pages = []
    for label in CLASSES.values():
        for status in ('candidata', 'revisar', 'rejeitada'):
            group = [r for r in rows if r['classe'] == label and r['status'] == status]
            group.sort(key=lambda r: (-float(r['fracao_borda_neutra']), r['caminho_original']))
            for start in range(0, len(group), page_size):
                name = f'{label}_{status}_{start // page_size + 1}.html'
                pages.append((name, f'{label} / {status} ({start+1}–{min(start+page_size,len(group))} de {len(group)})'))
                cards = []
                for r in group[start:start+page_size]:
                    cards.append(f'<article><img loading="lazy" src="{html.escape(r["miniatura"], quote=True)}"><div>{html.escape(r["caminho_original"])}</div><small>Borda: {float(r["fracao_borda_neutra"]):.1%} | Área: {float(r["fracao_area_neutra"]):.1%}</small></article>')
                (output / name).write_text(page(f'{label} / {status}', '<a href="index.html">Voltar ao índice</a><section>'+''.join(cards)+'</section>'), encoding='utf-8')
    (output / 'index.html').write_text(page('ASDID — revisão de fundos', '<p>Classificação heurística; confira as candidatas e as rejeitadas. A coluna decisao_manual do CSV pode registrar aceitar/rejeitar.</p><ul>'+''.join(f'<li><a href="{p}">{html.escape(t)}</a></li>' for p,t in pages)+'</ul>'), encoding='utf-8')


def page(title, body):
    return f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title><style>body{{font:16px system-ui;margin:24px;background:#f5f5f5;color:#222}}section{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px;margin-top:16px}}article{{background:white;padding:10px;border:1px solid #ddd;overflow-wrap:anywhere}}img{{width:100%;height:180px;object-fit:contain}}small{{color:#555}}li{{margin:8px}}</style><h1>{html.escape(title)}</h1>{body}</html>'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw', type=Path, default=ROOT/'raw')
    p.add_argument('--output', type=Path, default=ROOT/'background_analysis')
    p.add_argument('--size', type=int, default=320)
    p.add_argument('--saturation', type=int, default=60)
    p.add_argument('--brightness', type=int, default=145)
    p.add_argument('--edge-min', type=float, default=.65)
    p.add_argument('--area-min', type=float, default=.20)
    p.add_argument('--limit', type=int, default=0, help='Optional random sample per class; 0 scans all')
    p.add_argument('--seed', type=int, default=42)
    a = p.parse_args()
    if not (64 <= a.size <= 1024 and 0 <= a.saturation <= 255 and 0 <= a.brightness <= 255 and 0 < a.edge_min <= 1 and 0 < a.area_min < .95 and a.limit >= 0):
        p.error('Invalid thresholds, size or limit')
    for source in CLASSES:
        if not (a.raw / f'{source}.zip').is_file():
            p.error(f'Missing archive: {a.raw / (source + ".zip")}')
    if a.output.exists() and any(a.output.iterdir()):
        p.error('Output directory is not empty; choose a new --output')
    (a.output/'thumbs').mkdir(parents=True, exist_ok=True)
    rows, summary = [], {}
    fields = ['classe','arquivo_zip','caminho_original','status','fracao_borda_neutra','fracao_area_neutra','miniatura','decisao_manual','erro']
    rng = random.Random(a.seed)
    with (a.output/'backgrounds.csv').open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for source, label in CLASSES.items():
            counts = Counter()
            with zipfile.ZipFile(a.raw/f'{source}.zip') as z:
                members = sorted((m for m in z.infolist() if not m.is_dir() and Path(m.filename).suffix.lower() in EXTENSIONS and '__MACOSX' not in m.filename.split('/') and not Path(m.filename).name.startswith('.')), key=lambda m:m.filename)
                available = len(members)
                if a.limit:
                    members = rng.sample(members, min(a.limit, available))
                for i, m in enumerate(tqdm(members, desc=label, unit='img'), 1):
                    r = dict(classe=label, arquivo_zip=f'{source}.zip', caminho_original=m.filename, decisao_manual='')
                    try:
                        rgb, edge, area, status = inspect_image(z.read(m), a.size, a.saturation, a.brightness, a.edge_min, a.area_min)
                        thumb = f'thumbs/{label}_{i:05d}.jpg'
                        Image.fromarray(rgb).save(a.output/thumb, quality=80)
                        r.update(status=status, fracao_borda_neutra=f'{edge:.6f}', fracao_area_neutra=f'{area:.6f}', miniatura=thumb)
                    except (OSError, ValueError, SyntaxError, RuntimeError, cv2.error, zipfile.BadZipFile, Image.DecompressionBombError) as e:
                        r.update(status='invalida', erro=str(e))
                    counts[r['status']] += 1
                    writer.writerow(r)
                    rows.append(r)
            summary[label] = {'disponiveis': available, 'examinadas': len(members), **{k: counts[k] for k in ('candidata','revisar','rejeitada','invalida')}}
            print(label, summary[label])
    balanced = min(v['candidata'] for v in summary.values())
    result = {'fonte':'https://doi.org/10.5061/dryad.41ns1rnj3','parametros':{k:v for k,v in vars(a).items() if k not in ('raw','output')},'classes':summary,'candidatas_balanceadas_por_classe_antes_da_revisao':balanced,'total_balanceado_antes_da_revisao':3*balanced}
    (a.output/'summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    gallery(a.output, rows)
    print(f'Potencial balanceado (não validado): {balanced} por classe; {3*balanced} no total.')
    print(f'Galeria: {a.output / "index.html"}')


if __name__ == '__main__':
    main()
