"""Make a self-contained inspection page with no external network dependencies."""
import json,hashlib,sys,base64
from pathlib import Path
D=Path(__file__).resolve().parent
def span(s,start,end):
    a=s.index(start)
    return s[a:s.index(end,a)]
def run(payload,output):
    info=json.loads(payload.read_bytes())
    data=base64.b64decode(info['raw'],validate=True)
    assert len(data)==129536 and hashlib.sha256(data).hexdigest()==info['source']
    assert {k:v for k,v in info.items() if k!='raw'}==json.loads((D/'RESULTS.json').read_bytes())
    source=(D.parent/'arithmetic_cell/arithmetic.js').read_text()
    schedule=(D.parent/'story_math/execute.mjs').read_text()
    flow=span(source,'function transition(','// Compiler only.')+span(source,'const norm=v','// Diagnostic only.')
    columns=span(source,'export function routeColumns','export function restoreArithmetic').replace('export function','function')
    algo=span(schedule,'const ge=','const all=').replace('export function','function')
    code=(D/'core.js').read_text().replace('__FLOW__',flow).replace('__SCHED__',columns).replace('__ALGO__',algo)
    code=code.replace('__PAYLOAD__',json.dumps(info,separators=(',',':'),allow_nan=False))
    ui=(D/'ui.js').read_text()
    assert '</script' not in code+ui
    html=(D/'page.html').read_text().replace('__CORE__',code).replace('__UI__',ui)
    assert all(x not in html for x in ['__FLOW__','__CORE__','__PAYLOAD__','__UI__','__SCHED__','__ALGO__'])
    with output.open('xb') as f:f.write(html.encode())
    print(json.dumps(dict(bytes=len(html.encode()),sha256=hashlib.sha256(html.encode()).hexdigest())))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
