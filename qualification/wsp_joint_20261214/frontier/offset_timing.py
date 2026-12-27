"""Conditional timing diagnostic for fixed C-selected offsets on F.
Exact enumeration over synchronized within-day shifts of observed score rows.
"""
import sys
import json
from pathlib import Path
from itertools import product
import numpy as np
from scipy.special import softmax
from sweep import load, G
from offset_panels import path, evaluate


def summary(values):
    r=values[:,5]
    ok=(values[:,:,3]==0).all(1)
    passes=ok&(values[:,:,:2]>0).all((1,2))
    return dict(total=len(values),complete=int(ok.sum()),positive=int(passes.sum()),
           as_good_as_origin=int((ok&(values[:,:,:2]>=values[0,:,:2]-1e-11).all((1,2))).sum()),
           nominal_cash_at_least=int(((r[:,3]==0)&(r[:,0]>=r[0,0]-1e-11)).sum()),
           nominal_ndu_at_least=int(((r[:,3]==0)&(r[:,1]>=r[0,1]-1e-11)).sum()),
           nominal=r[0].tolist())


def day(m,p,d,offsets,slotwise):
    valid=(m['ids']//40==d)
    ids=m['ids'][valid]%40
    saved=p[valid]
    groups=[np.flatnonzero(ids%4==k) for k in range(4)] if slotwise else [np.arange(len(ids))]
    # All group rotations within the day use the same integer. The least
    # common multiple of group sizes is the exact finite group order.
    n=int(np.lcm.reduce([len(g) for g in groups]))
    results=[]
    for s in range(n):
        rates=saved.copy()
        for g in groups:
            rates[g]=np.roll(saved[g],s,axis=0)
        a=np.full((40,2,2),-np.inf)
        v=G*m['V'][ids%4]
        for j,sign in enumerate([1,-1]):
            u=np.clip(sign*m['M']-m['cost'][valid,None,None]+v[:,:2,None],-4,4)
            a[ids,:,j]=(u*rates[:,None,:]).sum(2)-v[:,1:]
        acts=path(a.reshape(10,4,2,2),offsets)
        z=evaluate(acts,m['pay'][40*d:40*d+40].reshape(10,4,3,2)).sum(2)
        results.append(z)
    return np.stack(results)


def run(root):
    m=load(root)
    ref=json.loads(Path(__file__).with_name('offset_check.json').read_text())['trials']
    names=['selected','C_midpoint']
    offsets=np.array([ref[k]['weights'][0] for k in names])
    assert all(ref[k]['weights'][1]==0 for k in names)
    p=m['beta']+m['alpha']*softmax(m['logits'],axis=1)
    out={}
    for slotwise in (False,True):
        days=[day(m,p,d,offsets,slotwise) for d in (6,7,8)]
        lengths=list(map(len,days))
        count=int(np.prod(lengths))
        bag={'lengths':lengths}
        # Histograms over disjoint days combine additively. Accumulate in blocks.
        totals=None
        for item in days[0]:
            x=(item[None,None]+days[1][:,None]+days[2][None]).reshape(-1,len(names),12,4)
            if totals is None:
                origin=x[0]
                totals={}
                for i,k in enumerate(names):
                    v=ref[k]['unrounded']['F']
                    np.testing.assert_allclose(origin[i,5],v['nominal'],rtol=0,atol=1e-10)
                    assert v['passes']==12
                    totals[k]={key:0 for key in summary(x[:,i]) if key!='nominal'}
            for i,k in enumerate(names):
                z=summary(np.concatenate([origin[None,i],x[:,i]],0))
                for key in totals[k]:
                    totals[k][key]+=z[key]-1
        assert all(v['total']==count for v in totals.values())
        bag.update(totals)
        out['same_slot' if slotwise else 'within_day']=bag
    mask=m['ids']<120
    y=m['label'][mask]
    hist=np.bincount(y[y>=0],minlength=7)+.5
    controls={'B_average_affine':p[mask].mean(0),'B_label_prior':hist/hist.sum()}
    out['static']={}
    for k,v in controls.items():
        z=sum(day(m,np.broadcast_to(v,p.shape),d,offsets,False)[0] for d in (6,7,8))
        out['static'][k]={name:dict(nominal=t[5].tolist(),
            passes=int(((t[:,3]==0)&(t[:,0]>0)&(t[:,1]>0)).sum())) for name,t in zip(names,z)}
    return out


if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    print(json.dumps(run(Path(sys.argv[1])),indent=2,allow_nan=False))
