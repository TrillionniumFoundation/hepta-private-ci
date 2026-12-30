"""Brute-force tests of clipped-day optimization and the certified paths."""
from itertools import product
import json, sys
from capacity import (load, Options, OUT, np, masks, FEES, ACTIONS, TOL)
from sensitivity import trimmed_max, Alternative


def brute(days,budget):
    keep = masks(len(days))
    best = None
    for costs in product(range(budget+1),repeat=len(days)):
        if sum(costs)>budget:
            continue
        v = [row[i] for row,i in zip(days,costs)]
        score = min(keep @ np.array(v))
        best = score if best is None else max(score,best)
    return best


def test_small():
    rng = np.random.default_rng(10617)
    count = 0
    for n in range(1,7):
        for budget in range(5):
            for _ in range(8):
                # Include negatives, zeros, repeated knots and arbitrary caps.
                daily = np.sort(rng.integers(-4,9,size=(n,budget+1)),axis=1).tolist()
                assert trimmed_max(daily,budget)==brute(daily,budget)
                count += 1
    print('brute-force daily comparisons',count,flush=True)


def rejected(fn):
    try:
        fn()
    except AssertionError:
        return
    raise ValueError('corrupted witness accepted')


def replay(key,features,outcome):
    p,ref,_ = load(key,features,outcome)
    obj = Options(p,ref)
    cert = json.loads((OUT/f'capacity_{key}.json').read_text())
    path = cert['path']
    budget = int(obj.n[path].sum())
    assert obj.upper(cert['prices'],budget)[0] < 0
    rejected(lambda:obj.upper([[0,0,-1]], budget))
    rejected(lambda:obj.upper([[12,0,1]], budget))
    rejected(lambda:obj.upper([],budget))
    rejected(lambda:obj.check([0]*p.hours))
    rejected(lambda:obj.check([80]*p.hours))
    rejected(lambda:obj.check(path[:-1]))
    h,c = np.argwhere((~obj.usable)&(obj.n[None,:]==1))[0]
    corrupted = path.copy()
    corrupted[h]=int(c)
    rejected(lambda:obj.check(corrupted))
    extra = json.loads((OUT / f'sensitivity_{key}.json').read_text())
    v = p.pay.reshape(p.hours,4,3,2)
    a = ACTIONS[ref,:,None]
    raw = np.where(a==0,0.,a*v[:,:,:,0]-v[:,:,:,1])
    for val in (-4,0,1,2,3,4):
        obj2 = Alternative(p,ref,val)
        for i,f in enumerate(FEES):
            price = raw-(a!=0)*f
            b = 0.
            for j in range(3,-1,-1):
                b = np.where(np.isfinite(price[:,j]),np.clip(price[:,j]+15/16*b,-4.,4.),val)
            assert np.max(np.abs(b-obj2.baseline[3*i:3*i+3].T)) < TOL
        if val==4:
            assert np.max(np.abs(obj2.baseline-obj.baseline)) < TOL
        row = extra['paths'][str(val)]
        n = int(obj2.n[row].sum())
        check = obj2.validate(row)
        assert check['calls']+check['puts']==n
        # A feasible budget always survives the necessary-condition test.
        day = obj2.upper_daily(2,n)
        assert trimmed_max(day,n)>0
    print(key,'verified reference, feasible budgets and invalid paths',flush=True)


if __name__=='__main__':
    assert __debug__
    test_small()
    if len(sys.argv)>1:
        replay(*sys.argv[1:])
