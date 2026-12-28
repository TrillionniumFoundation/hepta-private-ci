"""Exact fitting by packed binary disagreements with early exit at zero."""
import run
from itertools import combinations,product
import numpy as np

def pack(col):
    return int.from_bytes(np.packbits(col,bitorder='little').tobytes(),'little')

def family(x,three):
    n,p=x.shape
    full=(1<<n)-1
    bits=[pack(col) for col in x.T]
    literals=[(j,v) for j in range(p) for v in (0,1)]
    m={(j,v):bits[j] if v else bits[j]^full for j,v in literals}
    if not three:
        yield 0,(),1
        yield full,(),0
        for l in literals:yield m[l],(l,),1
        for a,b in combinations(literals,2):
            if a[0]==b[0]:continue
            yield m[a]&m[b],(a,b),2
            yield m[a]|m[b],(a,b),1
        return
    for idx in combinations(range(p),3):
        for signs in product(range(2),repeat=3):
            abc=tuple(zip(idx,signs))
            a,b,c=map(m.get,abc)
            yield a&b&c,abc,3
            yield a|b|c,abc,1
            yield (a&b)|(a&c)|(b&c),abc,2
            for j in range(3):
                t=abc[j:]+abc[:j]
                a,b,c=map(m.get,t)
                yield a|(b&c),t+(t[0],),2
                yield a&(b|c),t+(t[0],),3

def train(x,y,arity=3):
    assert arity in (2,3)
    cache={}
    result=[]
    scores=[]
    for col in y.T:
        tag=pack(col)
        if tag not in cache:
            minimum=len(x)+1
            for extend in range(arity-1):
                if not minimum:break
                for hit,lit,threshold in family(x,extend):
                    loss=(tag^hit).bit_count()
                    if loss<minimum:
                        best=(lit,threshold)
                        minimum=loss
                        if not minimum:break
            cache[tag]=(best,minimum)
        (lit,threshold),minimum=cache[tag]
        w=np.zeros(x.shape[1]+1,np.int64)
        w[-1]=1-2*threshold
        for j,v in lit:
            w[j]+=2*(2*v-1)
            w[-1]+=2*(1-v)
        result.append(w)
        scores.append(minimum)
    a=np.stack(result).T
    assert list(np.sum(((x@a[:-1]+a[-1])>0)!=y,axis=0))==scores
    return a
