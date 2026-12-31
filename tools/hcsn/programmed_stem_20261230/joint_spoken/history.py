"""Post-score diagnostic. Recover the historical 20-token gate variants and class errors."""
import json,sys
from pathlib import Path
import numpy as np
from features import Reference,image,Q
from confluence_sense.decode import definite,choose,Reader
from confluence_budget.budget import base
from waveform import need,pin
from corpus import fetch,labels
from grade import load
from assign import summary,gate


def trace(page,folder):
    ref=Reference(page)
    data,meta=load(folder,'HELD')
    _,y,_=labels('history')
    _,z,x=ref.prior(fetch(folder,'history'),'hia48')
    need(pin(x.tobytes())==meta['history']['q24'] and np.array_equal(z,data['history_old']))
    arr=image.logical(np.fromfile(page,'u1').reshape(image.SHAPE))[:24*1024*28].reshape(24,1024,28)
    original=Reader(base(arr).tobytes())
    current=image.Budget(arr)
    history={'highest':summary(gate(z,-1,0),y),'margin':summary(gate(z,-1,ref.tau),y)}
    for name,head in [('coarse',original),('budget',current)]:
        v=head.scores(2,x)[1]
        history[name]=summary(choose(definite(v[3],v[4])),y)
    out={'history':history}
    extra,other=load(folder,'OTHER')
    data.update(extra)
    for k in ('held','noise','different'):
        if k+'_joint' not in data:continue
        if k=='different':
            y=np.setdiff1d(np.arange(120),other['external_source']['missing'])%10
        else:
            y=labels('held')[1]
        d=gate(data[k+'_joint'],.40,.18)
        valid=data[k+'_admit'].astype(bool)&(d>=0)
        out[k]=np.bincount(10*y[valid]+d[valid],minlength=100).reshape(10,10).tolist()
    return out


if __name__=='__main__':
    print(json.dumps(trace(*map(Path,sys.argv[1:3])),sort_keys=True,indent=1))
