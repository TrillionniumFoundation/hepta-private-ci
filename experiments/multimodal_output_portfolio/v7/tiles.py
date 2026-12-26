"""Exact allocation of decoder rows to a batch given predicted joint improvements."""
import itertools
import numpy as np

COST=np.array([sum(x for j,x in enumerate((1,64,48,192)) if m&(1<<j))
               for m in range(16)])


def optimize(scores,budget):
    if scores.ndim!=2 or scores.shape[1]!=16 or not np.all(np.isfinite(scores)):
        raise ValueError('need 16 finite values per row')
    if budget<0 or budget>len(scores)*305 or not isinstance(budget,int):
        raise ValueError('budget out of range')
    # V before the first row is zero at every nonnegative capacity.
    v=np.zeros(budget+1)
    trace=[]
    for row in scores:
        win=np.zeros(budget+1,dtype=int)
        best=v+row[0]
        for m in range(1,16):
            c=COST[m]
            if c>budget:
                continue
            value=v[:budget+1-c]+row[m]
            ok=value>best[c:]
            win[c:][ok]=m
            best[c:][ok]=value[ok]
        v=best
        trace.append(win)
    b=budget
    out=[]
    for arg in trace[::-1]:
        out.append(arg[b])
        b-=COST[out[-1]]
    out=np.array(out[::-1],dtype=int)
    assert b>=0 and np.isclose(scores[np.arange(len(out)),out].sum(),v[-1])
    return out


def test():
    rng=np.random.default_rng(7842)
    for n in (1,2,3):
        choices=np.array(list(itertools.product(range(16),repeat=n)))
        prices=COST[choices].sum(1)
        for _ in range(16):
            y=rng.integers(-11,13,(n,16))
            for b in (0,193*n,int(rng.integers(0,n*305+1)),n*305):
                oracle=y[np.arange(n),choices[prices<=b]].sum(1).max()
                assert oracle==y[np.arange(n),optimize(y,b)].sum()
    print('192 exhaustive allocation checks passed')


if __name__=='__main__':
    test()
