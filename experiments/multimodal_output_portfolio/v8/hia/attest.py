"""Independent enumeration and stress tests for the Q32 native four-row policy."""
from pathlib import Path
import tempfile
import itertools
import json
import sys
import numpy as np
from check import build, TILES, ROW, TAIL, WEIGHTS, late_actions


def step(args):
    cap=args[0]
    x=args[1:9]
    t=args[9:]
    if not 0<=cap<=76 or not all(0<=v<=ROW for v in x):
        return -1
    if any(not (0<=v<=TAIL if cap>=w else v==-1) for v,w in zip(t,WEIGHTS)):
        return -1
    return min(8*(a+b)+i for i,(a,b) in enumerate(zip(x,t)) if b!=-1)


def policy(call,rows,budget):
    if len(rows)!=4 or not 4<=budget<=1220:
        raise ValueError('need four rows and feasible cap')
    cap=(budget-4)//16
    value=[0]*(cap+1)
    trace=[]
    for row in reversed(rows):
        cur=[]
        for b in range(cap+1):
            tail=[value[b-w] if b>=w else -1 for w in WEIGHTS]
            choice=call([b]+row+tail)
            if choice<0:
                raise ValueError('invalid DP entry')
            cur.append(choice)
        trace.append([v%8 for v in cur])
        value=[v//8 for v in cur]
    acts=[]
    for pick in reversed(trace):
        acts.append(pick[cap])
        cap-=WEIGHTS[acts[-1]]
    assert cap>=0
    return value[-1],acts


def stress(call,record,rng):
    record.update(reject=0)
    for i in range(5000):
        b=int(rng.integers(77))
        x=rng.integers(ROW+1,size=8).tolist()
        t=[int(rng.integers(TAIL+1)) if w<=b else -1 for w in WEIGHTS]
        a=[b]+x+t
        if i%3==0:
            j=int(rng.integers(len(a)))
            a[j]=[-(1<<63),-1,77,ROW+1,TAIL+1,(1<<63)-1][(i//3)%6]
        y=call(a,i<128)
        assert y==step(a)
        record['reject']+=int(y==-1)
    for b in range(77):
        a=[b]+[ROW]*8+[TAIL if w<=b else -1 for w in WEIGHTS]
        assert call(a,True)==8*(ROW+TAIL)


def check_batch(call,record,rng):
    assert np.array_equal(1+16*np.array(WEIGHTS),TILES)
    masks=np.array(list(itertools.product(range(8),repeat=4)))
    costs=TILES[masks].sum(1)
    S=1<<32
    regret=flips=stable=cases=0
    for j in range(1217+512):
        cap=4+j if j<1217 else 772
        vals=rng.uniform(.5,4,(4,8))
        if j>=1217:
            vals=1+(vals-2)/S
        q=np.rint(vals*S).astype(np.int64)
        assert q.max()<=ROW
        amount,idx=policy(call,q.tolist(),cap)
        scores=np.where(costs<=cap,q[np.arange(4),masks].sum(1),1<<60)
        a=scores.argmin()
        assert amount==scores[a] and idx==masks[a].tolist()
        raw=np.where(costs<=cap,vals[np.arange(4),masks].sum(1),np.inf)
        b=raw.argmin()
        err=raw[a]-raw[b]
        regret=max(regret,err)
        flips+=int(a!=b)
        if np.partition(scores,1)[1]-amount>4:
            assert a==b
            stable+=1
        if j<1217:
            assert late_actions(vals,cap).tolist()==idx
        cases+=1
    assert 0<regret<=4/S
    record.update(exhaustive_sets=cases,strict_margins=stable,near_tie_flips=flips,
                  worst_regret=float(regret),regret_bound=4/S)


def audit(backend):
    if not __debug__:
        raise ValueError('assertions required')
    with tempfile.TemporaryDirectory() as tmp:
        record=dict(vm=0,machine=0)
        call=build(backend,Path(tmp),record)
        rng=np.random.default_rng(92816542)
        stress(call,record,rng)
        check_batch(call,record,rng)
        print(json.dumps(record,indent=2))


if __name__=='__main__':
    audit(Path(sys.argv[1]))
