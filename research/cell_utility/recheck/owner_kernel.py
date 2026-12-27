"""Compare numeric kernels only. No serialization, service, source retrieval or payment."""
from time import perf_counter_ns as clock
from statistics import median
import json
import numpy as np
from owner_increment import data
from owner_integer import State,S,need


def cost(rows):
    return sum(abs(v).bit_length() for a in rows for v in a)


def one(case):
    rows = data(case)
    target = data(case[:-1]+str(1-int(case[-1])))
    need(target[1:]==rows[1:] and target[0].x==rows[0].x)
    before = State.clean(rows)
    after = State.clean(target)
    expected = after.wire()
    orig = before.wire()
    x = np.asarray([r.x for r in rows],np.float64)/S
    y0,y1 = (np.asarray([r.y for r in a],np.float64) for a in (rows,target))
    delta = y1[0]-y0[0]
    def decompose():
        u,s,v = np.linalg.svd(x,full_matrices=False)
        need(s[-1]>s[0]*1e-8)
        return v.T/s,u.T
    def cache():
        b,c = decompose()
        return (b@c).T.copy(),(b@(c@y0)).T.copy()
    dual,w0 = cache()
    def solve():
        b,c = decompose()
        return (b@(c@y1)).T.astype("<f4")
    def fast():
        return (w0+delta[:,None]*dual[0]).astype("<f4")
    f0 = np.frombuffer(orig,dtype="<f4").reshape(w0.shape)
    d = np.asarray([v*S/before.det for v in before.dual[0]],np.float32)
    shift = delta.astype(np.float32)
    def single():
        return f0+shift[:,None]*d
    def edit():
        return before.correct(0,target[0])
    def update():
        return edit().wire()
    def fresh():
        return State.clean(target).wire()
    def drop():
        return before.remove(0).wire()
    def remaining():
        return State.clean(rows[1:]).wire()
    names = [cache,solve,fast,single,edit,update,fresh,drop,remaining]
    times = {f.__name__:[] for f in names}
    results = {}
    for i in range(len(names)+1):
        for fn in names[i:]+names[:i]:
            t = clock()
            value = fn()
            elapsed = clock()-t
            if i:
                times[fn.__name__].append(elapsed)
            if i==0:
                results[fn.__name__] = value
            else:
                first = results[fn.__name__]
                if fn==cache:
                    need(all(np.array_equal(a,b) for a,b in zip(first,value,strict=True)))
                elif fn in (solve,fast,single):
                    need(np.array_equal(value.view(np.uint32),first.view(np.uint32)))
                else:
                    need(value==first)
            del value
    need(results["edit"]==after and results["update"]==results["fresh"]==expected)
    need(results["drop"]==results["remaining"])
    def ordered(w):
        r = np.zeros((8,len(w)),np.float32)
        a = x.astype(np.float32)
        for i in range(384):
            r += a[:,i,None]*w[None,:,i]
        return r
    def cmp(w):
        ref = np.frombuffer(expected,dtype="<f4").reshape(w.shape)
        z = ordered(w)
        if case.startswith("semantic"):
            right = ((z>=0)==(y1>0)).all(axis=1)
        else:
            def choice(v):
                return v.reshape(8,4,7).argmax(2)
            right = (choice(z)==choice(y1)).all(axis=1)
        return [int((w.view(np.uint32)!=ref.view(np.uint32)).sum()),
                float(abs(w.astype(np.float64)-ref).max()),float(abs(z-y1).max()),int(right.sum())]
    return dict(ns=times,medians={k:median(v) for k,v in times.items()},
                cache64=dual.nbytes+w0.nbytes,
                cache32=f0.nbytes+d.nbytes,
                integer_magnitude_bits=before.det.bit_length()+cost(before.q)+cost(before.w)+cost(before.dual),
                observed={f:cmp(results[f]) for f in ("solve","fast","single")},
                input_svd_bits_different=int((w0.astype("<f4").view(np.uint32)!=f0.view(np.uint32)).sum()))


if __name__=="__main__":
    print(json.dumps(dict(numpy=np.__version__,rows={k:one(k) for k in
           ("semantic0","semantic1","skill0","skill1")}),sort_keys=True,separators=(",",":")))
