"""Read the frozen operation image independently of data, receipts and the editor."""
import sys,json,zlib,base64
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from domain import pf,run,h,need,IDS,OPS
EXPECTED='7b6b377d296c772a54d3bf6c96a35398e8edc2f256a8845539c7a5f61c3e4227'

def load():
    record=json.loads((D/'DEPLOY.json').read_bytes())['primary']
    b=zlib.decompress(base64.b64decode(record['f32'],validate=True))
    need(h(b)==EXPECTED==record['sha'] and len(b)==7040*4)
    return np.frombuffer(b,dtype='<f4').reshape(5,11,128)
def infer(strings,deps):
    need(type(strings) in (tuple,list) and all(type(s)==str and len(s)<=20000 for s in strings))
    ids,meta=run(load())
    parser=pf.old.Roles()
    with pf.DecimalCell(Path(deps)) as cell:
        cache={}
        actions=[pf.execute(cell,cache,pf.f.shared(s,parser),ids,'main') for s in strings]
        need(cell.stats()['by_reason']['fault']==0)
    return actions
