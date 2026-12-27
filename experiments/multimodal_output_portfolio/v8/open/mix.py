"""Exact sensitivity to regrouping. Integrate the expected per-request score, not independent tests."""
from itertools import product
from pathlib import Path
import json
import sys
import numpy as np
from study import FILMS,schedule,reduce_scores,predict,GAMMA
from joint import (assemble,route,fit,static_plan,covariates,best_mask,emit,evaluate,
                   ACTIONS,COST,CAP,payoff)


def quartets(n):
    """Each sector's positions are permuted independently inside a common bucket."""
    d=n//4
    assert n%4==0 and d>=5
    groups=[]
    weights=[]
    for bucket in np.array_split(np.arange(d),(d+3)//4):
        m=len(bucket)
        for indices in product(bucket,repeat=4):
            groups.append(4*np.array(indices)+np.arange(4))
            weights.append(1./(d*m**3))
    groups,weights=np.array(groups),np.array(weights)
    np.testing.assert_allclose(np.bincount(groups.ravel(),weights=np.repeat(weights/4,4)),1/n)
    # Adjacent sectors must be separated by at least two filtered utterances.
    chronological=groups//4+np.arange(4)*d
    assert np.diff(chronological,axis=1).min()>=2
    return groups,weights


def selected(level):
    return np.column_stack([np.flatnonzero(level==t) for t in (1,2)])


def entropy_masks(data,level,model):
    i,j=selected(level).T
    short=predict(model.second,covariates(data,i,1,model.context))[:,:8]
    long=predict(model.third,covariates(data,j,2,model.context))
    return np.array([best_mask(x,y) for x,y in zip(short,long,strict=True)])


def oracle_values(g):
    # Vectorised 12 x 42 hindsight upper bound on average gain per group.
    best=np.full(len(g)//4,-np.inf)
    q=g.reshape(-1,4,2,8)
    for i,j in product(range(4),repeat=2):
        if i!=j:
            gain=q[:,i,0,ACTIONS[:,0]]+q[:,j,1,ACTIONS[:,1]]
            best=np.maximum(best,gain.max(1))
    return best


def compare(train,test):
    groups,weights=quartets(len(test['feat']))
    data={k:v[groups.ravel()] for k,v in test.items()}
    models={c:fit(train,c) for c in (False,True)}
    static=static_plan(train)
    orders={k:route(data,models[k!='blind'],k,static=static)
            for k in ('hepta','pre','no_final','blind','wrong','fixed','tail','last_entropy')}
    level,masks=orders['last_entropy']
    # Train-only constant masks for this alternative ASR route.
    train_levels=schedule(train,(None,)*4,'last_entropy_post')
    i,j=selected(train_levels).T
    train_gain=payoff(train)
    const=best_mask(train_gain[i,0].mean(0),train_gain[j,1].mean(0))
    orders.update(
        entropy_pre=(schedule(data,(None,)*4,'last_entropy_pre'),masks),
        entropy_fixed=(level,np.tile(const,(len(groups),1))),
        entropy_none=(level,np.zeros_like(masks)),
        entropy_hepta=(level,entropy_masks(data,level,models[True])),
        entropy_blind=(level,entropy_masks(data,level,models[False])))
    # All plans now fixed. Read scoring references only below this point.
    gain=payoff(data)
    i,j=selected(level).T
    orders['entropy_oracle']=(level,np.array([best_mask(x,y) for x,y in
        zip(gain[i,0],gain[j,1],strict=True)]))
    x0=evaluate(data,data['media'][:,0],data['text'][:,0])[:,0].reshape(-1,4)
    oracle=x0.mean(1)-oracle_values(gain)/4
    results={}
    for k,(l,m) in orders.items():
        assert np.all(COST[m].sum(1)<=CAP)
        v=evaluate(data,*emit(data,l,m)).reshape(-1,4,11).mean(1)
        assert (v[:,0]>=oracle-1e-12).all()
        results[k]=dict(metrics=reduce_scores((weights@v)[None,:]),
                        mean_cost=round(float(weights@COST[m].sum(1)),6))
    return dict(quartets=len(groups),oracle_risk=round(float(np.log(weights@oracle)/GAMMA),8),
                scores=results)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    root,folder=map(Path,sys.argv[1:])
    data={k:assemble(root,folder,k)[0] for k in FILMS}
    result={a:compare(data[b],data[a]) for a,b in (FILMS,FILMS[::-1])}
    print(json.dumps(result,separators=(',',':')))
