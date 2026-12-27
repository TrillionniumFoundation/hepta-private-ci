"""Exact post-rounding checks, with finite dyadic-mass exchanges."""
from pool import F,np,Graph,HEAD,ALL,W,D,NEXT,GAP,verify
from cascade import solve,M,Ordered,Constraints

def refine(test,x,allowed,goal,steps=(1,2,4,8,16)):
    s=test.s
    trials=0
    z=s.costs(x)
    atoms=[j for j,d in enumerate(x) if d]
    for n in steps:
        for j in atoms:
            if x[j]<n:
                continue
            for k in sorted(allowed):
                if k==j:
                    continue
                trials+=1
                v=z+n*(s.A[:,:,:,k]-s.A[:,:,:,j])
                ok,proof=test.fixed(v,goal,M)
                if ok:
                    y=x.copy()
                    y[j]-=n
                    y[k]+=n
                    assert np.array_equal(v,s.costs(y))
                    return y,dict(trials=trials,count=n,give=j,take=k)
    return None,dict(trials=trials)

def reduced(z):
    d=np.zeros_like(W)
    ids=ALL
    from sparse import topk
    for k in (len(W),1000,500,300,220,196):
        ids=topk(d,ids,k)
        x=np.zeros_like(W)
        x[ids]=d[ids]
        for j in range(12):
            c=z.chord(x,ids)
            x[ids]=.7*c[ids]+.3*x[ids]
        d=x
    return d,ids
