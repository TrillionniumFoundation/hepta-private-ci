"""Instrument the original F32 sigmoid in an isolated run; do not replace its result."""
from pathlib import Path
import json,sys
import numpy as np
import depth_stream as s
d=s.d

def run(root,records):
    baseline=d.r.sigmoid
    calls=[]
    def observed(x):
        if x.ndim==2 and x.shape[1]==1024:
            with np.errstate(over='ignore'):
                over=np.isinf(np.exp(-x))
            calls.append((float(x.min()),int(np.count_nonzero(over))))
        return baseline(x)
    try:
        d.r.sigmoid=observed
        result=s.run(root,records)
    finally:
        d.r.sigmoid=baseline
    expected=json.loads(Path(__file__).with_name('depth_stream.json').read_bytes())
    d.need(expected==result,'replay')
    d.need(len(calls)==6*9*24,'counter')
    table=np.array(calls).reshape(3,2,9,24,2)
    report={}
    for i,k in enumerate(['base','shift','balance']):
        report[k]={}
        for j,t in enumerate(['fact','permuted']):
            a=table[i,j]
            report[k][t]=dict(min=float(a[:,:,0].min()),overflow=int(a[:,:,1].sum()),
                 layers=a[:,:,1].sum(axis=0).astype(int).tolist(),
                 min_by_layer=a[:,:,0].min(axis=0).tolist(),gates=36*113*24*1024)
    return report

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),json.load(sys.stdin)),sort_keys=True))
