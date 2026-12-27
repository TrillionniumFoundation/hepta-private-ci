"""Paired media-only replacement gates on a frozen ASR plan. See SAFE_PROTOCOL.zh-CN.md."""
import hashlib
import json
import sys
from pathlib import Path
import numpy as np

from study import FILMS,HEADS,schedule,ridge,predict,media_errors,reduce_scores
from joint import covariates,assemble,emit,evaluate,ACTIONS,CAP,COST
from mix import quartets,selected

BASE=np.array([4,7])
GATES=('baseline','point','distance','row90','group90')
LIMIT=.05
PROTOCOL='0b69658d555921961f7622b14d9f73da1340a83efa46be1edf39b40c9d7d8229'


def distance(x,y):
    a,i,v,align=media_errors(x,y)
    return .5*(a+i)+v+.5*align


def cards(d,ids,t):
    init=d['media'][ids,0]
    outputs=np.repeat(init[:,None,:],8,axis=1)
    for mask in range(8):
        for j,h in enumerate(HEADS):
            if mask&(1<<j):
                outputs[:,mask,h]=d['media'][ids,t,h]
    return outputs


def rate(d,ids,t):
    candidates=cards(d,ids,t)
    old=BASE[t-1]
    loss=distance(candidates,d['target'][ids,None])
    gap=loss[:,[old]]-loss
    limit=distance(candidates,candidates[:,[old]])
    assert (np.abs(gap)<=limit+1e-12).all()
    return np.divide(gap,limit,out=np.zeros_like(gap),where=limit>0).clip(-1,1)


def predicted(d,ids,t,model):
    z=covariates(d,ids,t,True)
    return predict(model[t-1],z).clip(-1,1)


def overestimate(d,ids,model):
    scores=np.stack([predicted(d,ids,t,model)-rate(d,ids,t) for t in (1,2)],axis=1)
    return np.maximum(scores.max(axis=(1,2)),0)


def cutoff(scores,denom):
    # alpha=1/denom. rank=ceil((n+1)(1-alpha)), with the missing atom at +infinity.
    n=len(scores)
    k=n+1-(n+1)//denom
    return np.inf if k>n else float(np.sort(scores)[k-1])


def fit_donor(d):
    n=len(d['feat'])
    order=np.arange(n).reshape(-1,4).T.ravel()
    train,cal=order[:n//2],order[n//2+1:]
    model=[ridge(covariates(d,train,t,True),rate(d,train,t)) for t in (1,2)]
    scores=overestimate(d,cal,model)
    q={name:cutoff(scores,denom) for name,denom in (('row90',10),('group90',40))}
    return model,q,len(train),len(cal)


def gate(q,d,threshold,cap):
    # q and d are arrays (group, role, mask). Baseline first for deterministic ties.
    assert q.shape==d.shape and q.shape[1:]==(2,8)
    n=len(q)
    if np.isinf(threshold):
        return np.tile(BASE,(n,1))
    ok=(d>0)&(d<=cap)&(q>threshold)
    utility=np.where(ok,(q-threshold)*d,-np.inf)
    utility[:,0,BASE[0]]=0.
    utility[:,1,BASE[1]]=0.
    candidates=np.vstack([BASE,ACTIONS[np.any(ACTIONS!=BASE,axis=1)]])
    total=utility[:,0,candidates[:,0]]+utility[:,1,candidates[:,1]]
    chosen=candidates[np.argmax(total,axis=1)]
    assert (COST[chosen].sum(1)<=CAP).all()
    return chosen


def decide(d,model,thresholds):
    levels=schedule(d,(None,)*4,'last_entropy_post')
    ids=selected(levels)
    forecasts=[]
    limits=[]
    for t in (1,2):
        ix=ids[:,t-1]
        predictions=cards(d,ix,t)
        forecasts.append(predicted(d,ix,t,model))
        limits.append(distance(predictions,predictions[:,[BASE[t-1]]]))
    q,bound=np.stack(forecasts,1),np.stack(limits,1)
    limits={'baseline':(np.inf,0.),'point':(0.,np.inf),'distance':(0.,LIMIT),
            **{k:(v,LIMIT) for k,v in thresholds.items()}}
    policies={k:gate(q,bound,*limits[k]) for k in GATES}
    return levels,policies


def summarize(test,model,thresholds,groups,weights):
    d={k:v[groups.ravel()] for k,v in test.items() if k in ('media','feat','context')}
    # The entire policy sees only public observations. Hide unpurchased middle and final prefixes.
    l=schedule(d,(None,)*4,'last_entropy_post')
    for k in ('media','feat'):
        d[k][np.arange(3)>l[:,None]]=np.nan
    levels,policies=decide(d,model,thresholds)
    assert np.array_equal(levels,l)
    d.update({k:v[groups.ravel()] for k,v in test.items() if k in ('text','ref','target')})
    base_out,words=emit(d,levels,policies['baseline'])
    old=distance(base_out,d['target'])
    ans={}
    for name,masks in policies.items():
        out,text=emit(d,levels,masks)
        assert np.array_equal(text,words)
        error=distance(out,d['target'])
        change=distance(out,base_out)
        assert np.isfinite(error).all() and (np.abs(error-old)<=change+1e-12).all()
        if name not in ('point','baseline'):
            assert change.max()<=LIMIT+1e-12
        z=evaluate(d,out,text).reshape(-1,4,11).mean(1)
        changed=(masks!=BASE).any(1)
        decrease=(error<old).reshape(-1,4).sum(1)
        increase=(error>old).reshape(-1,4).sum(1)
        ans[name]=dict(metrics=reduce_scores((weights@z)[None]),
            changed_group_mass=round(float(weights@changed),8),
            improved_row_mass=round(float(weights@decrease)/4,8),
            harmed_row_mass=round(float(weights@increase)/4,8),
            max_distance=round(float(change.max()),10),
            mean_cost=round(float(weights@COST[masks].sum(1)),6))
    return ans


def run(train,test):
    model,thresholds,n_fit,n_cal=fit_donor(train)
    n=len(test['feat'])
    fixed=summarize(test,model,thresholds,np.arange(n).reshape(-1,4),np.full(n//4,4/n))
    mix=summarize(test,model,thresholds,*quartets(n))
    # Diagnostics after routing. Marginal coverage on these two films cannot establish exchangeability.
    error=overestimate(test,np.arange(n),model)
    return dict(fit_rows=n_fit,calibration_rows=n_cal,
        quantiles={k:(None if np.isinf(v) else float(v)) for k,v in thresholds.items()},
        all_masks_covered={k:int((error<=v).sum()) for k,v in thresholds.items()},
        fixed=fixed,mix=mix)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    assert hashlib.sha256(Path(__file__).with_name('SAFE_PROTOCOL.zh-CN.md').read_bytes()).hexdigest()==PROTOCOL
    root,folder=map(Path,sys.argv[1:])
    data={k:assemble(root,folder,k)[0] for k in FILMS}
    results={a:run(data[b],data[a]) for a,b in (FILMS,FILMS[::-1])}
    print(json.dumps(results,separators=(',',':'),allow_nan=False))
