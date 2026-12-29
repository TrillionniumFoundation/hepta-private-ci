"""Calibrate static and dynamic policies on V3 only. V1+V2 provide all donors."""
from condition import *
from policy import local_update

FLOOR=.05
GRID=(0.,.125,.25,.5,1.,2.,4.)


def center(x):
    return x-x.mean(axis=-1,keepdims=True)


def sequence(ids,prob):
    # Q24 fast/slow lanes for each key plus one shared file clock.
    slow=np.full((33,N),Q//2,dtype=np.int64)
    fast=slow.copy()
    out=[]
    for t,(j,likelihood) in enumerate(zip(ids,prob,strict=True)):
        inds=[j,32]
        out.append(12.8*((slow[inds]+3*fast[inds])/(4*Q)-.5))
        e=np.tile(center(np.log(likelihood)),(2,1))
        slow[inds],fast[inds]=local_update(slow[inds],fast[inds],e,None,t)
    return np.array(out)



SHRINK=(0.,.25,.5,.75,1.)


def estimate(folds):
    p=np.concatenate([v for _,v,_ in folds])
    g=np.concatenate([ids for _,_,ids in folds])
    return dict(pooled=mixture(p),groups=[mixture(p[g==i]) for i in range(4)])


def blend(fit,fraction):
    pooled=np.array(fit['pooled']['weights'])
    groups=np.array([r['weights'] for r in fit['groups']])
    return (1-fraction)*pooled+fraction*groups


def solve():
    folds=source_predictions()
    estimate_all=estimate(folds)
    train=[estimate(folds[:i]+folds[i+1:]) for i in range(len(folds))]
    states=[sequence(ids,p) for ids,p,_ in folds]
    trial=[]
    fixed=[]
    for fraction in SHRINK:
        probabilities=[blend(prior,fraction)[ids] for prior,(_,_,ids) in zip(train,folds,strict=True)]
        prior=[np.log((1-FLOOR)*w+FLOOR/N) for w in probabilities]
        static=np.mean([-np.log((p*w).sum(1)).mean() for (_,p,_),w in zip(folds,probabilities,strict=True)])
        fixed.append(dict(fraction=fraction,macro=float(static)))
        for local in GRID:
            for shared in GRID:
                losses=[]
                for (_,p,_),init,s in zip(folds,prior,states,strict=True):
                    alpha=softmax(init+local*s[:,0]+shared*s[:,1],axis=1)
                    losses.append(-np.log((alpha*p).sum(1)).mean())
                trial.append(dict(local=local,shared=shared,fraction=fraction,macro=float(np.mean(losses))))
    best=min(trial,key=lambda row:row['macro'])
    return dict(labels=list(LABELS),grid=trial,best=best,estimate=estimate_all,
                outcomes=sum(len(p) for _,p,_ in folds),files=len(folds),static=fixed,
                static_best=min(fixed,key=lambda row:row['macro']),
                macro=np.mean([-np.log(p).mean(0) for _,p,_ in folds],axis=0).tolist())


if __name__=='__main__':
    ans=solve()
    print(ans['static'],ans['best'],ans['estimate'])
    save(ROOT/'fit.json',ans)
