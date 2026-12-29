"""Verify alternatives, then evaluate the explicit HIA field on the original event ABI."""
import argparse
import json
import numpy as np
from pathlib import Path
from tensor import HERE,encode,check,sha
from port import Native,forward,load,ROW,SOURCE
from infer import inputs
from stem import HEADS
from program import pick


def evaluate(size,path,native=False):
    root=HERE/'results'/size
    result=json.loads((root/'port.json').read_bytes())
    meta=json.loads((root/'record.json').read_bytes())
    raw=(root/'learn.safetensors').read_bytes()
    m,rows=load(size,raw)
    check(result['sha256']==sha(raw) and sha(encode(m.head))==meta['base']==result['base'],'identity')
    check(result['source']==sha((HERE/'opposition.hepta').read_bytes())==SOURCE,'program')
    with np.load(root/'alternates.npz',allow_pickle=False) as z:
        for key in ['minimum','background']:
            a=m.head.copy()
            a[ROW,np.arange(512)*m.d//512]=z[key]
            check(sha(encode(a))==meta['records'][key]['sha256'],'alternate identity')
    x=inputs(path)
    old,new,d=forward(m,rows,x,Native() if native else None)
    check(np.array_equal(old.reshape(-1,28)[:,np.arange(28)!=ROW],
                         new.reshape(-1,28)[:,np.arange(28)!=ROW]),'other heads')
    return dict(size=size,sha256=sha(raw),authority='DENY_ALL',executed_actions=0,
                backend='HIA opposition' if native else 'NumPy opposition',
                proposals=pick(new[0,:,5],x[0,:,16:20].astype(bool)).tolist(),
                learn_bonus=d[0,:,ROW].tolist(),scores={k:new[0,:,j].tolist() for j,k in enumerate(HEADS)})


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=['0.1B','0.5B','1B'])
    p.add_argument('--input',type=Path,default=HERE/'example.json')
    p.add_argument('--hia',action='store_true')
    a=p.parse_args()
    print(json.dumps(evaluate(a.size,a.input,a.hia),indent=2,allow_nan=False))
