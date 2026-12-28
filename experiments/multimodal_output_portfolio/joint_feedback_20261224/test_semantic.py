"""Grouping, stopping, no peeking, and differentiation against unpacked paths."""
import json
import numpy as np
from pathlib import Path

from semantic_eval import baselines,tables,measured,MODES
from window_control import require,evaluate,BITS


def hard_check():
    rng=np.random.default_rng(4)
    h=np.zeros((4,256,16,16))
    g,x,s,y=rng.integers([[4],[256],[16],[16]],size=(4,750))
    np.add.at(h,(g,x,s,y),1)
    h/=h.sum((1,2,3),keepdims=True)
    w=1/(4*np.bincount(g)[g])
    p=baselines(750,h.mean(0))
    require(all(np.allclose(z.sum((1,2)),1) for z in p.values()),"normalization")
    err=0.
    for mode,plan in tables(p['hierarchy']).items():
        for a in range(256):
            for i,(_,_,m) in enumerate(plan[a]):
                require((plan[a,np.arange(16)&m==i&m]==plan[a,i]).all(),"unused bit")
        if mode=='preset':
            require((plan[:,:,2]==plan[:,:1,2]).all(),"preset")
        row,subject=measured(plan,h)
        ref,value=evaluate(plan[x,s],y,w,g)
        for k in ('ce','gross','fee','accuracy'):
            err=max(err,float(abs(np.asarray(ref[k])-np.asarray(row[k])).max()))
        err=max(err,float(abs(np.exp(-value)-subject).max()))
    require(err<2e-13,"hard")
    return dict(unpacked=len(g),adapted_queries=len(MODES)*256*16,hard_error=err)


def soft_check():
    import torch
    from semantic_fit import scores
    from soft_control import objectives
    torch.set_num_threads(1)
    torch.manual_seed(234)
    m,n=16,700
    x=torch.randint(m,(n,))
    xs=torch.randint(16,(n,))
    y=torch.randint(16,(n,))
    mass=torch.rand(n,dtype=torch.double)
    mass/=mass.sum()
    h=torch.zeros((m,16,16),dtype=torch.double)
    h.index_put_((x,xs,y),mass,accumulate=True)
    q=torch.randn(m,256,dtype=torch.double,requires_grad=True)
    a,b=scores(q,h)
    r,t=objectives(q[x],torch.tensor(BITS)[xs],y,mass)
    g,=torch.autograd.grad(a-r+.01*(t-b),q)
    err=max(abs((a-r).item()),abs((b-t).item()),g.abs().max().item())
    require(err<2e-13,"gradient")
    return dict(group_error=err,soft_records=n,gradient_entries=g.numel())


if __name__=='__main__':
    import sys
    result=hard_check()
    if len(sys.argv)==2:
        result.update(soft_check())
        with Path(sys.argv[1]).open('x') as f:
            print(json.dumps(result,indent=2,allow_nan=False),file=f)
    print(result)
