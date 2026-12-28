"""Use quantized Bellman margins or switch to exact dyadic sums near ties."""
from functools import lru_cache
import math
import json
from pathlib import Path
import sys
import tempfile
import numpy as np
from attest import build, WEIGHTS, ROW
from recourse import TILES

S=1<<32


def safe(call,data,budget):
    v=np.asarray(data,dtype='float64')
    if v.shape!=(4,8) or not np.isfinite(v).all() or v.min()<0 or v.max()>ROW/S:
        raise ValueError('bad conditional moments')
    if type(budget)!=int or not 4<=budget<=1220:
        raise ValueError('bad budget')
    q=np.rint(v*S).astype(np.int64).tolist()
    @lru_cache(None)
    def two(i,b):
        if i==4:
            return 0,math.inf,()
        tail=[two(i+1,b-w)[0] if b>=w else -1 for w in WEIGHTS]
        answer=call([b]+q[i]+tail)
        if answer<0:
            raise ValueError('native step rejected')
        best,j=divmod(answer,8)
        _,other,suffix=two(i+1,b-WEIGHTS[j])
        runner=min([q[i][j]+other]+[q[i][k]+x for k,x in enumerate(tail) if x>=0 and k!=j])
        return best,runner,(j,)+suffix
    cap=(budget-4)//16
    best,second,idx=two(0,cap)
    if second-best>4:
        return idx,False
    # Binary64 costs are exact dyadic rationals. The common denominator is
    # a power of two even in the subnormal regime.
    values=[[float(x).as_integer_ratio() for x in row] for row in v]
    den=max(y for row in values for x,y in row)
    z=[[x*(den//y) for x,y in row] for row in values]
    @lru_cache(None)
    def exact(i,b):
        if i==4:
            return 0,()
        return min((z[i][k]+price,(k,)+path) for k,w in enumerate(WEIGHTS) if w<=b
                   for price,path in [exact(i+1,b-w)])
    return exact(0,cap)[1],True


def run(backend):
    if not __debug__:
        raise SystemExit('assertions required')
    with tempfile.TemporaryDirectory() as temp:
        record=dict(vm=0,machine=0)
        call=build(backend,Path(temp),record)
        rng=np.random.default_rng(61456)
        # Exhaustive oracle has exact integer numerators and a fixed denominator.
        masks=np.indices((8,)*4).reshape(4,-1).T
        cost=TILES[masks].sum(1)
        D=1<<48
        counts={}
        for name,g in [('typical',D),('close',1<<16),('tie',1)]:
            fall=0
            for j in range(256):
                raw=D+rng.integers(0,g,(4,8))
                cap=int(rng.integers(4,1221)) if j<128 else 772
                idx,fallback=safe(call,raw/D,cap)
                scores=np.where(cost<=cap,raw[np.arange(4),masks].sum(1),1<<60)
                assert tuple(masks[scores.argmin()])==idx
                fall+=fallback
            counts[name]=dict(correct=256,fallback=fall)
        record['cases']=counts
        print(json.dumps(record,indent=2))


if __name__=='__main__':
    run(Path(sys.argv[1]))
