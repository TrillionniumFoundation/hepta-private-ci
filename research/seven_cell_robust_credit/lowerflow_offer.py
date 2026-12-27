"""Action bounds from observed component ranges, for a fresh splitrisk run."""
from hashlib import sha256
import json
from pathlib import Path
import time

import numpy as np

from splitrisk_offer import G, GRID, N, S, U, ZERO, check, get, inputs, packed, panel

FRESH = 3742209
SHIFT = 2**44
ARMS = ("history","current","present_only","empirical_protected","maximin","pooled","hold")


def observe(a,b):
    return [(np.concatenate([x[:,0],y[:,0]],axis=1)*1024).astype(np.int64)
            for x,y in zip(a[:4],b[:4],strict=True)]


def box(observations,retain):
    arrays = [np.concatenate(x,axis=1) for x in zip(*observations,strict=True)]
    r,p,q,d = arrays
    def range_of(v,noise,center,span):
        lo = np.maximum(v.max(1,keepdims=True)-noise,center-span)
        hi = np.minimum(v.min(1,keepdims=True)+noise,center+span)
        check(np.all(lo<=hi))
        return lo-noise,hi+noise
    group = np.arange(len(r)).reshape(-1,1,1)%4
    noise = np.where(group<2,56,10)+np.where(group%2==0,56,10)+3
    # Observations from other generations allow two independent shifts of up to 8.
    # A one-generation observer cannot reuse the first generation's observations.
    def slope(target):
        lo,hi = -52,52
        for g,obs in enumerate(observations):
            values = obs[1]
            shift = 0 if g==target else 16
            lo = np.maximum(lo,values.max(1,keepdims=True)-noise-shift)
            hi = np.minimum(hi,values.min(1,keepdims=True)+noise+shift)
        check(np.all(lo<=hi))
        return lo-noise,hi+noise
    pl,ph = slope(len(observations)-1)
    if retain is not None:
        rl,rh = slope(retain)
        pl,ph = np.minimum(pl,rl),np.maximum(ph,rh)
    return range_of(r,16,0,40),(pl,ph),range_of(q,60,512,144),range_of(d,36,0,136)


def difference(lo,hi):
    return np.maximum(hi[...,0:1]-lo[...,1:2],hi[...,1:2]-lo[...,0:1])


def certify(bounds,native=None):
    (rl,rh),(pl,ph),(ql,qh),(dl,dh) = bounds
    x = GRID[None,:,:]
    dhat = np.maximum(abs(dl),abs(dh))
    gap = np.full_like(rl[...,0:1],224)
    rdiff,qdiff = difference(rl,rh),difference(ql,qh)
    check(np.all((rdiff>=0)&(rdiff<=112)&(qdiff>=0)&(qdiff<=408)))
    check(dhat.max()<=172 and max(abs(pl).max(),abs(ph).max())<=167)
    drift = (dhat*abs(x)+S-1)//S
    low,high = ql-drift,qh+drift
    check(low.min()>=0 and high.max()<=1024)
    direct = np.where(x>=0,pl,ph)*x
    w = np.zeros_like(direct)
    for _ in range(10):
        a,b = w[...,0:1],w[...,1:2]
        limit = np.where(a<=b,high,low)
        weighted = a*limit+b*(1024-limit)
        t = np.where(weighted>=0,3,7)*weighted//8192
        if native is not None:
            t = native(a,b,limit,t)
        cost = (7*dhat*gap*abs(x)+8191)//8192
        w = direct-cost+t
        check(abs(w).max()<=SHIFT)
        gap = rdiff+(7*qdiff*gap+8191)//8192
        check(gap.max()<=224)
    a,b = w[...,0],w[...,1]
    total = 832*np.minimum(a,b)+192*np.maximum(a,b)
    margin = total//(1024*2**25)-1
    check(np.all(margin[:,ZERO]==-1))
    margin[:,ZERO] = 0
    return margin


def choose(rank):
    best = rank.argmax(1)
    return np.where(get(rank,best)>0,best,ZERO)


def stats(chosen,margin,c,r):
    advance = chosen!=ZERO
    def summary(values):
        viable = get(values,chosen)
        total = viable.sum(1)
        return dict(gain=int(total.sum()),losses=int((total<0).sum()),wins=int((total>0).sum()),
                    worst=int(viable.min()),sample_losses=int((viable<0).sum()))
    return dict(changed=int(advance.sum()),by_group=[int(advance[i::4].sum()) for i in range(4)],
                bound=int(get(margin,chosen).sum()),fresh=summary(c),retention=summary(r))


def campaign(n,seed,cuda=False,native=None):
    history = []
    deployments = []
    digest = sha256()
    for g in range(G):
        a,b = (inputs(n,seed,g,s) for s in (0,1))
        history.append(observe(a,b))
        for v in history[-1]:
            digest.update(packed(v))
        # The common comparator is always the zero policy. Recompute all choices.
        full = certify(box(history,0),native)
        last = certify(box(history[-1:],-1 if g else 0))
        active = certify(box(history,None))
        check(np.all((active>=full)&(full>=last)))
        scores = [panel(v,cuda).sum(2) for v in (a,b)]
        for v in scores:
            digest.update(packed(v))
        x,y = [v-v[:,ZERO:ZERO+1] for v in scores]
        weak = np.minimum(x,y)
        picks = np.stack([choose(full),choose(last),choose(active),
                          choose(np.where(full>0,weak,0)),choose(weak),choose(x+y),
                          np.full(n,ZERO,dtype=np.int64)])
        for bound in (full,last,active):
            check(np.all(bound[::4]<=0))
            digest.update(packed(bound))
        digest.update(packed(picks))
        deployments.append((picks,full,last,active))
    decision = digest.hexdigest()
    assessment = sha256()
    def outcome(g,s):
        value = panel(inputs(n,seed,g,s),cuda)
        assessment.update(packed(value))
        return value-value[:,ZERO:ZERO+1,:]
    old = outcome(0,3)
    rows = []
    for g,(picks,full,last,active) in enumerate(deployments):
        c = outcome(g,2)
        check(np.all((c>=active[...,None]) & (old>=full[...,None])))
        margins = [full,last,active,full,full,full,full]
        arms = {name:stats(selected,lower,c,old)
                for name,selected,lower in zip(ARMS,picks,margins,strict=True)}
        rows.append(dict(generation=g+1,arms=arms,strict=int((full>last).sum()),
                         extra=int(((full>0)&(last<=0)).sum()),
                         extra_lineages=int(((full.max(1)>0)&(last.max(1)<=0)).sum()),
                         retention_veto=int(((active>0)&(full<=0)).sum()),
                         protected=int((full>0).sum())))
    return dict(n=n,seed=seed,rows=rows,decisions=decision,assessment=assessment.hexdigest())


if __name__=="__main__":
    import torch
    check(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name())
    torch.cuda.reset_peak_memory_stats()
    begin = time.monotonic_ns()
    report = campaign(N,FRESH,cuda=True)
    torch.cuda.synchronize()
    peak = torch.cuda.max_memory_allocated()
    check(peak>0)
    receipt = dict(result=report,gpu=torch.cuda.get_device_name(),torch=str(torch.__version__),
                   cuda=str(torch.version.cuda),numpy=np.__version__,wall_ns=time.monotonic_ns()-begin,
                   peak_gpu_bytes=peak)
    with Path("lowerflow_device.json").open("x",encoding="utf-8") as out:
        out.write(json.dumps(receipt,sort_keys=True,allow_nan=False)+"\n")
