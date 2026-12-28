"""Two fixed-width decoding policies and a simulation of exact lazy mixture messages."""
import sys
import time
import json
from pathlib import Path

import numpy as np

from suffix_inputs import LANG, HELD, check, body, sha
from suffix_merge import arrivals_from, collect
from suffix_route import Model, Circuit, advance, posterior
from suffix_evaluate import greedy
from suffix_repeat import remainder
from suffix_train import EOS, RADIX, ORDER


def beam(net,prefix,mixed,width=8):
    v = net.version()
    n = len(prefix)
    h,w = net.start(v,prefix)
    history = h[:,None]
    weight = w[:,None,:]
    mass = np.ones((n,1))
    paths = np.empty((n,1,0),dtype=np.int64)
    row = np.arange(n)[:,None]
    kept = []
    for k in range(8):
        b = mass.shape[1]
        if mixed:
            p = net.predict(v,history.ravel(),8+k).reshape(n,b,len(LANG),RADIX)
            a = (p*weight[:,:,:,None]).sum(axis=2)
        else:
            a = net.pooled(v,history.ravel(),8+k)[0].reshape(n,b,RADIX)
        child = (a[:,:,:EOS]*mass[:,:,None]).reshape(n,-1)
        rank = np.argsort(-child,axis=1,kind="stable")[:,:width]
        parent,y = rank//EOS,rank%EOS
        mass = child[row,rank]
        kept.append(mass.sum(axis=1))
        history = advance(history[row,parent],y)
        paths = np.concatenate((paths[row,parent],y[:,:,None]),axis=2)
        if mixed:
            w2,norm = posterior(weight[row,parent].reshape(-1,len(LANG)),
                                p[row,parent].reshape(-1,len(LANG),RADIX),y.ravel())
            weight = w2.reshape(n,width,len(LANG))
            check(np.max(abs(norm.reshape(n,width)-a[row,parent,y]))<1e-13,"child")
    match = (paths[:,:,None,:]==paths[:,None,:,:]).sum(axis=3)
    reward = (match*mass[:,None,:]).sum(axis=2)
    top = reward.argmax(axis=1)
    trace = np.stack(kept,axis=1)
    check(np.all(mass>0) and np.all(np.diff(trace,axis=1)<1e-13),"retained mass")
    return paths[:,0,:],paths[np.arange(n),top,:],trace


def single(model,h,length,y):
    # Point evaluation in the same recurrence. Never return a whole distribution.
    prob = (model.freq[0,y]+8/RADIX)/model.den[0]
    for k in range(1,min(length,ORDER)+1):
        mark = 1<<(5*k)
        needle = mark|(h & (mark-1))
        j = np.minimum(model.keys.searchsorted(needle),len(model.keys)-1)
        ix, = np.where(model.keys[j]==needle)
        prob[ix] = (model.freq[j[ix],y[ix]]+8*prob[ix])/model.den[j[ix]]
    return prob


def prefix_likelihood(model,prefix):
    h = np.zeros(len(prefix),dtype=np.int64)
    prob = np.ones(len(h))
    for j,y in enumerate(prefix.T):
        prob *= single(model,h,j,y)
        h = advance(h,y)
    return h,prob


def message(model,h,length):
    # One 30-entry vector plus the deepest nonempty smoothing denominator.
    den = np.full(len(h),model.den[0],np.int64)
    for k in range(1,min(length,ORDER)+1):
        mark = 1<<(5*k)
        needle = mark|(h & (mark-1))
        j = np.minimum(model.keys.searchsorted(needle),len(model.keys)-1)
        ix, = np.where(model.keys[j]==needle)
        den[ix] = model.den[j[ix]]
    return model.predict(h,length),den


def sparse(models,prefix):
    starts = [prefix_likelihood(model,prefix) for model in models]
    n,m = len(prefix),len(models)
    h = starts[0][0]
    check(all(np.array_equal(h,s) for s,p in starts),"prefix")
    w = np.stack([p for s,p in starts],axis=1)
    w /= w.sum(axis=1)[:,None]
    front = np.arange(n)
    events = np.zeros((n,m),dtype=np.int64)
    extra = np.zeros(n,dtype=np.int64)
    out = np.full((n,8),-1,dtype=np.int64)
    calls = np.zeros((2,m),dtype=np.int64)
    for j in range(8):
        if not len(front):
            break
        rank = np.argsort(-w,axis=1,kind="stable")
        active = np.ones(len(front),bool)
        got = np.zeros_like(w,dtype=bool)
        values = np.zeros((len(front),m,RADIX))
        for r in range(m):
            for i,model in enumerate(models):
                ask, = np.where(active & (rank[:,r]==i))
                if len(ask):
                    values[ask,i],den = message(model,h[ask],8+j)
                    check(np.all(den>8),"smoothing denominator")
                    calls[0,i] += len(ask)
                    got[ask,i] = True
            partial = (w[:,:,None]*values).sum(axis=1)
            tail = np.partition(partial,-2,axis=1)[:,-2:]
            left = (w*(~got)).sum(axis=1)
            done = active & ((tail[:,1]-tail[:,0]>left+1e-12) | (r==m-1))
            events[front[done],r] += 1
            active[done] = False
            if not active.any():
                break
        y = partial.argmax(axis=1)
        live = y!=EOS
        out[front[live],j] = y[live]
        if j==7:
            break
        scalar = values[np.arange(len(y)),:,y].copy()
        for i,model in enumerate(models):
            ask, = np.where(live & ~got[:,i])
            if len(ask):
                scalar[ask,i] = single(model,h[ask],8+j,y[ask])
                calls[1,i] += len(ask)
                extra[front[ask]] += 1
        front = front[live]
        h = advance(h[live],y[live])
        w = w[live]*scalar[live]
        w /= w.sum(axis=1)[:,None]
    check(int(extra.sum())==int(calls[1].sum()) and
          int(events.sum(axis=0)@np.arange(1,m+1))==int(calls[0].sum()),"call counts")
    return out,events,extra,calls


def inspect(front,events,extra):
    hist = events[front].sum(axis=0)
    vectors = int(hist @ np.arange(1,4))
    scalars = int(extra[front].sum())
    prefix = int(front.sum()*3)
    naive = int(hist.sum()*3)
    return dict(by_depth=hist.tolist(),vectors=vectors,scalar_update=scalars,prefix=prefix,
                dense_vectors=naive,dense_bytes=8*(prefix+naive*31),
                lazy_bytes=8*(prefix+vectors*31+scalars))


def run(plan,sources,other):
    lang,scenarios,x = other
    prefix = x[:,:8]
    net = Circuit(sources)
    start = time.perf_counter_ns()
    dense,choice = greedy(net,net.version(),prefix,lang)
    models = [Model(c) for c in sources.values()]
    t1 = time.perf_counter_ns()
    out,events,extra,calls = sparse(models,prefix)
    t2 = time.perf_counter_ns()
    held = np.isin(scenarios,HELD)
    masks = {l+"-"+key:(lang==i)&mask for i,l in enumerate(LANG)
             for key,mask in (("held",held),("seen",~held))}
    masks["all"] = lang>=0
    rows = dict(lazy={name:inspect(mask,events,extra) for name,mask in masks.items()},
                calls=calls.tolist(),mismatches=int((dense[4]!=out).sum()),
                lazy_output=sha(out.astype(np.int8).tobytes()),
                reference=sha(dense[4].astype(np.int8).tobytes()),
                controls_build_ns=t1-start,sparse_ns=t2-t1)
    print(rows["lazy"]["all"],rows["mismatches"],flush=True)
    for name,flag in (("pool6",False),("mixture",True)):
        t0 = time.perf_counter_ns()
        runs = [beam(net,prefix[i:i+256],flag) for i in range(0,len(prefix),256)]
        best,medoid,mass = [np.concatenate(block) for block in zip(*runs)]
        elapsed = time.perf_counter_ns()-t0
        def view(mask):
            def stats(actions):
                good = actions[mask]==x[mask,8:16]
                return [int(good.sum()),int(good.all(axis=1).sum())]
            return dict(rows=int(mask.sum()),best=stats(best),medoid=stats(medoid),
                        changes=int(np.any(best[mask]!=medoid[mask],axis=1).sum()),
                        mean_mass=mass[mask].mean(axis=0).tolist(),
                        median_tail=float(np.median(mass[mask,-1])))
        rows[name] = dict(beam_ns=elapsed,output=sha(np.stack((best,medoid)).astype(np.uint8).tobytes()),
                          groups={k:view(mask) for k,mask in masks.items()})
        print(name,rows[name]["groups"]["all"],flush=True)
    return rows


def main(archive,folder,*paths):
    plan,meta,first,other = remainder(archive,folder)
    for n,sources in collect(plan,arrivals_from(paths)):
        pass
    check(n==8192,"full scale")
    results = dict(input=meta,other=run(plan,sources,other))
    Path("suffix_beam.json").write_bytes(body(results))


if __name__=="__main__":
    main(*sys.argv[1:])
