"""Hold-out validation of the 8- and 32-probe cases, with no additional fitting."""
from study import *
import quantized
from collections import Counter

def trial(pair):
    i,kind=pair
    seed=100623816+6997*(i*len(CLASSES)+CLASSES.index(kind)+1)
    rng=np.random.default_rng(seed)
    p=permuted(rng)
    q,loc=inject(rng,p,kind)
    train,roots,later,_=data(seed+42)
    x=train[0]
    validation=np.vstack((roots[0][-32:],later[0]))
    reference=net(p,validation)
    assert not set(map(tuple,x)) & set(map(tuple,validation))
    results=[]
    for n in (8,32):
        for dtype in (np.float16,np.float32):
            y=net(p,x[:n]).astype(dtype)
            proposal,count=quantized.solve(q,x[:n],y)
            t,k=apply(q,proposal)
            accepted=(k is not None and np.array_equal(net(t,validation).astype(dtype),reference.astype(dtype)))
            exact=max(float(abs(p[m]-t[m]).max()) for m in KEYS)<=1.e-9
            unchanged=all(np.array_equal(q[m],t[m]) for m in KEYS)
            final=t if accepted else q
            if not accepted:
                assert all(np.array_equal(q[m],final[m]) for m in KEYS)
            hit=bool(k in loc)
            results.append((kind if kind not in KEYS else 'single',dtype.__name__+'_'+str(n),
                    dict(n=1,proposed=int(not unchanged),approved=int(accepted),approved_wrong=int(accepted and not exact),
                    approved_repair=int(accepted and exact),declined=int(k is not None and not accepted),
                    suggested_real_component=int(hit),validation_rows=len(validation))))
    return results
if __name__=='__main__':
    import multiprocessing as mp
    out={}
    with mp.get_context('fork').Pool(3) as pool:
        for rows in pool.imap(trial,[(i,k) for i in range(16) for k in CLASSES]):
            for group,arm,metrics in rows:
                out.setdefault(group,{}).setdefault(arm,Counter()).update(metrics)
    print(json.dumps(dict(seed=100623816,results=out),indent=2))
