"""Independent exhaustive tiny baselines and a strict adaptive advantage example."""
from itertools import product
import random
import numpy as np
from tree import decide, fixed, grow, masks
from solver import collect, fit


def event(label,flag):
    s = frozenset({('a','x'), ('flag','x')} if flag else {('a','x')})
    return (label,('x',)),s,(s-{('a','x')})|{('b','x')}


def tensors(logs):
    a,m,n = map(np.array,zip(*(masks(g) for g in logs),strict=True))
    return a,m,n.astype(np.uint32)


def tiny():
    # In one environment the second 0 reveals no new name. In the other it does.
    logs = [[[event(x,0) for x in s] for s in group] for group in
            [('aaa','bbb','aaa','aaa'), ('abb','aaa','ccc','aaa')]]
    a,t,n = tensors(logs)
    target = np.bitwise_or.reduce(t[:,:,-1],axis=1)
    assert fixed(t,target,3)['fixed'][0]==1
    v,h,tree = grow(a,t,target,3,0,depth=2)
    assert v==h==2 and grow(a,t,target,3,1,depth=2)[0]==0
    for i,row in enumerate(a):
        u = decide(tree,3,row)
        assert u==decide(tree,3,[[str(10-int(x)) for x in s] for s in row])
        assert sum(u)==3


def exhaustive(logs,b=3):
    a,t,_ = tensors(logs)
    target = np.bitwise_or.reduce(t[:,:,-1],axis=1)
    truth = [fit(collect(e for s in group for e in s)) for group in logs]
    scores = {}
    for counts in product(range(b+1),repeat=4):
        if sum(counts)==b:
            scores[counts] = [fit(collect(e for s,q in zip(g,counts,strict=True)
                                        for e in s[:q]))==truth[i] for i,g in enumerate(logs)]
    assert fixed(t,target,b)['fixed'][0]==max(map(sum,scores.values()))
    best = 0
    for first,second,left,right in product(range(4),repeat=4):
        wins = 0
        for i,g in enumerate(logs):
            equal = g[first][0][0][0]==g[second][int(first==second)][0][0]
            sources = [first,second,left if equal else right]
            wins += scores[tuple(sources.count(j) for j in range(4))][i]
        best = max(best,wins)
    assert grow(a,t,target,b,0,depth=2)[0]==best


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    tiny()
    rng = random.Random(48)
    for _ in range(16):
        exhaustive([[[event(rng.choice('ab'),rng.randrange(2)) for _ in range(3)]
                     for _ in range(4)] for _ in range(8)])
    print('ok')
