"""Single-process loader for the paired-test SGN1 child. Reuses the frozen ten-region reader."""
import json,sys,argparse
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import model
from model import K,check
KEY='grid_linked'
MATRIX='eb0a090be31a20c70efc9761e3ba6ddb2bad5cfff246bc17ec5cb3400ccc6b6b'
TARGET='717ac7b1cab4c040a91a529b8b5ad8efa17e50d284f5fafcb603fe535e0195b3'
PAGE='33e85fdc711e9c3403ddd2b0bf7a626aa26469bb60d250e5ab428da34c7e6e71'
EXT='53474e310c01400040004000000140000004400000010200'

def load():
    obj,hashes=model.load('ten_linked')
    m,b,q,inv,c=obj
    page=b[34].ravel()
    check(m['target']=='095a0577c6880a80a3b993c008e1a3988b4d95e8911729c006ce0105a8c9f13e','prior')
    old=page.copy()
    control=bytearray(np.packbits(page[70328:70816],bitorder='little').tobytes())
    check(all(control[18+7*j]==1 for j in range(7)) and not page[70816:].any(),'control')
    for j in range(7):
        control[18+7*j]=3
    control.extend(bytes.fromhex(EXT))
    page[70328:71008]=np.unpackbits(np.frombuffer(control,'u1'),bitorder='little')
    check(K.sha(page)==PAGE and K.sha(b)==TARGET and np.count_nonzero(page!=old)==34,'child')
    m.update(edition=KEY,parent_target=m['target'],target=TARGET,adapter='direct-bank-10-sgn1')
    hashes['blocks.34.out.weight']=MATRIX
    return obj,hashes

def evaluate(mode,output=None,original=None):
    # Isolate the reader's globals in this CLI. Never patch a long-lived model server.
    from types import FunctionType
    data=load()
    def selected(key):
        check(key==KEY,'key')
        return data
    f=model.export if mode=='export' else model.probe
    evaluate_one=FunctionType(f.__code__,dict(f.__globals__,load=selected),f.__name__,f.__defaults__)
    if mode=='export':return evaluate_one(KEY,output,original)
    check(mode in ('probe','dense') and original is None,'mode')
    result=evaluate_one(KEY,mode=='dense',output)
    check(result['matrix']==MATRIX and result['target']==TARGET and result['read']==PAGE,'identity')
    return result

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode',choices=['probe','dense','export'])
    ap.add_argument('--output',type=Path)
    ap.add_argument('--original',type=Path)
    args=ap.parse_args()
    print(json.dumps(evaluate(args.mode,args.output,args.original),sort_keys=True,indent=1))
