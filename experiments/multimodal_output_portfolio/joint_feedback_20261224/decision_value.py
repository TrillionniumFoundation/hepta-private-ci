"""Physical sources of the log-moment gain and the conditional KL radius of a decision."""
import math
import json
import time
from pathlib import Path

import numpy as np
from window_control import GAIN,require
from semantic_eval import fixed

RADII=(0.,.0001,.001,.005,.01,.025,.05,.1,.25,.5,1.)


def risk(a):
    answer,cost,_=np.moveaxis(a,2,0)
    return np.exp(cost[:,:,None]/256-GAIN[answer])


def reverse(p,d):
    """Inf KL(Q||P) to make E_Q[d] >= 0. d = new loss minus reference loss."""
    require(p.shape==d.shape and p.ndim==3 and np.all(p>0) and
            abs(p.sum((1,2))-1).max()<1e-10 and np.isfinite(d).all(),"conditional law")
    p=p.reshape(len(d),-1)
    d=d.reshape(len(d),-1)
    expected=np.sum(p*d,axis=1)
    top=np.max(d,axis=1)
    r=np.zeros(len(d))
    keep=expected<0
    r[keep&(top<0)]=np.inf
    boundary=keep&(top==0)
    r[boundary]=-np.log((p[boundary]*(d[boundary]==0)).sum(1))
    core=keep&(top>0)
    if not core.any():
        return r
    # Subtract the row maximum from every exponent. The derivative sign is unchanged.
    a=d[core]
    shift=a-top[core,None]
    w=p[core]
    l=np.zeros(len(a))
    u=np.ones(len(a))
    def val(t):
        tilted=w*np.exp(t[:,None]*shift)
        return (a*tilted).sum(1),tilted.sum(1)
    for _ in range(64):
        move=val(u)[0]<0
        if not move.any():
            break
        u[move]*=2
    require((val(u)[0]>=0).all(),"root")
    for _ in range(62):
        m=(l+u)/2
        sign=val(m)[0]<0
        l=np.where(sign,m,l)
        u=np.where(sign,u,m)
    m=(l+u)/2
    v,t=val(m)
    require(np.max(abs(v)/t)<5e-13,"tilt")
    r[core]=np.maximum(0.,-np.log(t)-m*top[core])
    return r


def ce(values):
    return -np.log(np.mean(values))


def decompose(p,plans):
    a=plans['immediate']
    same=fixed()['all_change']
    b=plans['preset']
    c=plans['feedback']
    ignored=c.copy()
    ignored[:,:,0]=a[:,:,0]
    ignored_preset=b.copy()
    ignored_preset[:,:,0]=a[:,:,0]
    vals={k:risk(v) for k,v in [
       ('constant',same),('initial',a),('paid_blind',ignored),('blind_preset',ignored_preset),
       ('preset',b),('feedback',c)]}
    radii={k:reverse(p,vals['feedback']-vals[k]) for k in ('constant','initial','preset')}
    return vals,radii


def assess(p,t,items):
    vals,radii=items
    z=t.mean(0)
    true_scores={}
    for k,loss in vals.items():
        true_scores[k]=(t*loss).sum((2,3))
    def summarize(scores):
        a,b,c,d,e,f=[scores[k] for k in ('constant','initial','paid_blind','blind_preset','preset','feedback')]
        return dict(total=f-a,answer=b-a,cost=c-b,observation=f-c,preset=e-b,
            contingent=f-e,cost_preset=d-b,observation_preset=e-d,
            constant=a,immediate=b,fixed=e,feedback=f)
    def report(m):
        return summarize({k:-math.log((m*w).sum()) for k,w in vals.items()})
    truth=report(z)
    expected=report(p*z.sum((1,2),keepdims=True))
    results={}
    xweight=z.sum((1,2))
    for k,r in radii.items():
        values=[]
        for delta in RADII:
            act=r>delta
            a=true_scores['feedback'].sum(1)
            b=true_scores[k].sum(1)
            chosen=np.where(act,true_scores['feedback'],true_scores[k]).sum(1)
            values.append([float(xweight@act),float(ce(chosen)-ce(b))])
        results[k]=values
    require(truth['cost']<=1e-13 and truth['cost_preset']<=1e-13 and
            min(expected['preset'],expected['contingent'])>=-1e-13,"order")
    return dict(actual=truth,model=expected,curves=results)


def run(train,evalpath,folder,old,old_seal,extra,extra_seal,dest):
    from semantic_fit import panel,seal
    from proper_study import data
    started=time.perf_counter()
    groups={'additional':data(folder,'additional'),'original':data(folder,'original'),
            'separate_people':panel(evalpath,'eval')[1],'train':panel(train,'train')[1]}
    result={k:{} for k in groups}
    baseline=json.loads(old_seal.read_bytes())
    new=json.loads(extra_seal.read_bytes())
    require(new['baseline']==seal(old_seal),"plan receipts")
    entries=[(old,baseline['policies']),(extra,new['extra'])]
    for root,binding in entries:
        for name,row in binding.items():
            if not (name=='hierarchy' or name.endswith(('_both','_utility','_likelihood'))):
                continue
            path=root/(name+'.npz')
            require(seal(path)==row['file'],"policy")
            with np.load(path,allow_pickle=False) as f:
                p=f['p']
                items=decompose(p,f)
            for k,t in groups.items():
                result[k][name]=assess(p,t,items)
    out=dict(radii=RADII,results=result,elapsed=time.perf_counter()-started,
             columns=['decision_mass','ce_relative_to_reference'])
    with dest.open('x') as f:
        print(json.dumps(out,allow_nan=False,sort_keys=True,separators=(',',':')),file=f)


def test():
    rng=np.random.default_rng(15)
    a=rng.uniform(.05,.95,128)
    b=rng.uniform(.1,.9,128)
    p=np.stack([a,1-a],1)[:,None,:]
    d=np.stack([1-b,-b],1)[:,None,:]
    r=reverse(p,d)
    target=np.where(a>=b,0,b*np.log(b/a)+(1-b)*np.log((1-b)/(1-a)))
    gap=np.max(abs(r-target))
    require(gap<1e-13 and np.isinf(reverse(p,-np.ones_like(p))).all(),"binary")
    d[:,:,0]=0
    require(np.max(abs(reverse(p,d)+np.log(a)))<1e-13,"boundary")
    print(dict(two_point=len(p),error=gap))


if __name__=='__main__':
    import sys
    if len(sys.argv)==1:
        test()
    else:
        run(*(Path(x) for x in sys.argv[1:]))
