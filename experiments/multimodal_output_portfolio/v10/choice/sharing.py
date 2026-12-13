"""Partially shared errors. Exact integral of all four-block feedback plans."""
from belief import BITS,TREES,OPEN,ETA,np,json,law,tables
from itertools import combinations_with_replacement,product
import hashlib
FLIP=(.0,.02,.05,.1,.2,.35,.5)
START=np.array(list(combinations_with_replacement(range(4),4)))
NEXT=np.array(list(product(range(3),repeat=4)))
PRIVATE=np.array(list(combinations_with_replacement(range(36),4)))
D=np.count_nonzero(BITS[:,None]!=BITS,axis=2)


def first(x,tol=1.e-13):
    return int(np.argmax(x<=x.min()+tol))


def solve(p,L,e,locked=None):
    prob=e**D*(1.-e)**(4-D)
    assert np.allclose(prob.sum(1),1.)
    transform=np.exp(ETA*L/4)
    # For each tree and common state, one block's conditional exponential moment.
    each=transform@prob.T
    z=each[PRIVATE[:,0]].copy()
    for j in range(1,4):
        z*=each[PRIVATE[:,j]]
    private=z@p
    ix=first(private)
    # A table entry includes the likelihood of the first observed bit.
    factors=np.empty((4,2,3,16))
    for i in range(4):
        for y in range(2):
            m=transform[OPEN[TREES[OPEN,0]==i]]
            factors[i,y]=(m*(BITS[:,i]==y))@prob.T
    objectives=[]
    routes=[]
    for a in START:
        x=np.ones((16,81,16))
        for j in range(4):
            x*=factors[a[j],BITS[:,j,None],NEXT[None,:,j]]
        score=x@p
        # Labeled blocks, sorted first actions, then lexicographic second actions.
        act=np.argmax(score<=score.min(1)[:,None]+1.e-13,axis=1)
        routes.append(act)
        objectives.append(float(score[np.arange(16),act].sum()))
    i=first(np.array(objectives))
    q=routes[i]
    if locked is None:
        transfer=None
    else:
        j,z=locked
        y=START[j]
        t=np.ones((16,16))
        for b in range(4):
            t*=factors[y[b],BITS[:,b],NEXT[z,b]]
        transfer=float(np.log(t.sum(0)@p)/ETA)
    alpha=objectives[i]
    assert alpha<=private[ix]+3.e-12
    if transfer is not None:
        assert np.log(alpha)/ETA<=transfer+3.e-12
    answer=dict(first=int(i),route=bytes(q.tolist()).hex(),private_ids=PRIVATE[ix].tolist(),
                private=float(np.log(private[ix])/ETA),shared=float(np.log(alpha)/ETA),transfer=transfer)
    return answer,(i,q)


def run_sharing():
    p,w=law()
    _,L=tables(w)
    result=[]
    for prior,t in zip(p,L,strict=True):
        _,locked=solve(prior,t,.02)
        row=[solve(prior,t,e,locked)[0] for e in FLIP]
        assert abs(row[1]["transfer"]-row[1]["shared"])<1.e-10
        assert abs(row[-1]["private"]-row[-1]["shared"])<1.e-10
        result.append(row)
    return result


if __name__=="__main__":
    with open("result.json","w") as f:
        json.dump(run_sharing(),f,separators=(",",":"),allow_nan=False)
