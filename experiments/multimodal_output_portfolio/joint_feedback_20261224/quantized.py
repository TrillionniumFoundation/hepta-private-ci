"""Evaluate Q30 rounding of all reachable draw laws, then export blinded numeric fixtures."""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import torch
from transformers import AutoConfig
from action_fit import configure,digest,write
from action_metrics import require
from successor import targets,value
from successor_fit import batch,reload
from successor_live import replay
from draw import TOTAL


def quantize(law):
    require(law.dtype==torch.double and float(law.min())>=0,'law')
    c=law.cumsum(-1)
    require(float((c[...,-1]-1).abs().max())<1e-12,'mass')
    c[...,-1]=1
    c=(c*TOTAL).round()
    p=torch.diff(c,dim=-1,prepend=torch.zeros_like(c[...,:1]))/TOTAL
    require(float(p.min())>=0 and not torch.any(p[law==0]),'support')
    return p


@torch.no_grad()
def study(net,tail,update,b,rng):
    args=b.feed(tail,update,False)
    full=net(*args)
    q=tuple(quantize(p) for p in full)
    tv=[float((a-p).abs().sum(-1).max()/2) for a,p in zip(full,q,strict=True)]
    require(all(t<=(a.size(-1)-1)/2/TOTAL+1e-12 for t,a in zip(tv,q,strict=True)),'local bound')
    base,root,early,second,late=tv
    max_tv=root+second+max(4*base,3*base+early,2*base+early+late)
    loss_bound=math.expm1(1+31/256)*max_tv
    def ce(t):
        return float(value(*targets(t,b.y),b.y,b.w))
    x,y=ce(full),ce(q)
    require(abs(x-y)<loss_bound+1e-12,'CE')
    rows=[]
    same=0
    for i in range(b.n):
        ranks=rng.integers(0,TOTAL,6)
        samples=ranks/TOTAL
        a=replay(tuple(t[i] for t in q),samples)
        b0=replay(tuple(t[i] for t in full),samples)
        same+=int(a[:3]==b0[:3])
        def add(p,t,j):
            c=(p.cumsum(-1)*TOTAL).long().numpy()
            require(c[-1]==TOTAL and np.searchsorted(c,t,side='right')==j,'rank')
            rows.append([len(c),int(t),int(j),*c.tolist(),*([TOTAL]*(40-len(c)))])
        add(a[3],ranks[0],a[0][0])
        if a[4] is not None:
            add(a[4],ranks[1],a[0][1])
        for j in range(4):
            add(a[5][j],ranks[j+2],a[1][j])
    return dict(ce=x,quantized=y,error=y-x,local_tv=tv,tv_bound=max_tv,
                 ce_bound=loss_bound,paths=b.n,same=same,rows=len(rows)),rows


def run(model,features,events,dest,frozen,report,fixture):
    configure()
    cfg=AutoConfig.from_pretrained(str(model),local_files_only=True,trust_remote_code=False).text_config
    fit=json.loads(frozen.read_bytes())['fit']
    b=batch(features,events,batch(features,events).mean)
    r={}
    data=[]
    for k,v in fit.items():
        net,tail,u=reload(k,cfg,dest/(k+'.pt'),v)
        r[k],items=study(net,tail,u,b,np.random.default_rng(898121))
        data.extend(items)
    order=np.random.default_rng(818).permutation(len(data))
    rows=np.asarray(data,dtype='<u4')[order]
    require(rows.shape==(len(data),43),'fixtures')
    with fixture.open('xb') as f:
        f.write(rows.tobytes())
    write(report,dict(frozen=digest(frozen),fixture=digest(fixture),rows=len(rows),results=r))


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
