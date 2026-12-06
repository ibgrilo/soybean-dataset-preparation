"""Generate an interactive, offline curation gallery from background_analysis."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
CLASSES = ('saudavel', 'ferrugem_asiatica', 'mancha_alvo')

HTML = '''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ASDID | Curadoria</title><style>
*{box-sizing:border-box}body{margin:0;background:#f3f5f3;color:#23312a;font:14px system-ui}header{position:sticky;top:0;background:#fff;z-index:2;padding:16px 24px;border-bottom:1px solid #ccd6ce}h1{font-size:22px;margin:0 0 6px}p{margin:6px 0 12px;color:#53645a}.counts,.controls{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:10px}.count{padding:8px 12px;background:#edf2ee;border-radius:6px}button,select,input{font:inherit;padding:8px;border:1px solid #b8c7bd;border-radius:5px;background:white;color:inherit}button{cursor:pointer}button.primary{background:#246344;color:white;border-color:#246344}button:disabled{opacity:.5;cursor:default}main{padding:16px 24px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:12px}.card{background:white;border:2px solid #d4ddd6;border-radius:8px;padding:8px;overflow:hidden}.card.selected{border-color:#278351;background:#edf8ef}.card img{width:100%;height:145px;object-fit:contain;cursor:zoom-in;background:#e9ece9}.card label{display:flex;align-items:center;gap:6px;cursor:pointer;font-weight:600}.card input{width:18px;height:18px;accent-color:#278351}.name{overflow-wrap:anywhere;font-size:12px;margin:6px 0}.meta{font-size:11px;color:#59655e}.tag{font-size:11px;text-transform:uppercase;letter-spacing:.04em}dialog{max-width:95vw;border:0;border-radius:10px;padding:16px}dialog::backdrop{background:#000b}dialog img{display:block;width:min(75vw,700px);max-height:70vh;object-fit:contain;background:#eee}dialog .controls{justify-content:space-between}#warning{color:#a04a12}#pagination{display:flex;gap:10px;align-items:center;margin-bottom:12px}@media(max-width:600px){header,main{padding:10px}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.card img{height:110px}}
</style></head><body><header><h1>ASDID · Curadoria de imagens</h1><p>Aceite folíolos individuais sobre fundo uniforme. Exclua vegetação, múltiplos folíolos e cortes graves. Preserve variações de severidade.</p><div class="counts" id="counts"></div><div class="controls"><select id="classe"><option value="">Todas as classes</option><option value="saudavel">Saudável</option><option value="ferrugem_asiatica">Ferrugem asiática</option><option value="mancha_alvo">Mancha-alvo</option></select><select id="status"><option value="triagem">Candidatas + revisar</option><option value="candidata">Candidatas</option><option value="revisar">Revisar</option><option value="rejeitada">Rejeitadas</option><option value="">Todas</option></select><select id="decision"><option value="">Todas as decisões</option><option value="yes">Selecionadas</option><option value="no">Não selecionadas</option></select><input id="search" placeholder="Buscar arquivo"><button id="all">Selecionar filtradas</button><button id="none">Desmarcar filtradas</button><button id="export" class="primary">Exportar selection.csv</button><button id="backup">Salvar revisão CSV</button><label><input type="file" id="restore" accept=".csv" hidden><button id="import" type="button">Importar revisão</button></label></div><p id="warning" role="status"></p></header><main><div id="pagination"><button id="prev">Anterior</button><span id="pageinfo"></span><button id="next">Próxima</button></div><div id="grid" class="grid"></div></main><dialog id="modal"><div id="modalname"></div><img id="large" alt="Miniatura ampliada"><div class="controls"><button id="mPrev">Anterior</button><button id="toggle" class="primary"></button><button id="mNext">Próxima</button><button id="close">Fechar</button></div></dialog><script>
const rows=__DATA__, key=__KEY__, classes=['saudavel','ferrugem_asiatica','mancha_alvo'], names=['Saudável','Ferrugem asiática','Mancha-alvo'];
const $=id=>document.getElementById(id); let selected=Object.fromEntries(rows.map(r=>[r.id,r.manual==='aceitar'||(r.manual!=='rejeitar'&&r.status==='candidata')])); let page=0, active=null, visible=[]; const size=100;
try{const old=JSON.parse(localStorage.getItem(key)||'null');if(old)for(const r of rows)if(typeof old[r.id]==='boolean')selected[r.id]=old[r.id];}catch(e){$('warning').textContent='Não foi possível recuperar o progresso local.';}
function save(){try{localStorage.setItem(key,JSON.stringify(selected));}catch(e){$('warning').textContent='Salvamento local indisponível. Exporte o CSV de revisão para guardar seu progresso.';}}
function counts(){const nums=classes.map(c=>rows.filter(r=>r.classe===c&&selected[r.id]).length);$('counts').replaceChildren();nums.forEach((n,i)=>{const el=document.createElement('span');el.className='count';el.textContent=names[i]+': '+n+' / meta 200';$('counts').append(el)});const el=document.createElement('span');el.className='count';el.textContent='Total: '+nums.reduce((a,b)=>a+b,0)+' | Balanceável: '+Math.min(...nums)+' por classe ('+3*Math.min(...nums)+' imagens)';$('counts').append(el);}
function filtered(){return rows.filter(r=>(!$('classe').value||r.classe===$('classe').value)&&(!$('status').value||($('status').value==='triagem'?r.status!=='rejeitada':r.status===$('status').value))&&(!$('decision').value||selected[r.id]===($('decision').value==='yes'))&&r.caminho_original.toLowerCase().includes($('search').value.toLowerCase()));}
function change(r){selected[r.id]=!selected[r.id];save();render();if(active)showModal(active,false);}
function render(){counts();visible=filtered();const pages=Math.max(1,Math.ceil(visible.length/size));page=Math.min(page,pages-1);$('pageinfo').textContent=`Página ${page+1} de ${pages} · ${visible.length} imagens filtradas`;$('prev').disabled=page===0;$('next').disabled=page>=pages-1;const grid=$('grid');grid.replaceChildren();for(const r of visible.slice(page*size,(page+1)*size)){const card=document.createElement('article');card.className='card'+(selected[r.id]?' selected':'');const im=document.createElement('img');im.src=r.miniatura;im.loading='lazy';im.alt=r.caminho_original;im.onclick=()=>showModal(r);im.onerror=()=>{im.alt='Miniatura indisponível';};const lab=document.createElement('label'),cb=document.createElement('input');cb.type='checkbox';cb.checked=selected[r.id];cb.onchange=()=>change(r);lab.append(cb,document.createTextNode(selected[r.id]?'Selecionada':'Não selecionada'));const name=document.createElement('div');name.className='name';name.textContent=r.caminho_original;const meta=document.createElement('div');meta.className='meta';meta.textContent=`${r.status} · Borda ${(r.borda*100).toFixed(1)}% · Área ${(r.area*100).toFixed(1)}%`;card.append(im,lab,name,meta);grid.append(card);}}
function showModal(r,open=true){active=r;$('modalname').textContent=r.caminho_original;$('large').src=r.miniatura;$('toggle').textContent=selected[r.id]?'Excluir da seleção':'Incluir na seleção';if(open&&!$('modal').open)$('modal').showModal();}
function move(d){const group=visible;const i=group.findIndex(r=>r.id===active.id);if(i+d>=0&&i+d<group.length)showModal(group[i+d],false);}
$('toggle').onclick=()=>change(active);$('close').onclick=()=>$('modal').close();$('modal').onclose=()=>active=null;$('mPrev').onclick=()=>move(-1);$('mNext').onclick=()=>move(1);
for(const id of ['classe','status','decision','search'])$(id).addEventListener(id==='search'?'input':'change',()=>{page=0;render()});$('prev').onclick=()=>{page--;render()};$('next').onclick=()=>{page++;render()};
function bulk(value){const group=filtered();if(group.length&&confirm(`${value?'Selecionar':'Desmarcar'} ${group.length} imagens de todas as páginas filtradas?`)){group.forEach(r=>selected[r.id]=value);save();render();}}$('all').onclick=()=>bulk(true);$('none').onclick=()=>bulk(false);
const esc=v=>'"'+String(v).replaceAll('"','""')+'"';function download(name,group){const fields=['classe','arquivo_zip','caminho_original','status','decisao_manual'];const content=fields.join(',')+'\\r\\n'+group.map(r=>fields.map(f=>esc(f==='decisao_manual'?(selected[r.id]?'aceitar':'rejeitar'):r[f])).join(',')).join('\\r\\n')+'\\r\\n';const url=URL.createObjectURL(new Blob(['\\ufeff',content],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
$('export').onclick=()=>download('selection.csv',rows.filter(r=>selected[r.id]));$('backup').onclick=()=>download('curation_review.csv',rows);
// Parse quoted CSV records, including escaped quotes.
function parseCSV(text){let out=[],row=[],cell='',quoted=false;for(let i=0;i<text.length;i++){const c=text[i];if(c==='"'){if(quoted&&text[i+1]==='"'){cell+='"';i++;}else quoted=!quoted;}else if(!quoted&&c===','){row.push(cell);cell='';}else if(!quoted&&(c==='\\n'||c==='\\r')){if(c==='\\r'&&text[i+1]==='\\n')i++;row.push(cell);if(row.some(Boolean))out.push(row);row=[];cell='';}else cell+=c;}if(cell||row.length){row.push(cell);out.push(row);}return out;}
$('import').onclick=()=>$('restore').click();$('restore').onchange=async e=>{try{const data=parseCSV((await e.target.files[0].text()).replace(/^\\uFEFF/,''));const h=data.shift(),idx=['arquivo_zip','caminho_original','decisao_manual'].map(f=>h.indexOf(f));if(idx.some(i=>i<0))throw Error('Colunas incompatíveis');const map=new Map(rows.map(r=>[r.arquivo_zip+'|'+r.caminho_original,r]));let changes=[];for(const line of data){const r=map.get(line[idx[0]]+'|'+line[idx[1]]),d=line[idx[2]];if(r&&['aceitar','rejeitar'].includes(d))changes.push([r.id,d==='aceitar']);}if(!changes.length)throw Error('Nenhuma imagem correspondente');if(confirm(`Importar ${changes.length} decisões? Imagens ausentes manterão a decisão atual.`)){changes.forEach(([id,v])=>selected[id]=v);save();render();}}catch(err){alert(err.message);}e.target.value='';};
render();</script></body></html>'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--analysis', type=Path, default=ROOT/'background_analysis')
    args = p.parse_args()
    source = args.analysis/'backgrounds.csv'
    if not source.is_file():
        p.error(f'CSV não encontrado: {source}')
    rows = []
    with source.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        needed = {'classe','arquivo_zip','caminho_original','status','fracao_borda_neutra','fracao_area_neutra','miniatura'}
        if not needed.issubset(reader.fieldnames or []):
            p.error('Colunas incompatíveis com analyze_backgrounds.py')
        for r in reader:
            if r['classe'] not in CLASSES or r['status'] not in ('candidata','revisar','rejeitada'):
                continue
            rows.append(dict(id=r['arquivo_zip']+'|'+r['caminho_original'], classe=r['classe'], arquivo_zip=r['arquivo_zip'], caminho_original=r['caminho_original'], status=r['status'], miniatura=quote(r['miniatura'], safe='/'), borda=float(r['fracao_borda_neutra']), area=float(r['fracao_area_neutra']), manual=r.get('decisao_manual','').strip().lower()))
    if not rows:
        p.error('Nenhuma imagem válida para curadoria')
    if len({r['id'] for r in rows}) != len(rows):
        p.error('Identificadores duplicados no CSV')
    rows.sort(key=lambda r:(CLASSES.index(r['classe']), ('candidata','revisar','rejeitada').index(r['status']), -r['borda'], r['caminho_original']))
    key = 'asdid-curation-v1-'+hashlib.sha256(source.read_bytes()).hexdigest()[:20]
    data = json.dumps(rows, ensure_ascii=True).replace('<','\\u003c')
    dest = args.analysis/'curation.html'
    dest.write_text(HTML.replace('__KEY__',json.dumps(key)).replace('__DATA__',data),encoding='utf-8')
    print(f'{len(rows)} imagens disponíveis. Abra: {dest.resolve()}')
    print('As candidatas começam selecionadas; revisar e rejeitadas começam desmarcadas, salvo decisões manuais anteriores.')
    print('Use o mesmo navegador/endereço para recuperar o progresso; exporte a revisão CSV como backup.')

if __name__ == '__main__':
    main()
