"""Capped revisions of spectral, spatial and motion estimates. Text always uses the last paid ASR."""
import numpy as np
from study import (fit_media,forecast,word_metrics,feature,events,ridge,predict,reduce_scores,
                   schedule,policy_fit,HEADS)

COST=np.array([sum(n for j,n in enumerate((16,48,4)) if k&(1<<j)) for k in range(8)])
CAP=80
ACTIONS=np.array([(a,b) for a in range(8) for b in range(8) if COST[a]+COST[b]<=CAP])


def choices(g):
    # First row stops after two chunks, second after three.
    v=g[:,0,ACTIONS[:,0]]+g[:,1,ACTIONS[:,1]]
    return ACTIONS[v.argmax(1)]


def table(data,fit,stage):
    out=forecast(data,fit)
    text=word_metrics(data)[:,stage]
    estimates=[]
    for mask in range(8):
        card=out[:,0].copy()
        for j,h in enumerate(HEADS):
            if mask&(1<<j):
                card[:,h]=out[:,stage,h]
        estimates.append(events(card,data['target'],text))
    return np.stack(estimates,axis=1)


def obs(data,ids,t):
    x=feature(data['feat'][ids,0],data['media'][ids,0])
    y=feature(data['feat'][ids,t],data['media'][ids,t])
    diff=np.abs(data['media'][ids,t]-data['media'][ids,0])
    return np.column_stack((x,y,*[diff[:,h].mean(1) for h in HEADS]))


def calibrate(data,fit):
    rules=[]
    for t in (1,2):
        z=table(data,fit,t)[:,:,0]
        rules.append(ridge(obs(data,np.arange(len(z)),t),z[:,[0]]-z))
    return rules


def allocate(data,level,rules):
    ids=np.column_stack([np.where(level==t)[0] for t in (1,2)])
    assert np.array_equal(ids//4,np.repeat(np.arange(len(ids))[:,None],2,axis=1))
    g=np.stack([predict(r,obs(data,ids[:,t],t+1)) for t,r in enumerate(rules)],axis=1)
    chosen=choices(g)
    assert (COST[chosen].sum(1)<=CAP).all()
    return ids,chosen,g


def run(train,test,rule):
    fit=fit_media(train)
    policy=policy_fit(train,fit)
    rules=calibrate(train,fit)
    level=schedule(test,policy,rule)
    ids,chosen,g=allocate(test,level,rules)
    constant=choices(np.broadcast_to(np.stack([r[2] for r in rules]),g.shape))
    # All potential outcomes and references below used only to assess fixed plans.
    v=np.stack([table(test,fit,t+1)[ids[:,t]] for t in range(2)],axis=1)
    oracle=choices(-v[:,:,:,0])
    base=events(forecast(test,fit)[:,0],test['target'],word_metrics(test)[:,0])
    ans={}
    policies={'conditioned':chosen,'fixed':constant,'no_updates':np.zeros_like(chosen),
              'audio_motion':np.full_like(chosen,5),'oracle':oracle,'unlimited':np.full_like(chosen,7)}
    for name,actions in policies.items():
        z=base.copy()
        z[ids]=v[np.arange(len(ids))[:,None],np.arange(2),actions]
        cost=COST[actions].sum(1)
        if name!='unlimited':
            assert np.max(cost)<=CAP
        ans[name]=dict(metrics=reduce_scores(z),max_cost=int(cost.max()),sum_cost=int(cost.sum()),
                       counts=np.bincount(actions.ravel(),minlength=8).tolist())
    return ans


if __name__=='__main__':
    import sys
    import json
    from pathlib import Path
    from study import FILMS,ingest
    if not __debug__:
        raise SystemExit('assertions required')
    d={k:ingest(Path(sys.argv[1]),k) for k in FILMS}
    results={a:{k:run(d[b],d[a],k) for k in ('option_pre','option_post','tail_post')}
             for a,b in (FILMS,FILMS[::-1])}
    print(json.dumps(results,separators=(',',':')))
