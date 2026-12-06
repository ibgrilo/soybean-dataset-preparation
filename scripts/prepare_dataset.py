"""Prepare a balanced ASDID subset without extracting the source ZIP archives."""
import argparse
import csv
import hashlib
import io
import json
import random
import shutil
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps
from tqdm import tqdm

ROOT = Path(__file__).resolve().parent.parent
CLASSES = {
    'healthy': 'saudavel',
    'soybean_rust': 'ferrugem_asiatica',
    'target_spot': 'mancha_alvo',
}
EXTENSIONS = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp'}


def process(raw, max_side):
    digest = hashlib.sha256(raw).hexdigest()
    try:
        with Image.open(io.BytesIO(raw)) as im:
            im = ImageOps.exif_transpose(im).convert('RGB')
            w, h = im.size
            scale = min(1.0, max_side / max(w, h))
            nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
            rgb = np.asarray(im)
            if (nw, nh) != (w, h):
                rgb = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_AREA)
            pixel_digest = hashlib.sha256(f'{nw}x{nh}:'.encode() + rgb.tobytes()).hexdigest()
            ok, encoded = cv2.imencode('.png', cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR),
                                       [cv2.IMWRITE_PNG_COMPRESSION, 3])
            if not ok:
                raise ValueError('PNG encoding failed')
            return digest, pixel_digest, w, h, nw, nh, encoded.tobytes()
    except (OSError, ValueError, SyntaxError, cv2.error, Image.DecompressionBombError):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=None, help='Images per class (default: 500, or smallest curated class)')
    parser.add_argument('--selection', type=Path, help='CSV of manually approved original images')
    parser.add_argument('--output', type=Path, help='Output directory (default: dataset or dataset_controlled)')
    parser.add_argument('--size', type=int, default=512, help='Maximum side in pixels')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    approved = None
    selection_digest = None
    if args.selection is not None:
        selection_path = args.selection if args.selection.is_absolute() else ROOT / args.selection
        selection_digest = hashlib.sha256(selection_path.read_bytes()).hexdigest()
        approved = {source: set() for source in CLASSES}
        with selection_path.open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            required = {'classe', 'arquivo_zip', 'caminho_original', 'decisao_manual'}
            if not required.issubset(reader.fieldnames or []):
                parser.error('Invalid selection CSV: missing required columns')
            for row in reader:
                if row['decisao_manual'].strip().lower() != 'aceitar':
                    continue
                source = Path(row['arquivo_zip']).stem
                if source not in CLASSES or row['arquivo_zip'] != f'{source}.zip' or CLASSES[source] != row['classe']:
                    parser.error(f'Invalid class/archive mapping: {row}')
                approved[source].add(row['caminho_original'])
        maximum = min(map(len, approved.values()))
        if args.count is None:
            args.count = maximum
        if args.count > maximum:
            parser.error(f'Only {maximum} approved images per class available')
    elif args.count is None:
        args.count = 500
    if min(args.count, args.size, args.workers) < 1:
        parser.error('count, size and workers must be positive')
    raw_dir = ROOT / 'raw'
    output = ROOT / (args.output or Path('dataset_controlled' if approved is not None else 'dataset'))
    output.parent.mkdir(parents=True, exist_ok=True)
    for source in CLASSES:
        if not (raw_dir / f'{source}.zip').is_file():
            raise FileNotFoundError(raw_dir / f'{source}.zip')
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f'{output} is not empty. Move or rename it before running again.')
    cv2.setNumThreads(1)
    rng = random.Random(args.seed)
    seen_raw, seen_pixels = set(), set()
    rows, stats = [], {}
    stage = Path(tempfile.mkdtemp(prefix='.dataset-', dir=output.parent))
    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            for source, label in CLASSES.items():
                folder = stage / label
                folder.mkdir()
                selected = invalid = duplicates = examined = 0
                input_bytes = output_bytes = 0
                with zipfile.ZipFile(raw_dir / f'{source}.zip') as z:
                    members = sorted((i for i in z.infolist() if not i.is_dir()
                                      and Path(i.filename).suffix.lower() in EXTENSIONS
                                      and '__MACOSX' not in i.filename.split('/')
                                      and not Path(i.filename).name.startswith('.')), key=lambda i: i.filename)
                    available_in_zip = len(members)
                    if approved is not None:
                        missing = approved[source] - {m.filename for m in members}
                        if missing:
                            raise RuntimeError(f'{source}: approved files missing in ZIP: {sorted(missing)[:10]}')
                        members = [m for m in members if m.filename in approved[source]]
                    rng.shuffle(members)
                    with tqdm(total=args.count, desc=label, unit='img') as bar:
                        pos = 0
                        while selected < args.count and pos < len(members):
                            batch = members[pos:pos + min(args.workers, args.count - selected)]
                            pos += len(batch)
                            jobs = []
                            for member in batch:
                                examined += 1
                                try:
                                    raw = z.read(member)
                                except (zipfile.BadZipFile, OSError, RuntimeError):
                                    invalid += 1
                                    continue
                                jobs.append((member, len(raw), pool.submit(process, raw, args.size)))
                            for member, original_bytes, job in jobs:
                                result = job.result()
                                if result is None:
                                    invalid += 1
                                    continue
                                digest, pixels, w, h, nw, nh, png = result
                                if digest in seen_raw or pixels in seen_pixels:
                                    duplicates += 1
                                    continue
                                seen_raw.add(digest)
                                seen_pixels.add(pixels)
                                selected += 1
                                name = f'{label}_{selected:04d}.png'
                                (folder / name).write_bytes(png)
                                input_bytes += original_bytes
                                output_bytes += len(png)
                                rows.append(dict(classe=label, arquivo_zip=f'{source}.zip',
                                                 caminho_original=member.filename, arquivo_saida=f'{label}/{name}',
                                                 largura_original=w, altura_original=h, largura_final=nw, altura_final=nh,
                                                 bytes_original=original_bytes, bytes_final=len(png), sha256_original=digest,
                                                 sha256_pixels_redimensionados=pixels))
                                bar.update(1)
                                bar.set_postfix(invalidas=invalid, duplicatas=duplicates)
                if selected != args.count:
                    raise RuntimeError(f'{label}: only {selected} valid unique images found; requested {args.count}.')
                stats[label] = dict(disponiveis_no_zip=available_in_zip, elegiveis=len(members), examinadas=examined, selecionadas=selected,
                                    invalidas=invalid, duplicatas=duplicates, bytes_originais_selecionados=input_bytes,
                                    bytes_png=output_bytes)
        with (stage / 'metadata.csv').open('w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        original = sum(s['bytes_originais_selecionados'] for s in stats.values())
        final = sum(s['bytes_png'] for s in stats.values())
        archive = sum((raw_dir / f'{c}.zip').stat().st_size for c in CLASSES)
        report = dict(fonte='https://doi.org/10.5061/dryad.41ns1rnj3', seed=args.seed,
                      imagens_por_classe=args.count, lado_maximo=args.size,
                      interpolacao='INTER_AREA', formato='PNG RGB 8-bit', bordas=False,
                      total_imagens=len(rows), bytes_zips=archive, bytes_originais_selecionados=original,
                      bytes_png=final, reducao_percentual_imagens_selecionadas=100*(1-final/original),
                      reducao_percentual_em_relacao_aos_zips=100*(1-final/archive), classes=stats)
        if approved is not None:
            report['selecao_manual'] = {'sha256_csv': selection_digest, 'aprovadas_por_classe': {CLASSES[k]: len(v) for k, v in approved.items()}}
        (stage / 'statistics.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        if output.exists():
            output.rmdir()
        stage.rename(output)
        print(f'\nConcluído: {len(rows)} imagens | {final / 1e6:.2f} MB de PNGs')
        print(f'Saída: {output}')
    finally:
        if stage.exists():
            shutil.rmtree(stage)


if __name__ == '__main__':
    main()
