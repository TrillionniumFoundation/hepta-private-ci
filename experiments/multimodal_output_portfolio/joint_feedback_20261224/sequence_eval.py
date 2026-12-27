"""Score the frozen tables; individual moments remain on the private evaluation host."""
import json
import math
from pathlib import Path
import time
import numpy as np
from action_fit import configure,write
from semantic_fit import panel,seal,SEEDS,KINDS
from semantic_eval import digits
from proper_study import data
from sequence_risk import ARMS
from risk_curve import SCHEDULES
from window_control import BITS,GAIN,FEE,require

METHODS=(*ARMS,'likelihood')


def verify_policy(table):
    answer,price,mask=np.moveaxis(table,-1,0)
    require(table.shape==(256,16,3) and answer.min()>=0 and answer.max()<16
            and mask.min()>=0 and mask.max()<16,'shape')
    seen=BITS[mask]
    n=seen.sum(-1)
    require(n.max()<=2 and np.array_equal(price,32+8*(n>0)+seen@FEE+1*(n<2)),'price')
    # A valid path must be unchanged for every assignment to unseen bits.
    # And if an observation is purchased, a common first purchase must exist.
    states=np.arange(16)
    valid=((mask[...,None]&(states[:,None]^states[None,:]))==0)
    require(((table[:,:,None]==table[:,None]).all(-1)|~valid).all(),'unseen inputs')
    require(((n.max(-1)==0)|(np.bitwise_and.reduce(mask,axis=-1)!=0)).all(),'common first')
    return answer,price,n


def measure(p,a,t):
    target,cost,n=verify_policy(a)
    w=t.mean(0)
    m=w.sum(-1)
    gain=GAIN[target]
    pay=np.exp(cost[...,None]/256-gain)
    people=(t*pay).sum((1,2,3))
    return dict(ce=-math.log(people.mean()),price=float((m*cost).sum()),
            joint=float((w*(gain==1.)).sum()),purchase=float((m*(n>0)).sum())),people


def paired(x,y):
    # Rows are training seeds; columns are participants.
    d=np.log(y/x).mean(0)
    omit=np.log((y.sum(1,keepdims=True)-y)/(x.sum(1,keepdims=True)-x)).mean(0)
    return dict(ce=float(np.log(y.mean(1)/x.mean(1)).mean()),win=int((d>1e-12).sum()),
           loss=int((d< -1e-12).sum()),tie=int((abs(d)<=1e-12).sum()),
           delete_one=[float(omit.min()),float(omit.max())])


def study(t,root,receipt):
    records={}
    raw={}
    w=t.mean(0)
    for name,r in receipt['models'].items():
        path=root/(name+'.npz')
        require(seal(path)==r['file'],'binding')
        with np.load(path,allow_pickle=False) as f:
            p=f['p']
            require(p.min()>0 and abs(p.sum((1,2))-1).max()<1e-11,'posterior')
            row={'nll':float(-(w*np.log(p)).sum())}
            for k in SCHEDULES:
                a=f[k]
                require(digits(a)==r['decisions'][k],'policy')
                row[k],raw[name,k]=measure(p,a,t)
        records[name]=row
    means={}
    comparisons={}
    for kind in KINDS:
        means[kind]={}
        def names(arm):
            return [f'{kind}_{s}_{arm}' for s in SEEDS]
        for arm in METHODS:
            rows=[records[k] for k in names(arm)]
            summary={'nll':float(np.mean([r['nll'] for r in rows]))}
            for curve in SCHEDULES:
                summary[curve]={m:float(np.mean([r[curve][m] for r in rows])) for m in rows[0][curve]}
            means[kind][arm]=summary
        def group(arm,curve='static'):
            if arm=='hierarchy':
                return np.stack([raw['hierarchy',curve]]*len(SEEDS))
            return np.stack([raw[k,curve] for k in names(arm)])
        comp={}
        for a,b in [('falling','heavy'),('falling','falling_light'),('rising','static'),
                    ('falling','likelihood'),('falling','hierarchy')]:
            comp[a+'_minus_'+b]=paired(group(a),group(b))
        for k in ('falling','rising'):
            comp[k+'_switch']=paired(group(k,k),group(k))
        comparisons[kind]=comp
    return dict(people=len(t),records=records,comparisons=comparisons,means=means)


def run(evalpath,folder,root,manifest,out):
    configure()
    start=time.perf_counter()
    r=json.loads(manifest.read_bytes())
    require(len(r['models'])==37,'fits')
    cohorts=dict(separate_people=panel(evalpath,'eval')[1],additional=data(folder,'additional'),
                 original=data(folder,'original'))
    results={}
    for name,observations in cohorts.items():
        results[name]=study(observations,root,r)
        print(name,round(time.perf_counter()-start,2),flush=True)
    write(out,dict(frozen=seal(manifest),elapsed=time.perf_counter()-start,groups=results))


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
