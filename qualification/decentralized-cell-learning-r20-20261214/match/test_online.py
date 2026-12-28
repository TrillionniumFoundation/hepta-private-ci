"""Simulated holders. Rebuild every subset and validate conflicting non-jump commands and a fixed lock."""
from online import *
from itertools import combinations
def validate():
    rng=np.random.default_rng(9453)
    for repeat in range(30):
        holders=[]
        parts=[]
        for k in range(5):
            lower=order32(rng.uniform(-4,-3,7))
            upper=order32(rng.uniform(3,4,7))
            prior=np.column_stack([lower,upper])
            new=order32(rng.uniform(-5,5,(17,2)))
            parts.append((prior,new))
            holders.append(packet(prior,new))
        for n in range(1,6):
            for ids in combinations(range(5),n):
                obs=resolve([holders[k] for k in ids])
                assert obs==resolve([holders[k] for k in reversed(ids)])
                ref=np.vstack([parts[k][j] for j in (0,1) for k in ids])
                b,m=sweep(ref[:,0],ref[:,1],7*n,True)
                assert obs==(b,m['hits']-7*n)
    conflicting=span((order32(np.array([[1.,1.]])),np.array([[1,2]])),np.array([[0,3]]))
    assert conflicting[0,0]>=conflicting[0,1]
    print('verified all 930 membership subsets against raw intervals')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    validate()
