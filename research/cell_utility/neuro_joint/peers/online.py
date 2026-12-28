"""Loss feedback arrives strictly after an entire time step. No host access or action execution."""
import math

import numpy as np

from hia_online.check import require

ETA = .5
ARMS = ("raw","self","uniform","linked","two")


def soft(total):
    u = np.exp(-ETA*(total-total.min(axis=1,keepdims=True)))
    return u/u.sum(axis=1,keepdims=True)


def sparse(p,owner):
    order = sorted(range(len(p)),key=lambda k:(-p[k],k!=owner,k))[:2]
    x = np.zeros_like(p)
    x[order] = p[order]
    return x/x.sum(),max(0.,1.-x.sum()),tuple(sorted(order))


def metrics(p,y):
    return float(np.mean((p-y)**2)),float(np.mean((p>.5+1e-12)*(y==1)+(p<.5-1e-12)*(y==0)))


def play(tasks,period,trace=False):
    require(type(period) is int and period>=0 and len(tasks)>=1,"sync")
    n = len(tasks[0])
    k = tasks[0][0][0].shape[1]
    require(n>1 and k>0,"width")
    base = np.zeros((n,k))
    links = np.zeros((n,n))
    previous = [None]*n
    changes = np.zeros(n,dtype=int)
    stale = soft(base)
    records = np.zeros((len(tasks),n,len(ARMS),2))
    decisions = []
    dropped = 0
    omitted = np.zeros(n)
    active = np.zeros(n,dtype=int)
    traffic = 0
    for t,batch in enumerate(tasks):
        current = soft(base)
        peer = soft(links)
        require(n==len(batch),"unaligned task")
        # At the prediction boundary, every action distribution is immutable for the full batch.
        frozen = []
        for i,(features,y) in enumerate(batch):
            require(features.shape==(len(y),k) and np.isin(y,[0,1]).all() and
                    np.isin(features,[0.,.5,1.]).all(),"panel")
            available = stale.copy()
            available[i] = current[i]
            p = peer[i]
            top,delta,order = sparse(p,i)
            if previous[i] is not None and previous[i]!=order:
                changes[i] += 1
            previous[i] = order
            pred = features@available.T
            full,thin = pred@p,pred@top
            frozen.append((pred,[features[:,0],pred[:,i],pred.mean(axis=1),full,thin],delta))
        if trace:
            decisions.append([v[1][3].copy() for v in frozen])
        for i,((features,y),(p,forecast,delta)) in enumerate(zip(batch,frozen,strict=True)):
            if not len(y):
                records[t,i] = np.nan
                dropped += 1
                continue
            records[t,i] = [metrics(f,y) for f in forecast]
            active[i] += 1
            omitted[i] += delta
            base[i] += ((features-y[:,None])**2).mean(axis=0)
            links[i] += ((p-y[:,None])**2).mean(axis=0)
        if period and (t+1)%period==0 and t+1<len(tasks):
            stale = soft(base)
            traffic += 1
    self_loss,learned,thin = (np.nansum(records[:,:,ARMS.index(key),0],axis=0)
                              for key in ("self","linked","two"))
    assert_bound(base,links,self_loss,learned,thin,omitted)
    final = soft(links)
    report = dict(tasks=len(tasks),missing=dropped,updates=traffic,
                  simultaneous_sends=traffic*n,payload_bytes=traffic*n*k*8,
                  point_to_point_bytes=traffic*n*k*8*(n-1),active=active.tolist(),
                  best_static=base.min(axis=1).tolist(),self_loss=self_loss.tolist(),
                  best_stream=links.min(axis=1).tolist(),peer_loss=learned.tolist(),
                  top2_loss=thin.tolist(),top2_omitted=omitted.tolist(),
                  top2_changes=changes.tolist(),final=final.tolist())
    return report,records,decisions


def assert_bound(base,links,self_loss,learned,thin,omitted):
    require(np.allclose(np.diag(links),self_loss,atol=1e-10,rtol=0),"self mismatch")
    for result,components in ((self_loss,base),(learned,links)):
        require((result-components.min(axis=1)<=math.log(components.shape[1])/ETA+1e-10).all(),
                "exp-concavity")
    require((thin-learned<=2*omitted+1e-10).all(),"mass bound")


def summarize(records):
    result = {}
    rng = np.random.default_rng(2412267)
    draws = rng.integers(0,len(records),(4000,len(records)))
    for j,name in enumerate(ARMS):
        result[name] = dict(zip(("brier","accuracy"),np.nanmean(records[:,:,j],axis=(0,1)).tolist()))
    passed = result["linked"]["accuracy"]>=result["self"]["accuracy"]
    for name in ("self","uniform"):
        d = records[:,:,ARMS.index("linked"),0]-records[:,:,ARMS.index(name),0]
        sums = np.nansum(d,axis=1)
        sizes = np.isfinite(d).sum(axis=1)
        draws_mean = sums[draws].sum(axis=1)/sizes[draws].sum(axis=1)
        lo,hi = np.quantile(draws_mean,[.025,.975])
        result["linked_minus_"+name] = dict(mean=float(np.nanmean(d)),interval=[float(lo),float(hi)])
        passed = passed and hi<0 and np.nanmean(d)<0
    return dict(result,passes=bool(passed))
