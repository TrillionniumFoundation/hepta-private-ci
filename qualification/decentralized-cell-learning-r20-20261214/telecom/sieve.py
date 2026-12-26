"""Output-sensitive zero-error search over all signed threshold functions up to arity three."""
from itertools import combinations
from bitfit import family, pack
import numpy as np

def screen(bits,p,n,target):
    full=(1<<n)-1
    if target==0:return (),1
    if target==full:return (),0
    lits=[(j,v) for j in range(p) for v in (0,1)]
    m=dict(zip(lits,bits))
    for a in lits:
        if m[a]==target:return (a,),1
    best=None
    def offer(t,op):
        nonlocal best
        if len({j for j,b in t})!=len(t):return
        ordered=tuple(sorted(t))
        key=tuple(j for j,b in ordered),tuple(b for j,b in ordered),op
        if best is None or key<best[0]:
            best=(key,ordered)
    # AND of supersets or OR of subsets. Pair order is lexicographic
    # in signed-literal tuples in the slow oracle, unlike triple order.
    for addition in (False,True):
        possible=[a for a in lits if (m[a]&target)==(m[a] if addition else target)]
        for a,b in combinations(possible,2):
            if a[0]==b[0]:continue
            hit=m[a]|m[b] if addition else m[a]&m[b]
            if hit==target:
                key=(a,b,int(addition))
                if best is None or key<best[0]:
                    best=(key,(a,b))
                break
    if best:
        return best[1],2-best[0][-1]
    # A triple conjunction must cover every positive separately.
    # A | (B & C) is exact iff A is pure and B,C cover the residual
    # positives with no joint negative. Complement handles the dual.
    for dual in (0,1):
        y=target^(full if dual else 0)
        z=m if not dual else {a:full^u for a,u in m.items()}
        possible=[a for a in lits if z[a]&y==y]
        for a,b,c in combinations(possible,3):
            if z[a]&z[b]&z[c]==y:offer((a,b,c),dual)
        for a in lits:
            if z[a]&y!=z[a]:continue
            res=y^z[a]
            viable=[b for b in lits if b[0]!=a[0] and z[b]&res==res]
            for b,c in combinations(viable,2):
                if not (z[b]&z[c]&~y):
                    j=int(b[0]<a[0])+int(c[0]<a[0])
                    offer((a,b,c),3+2*j+dual)
    # Majority is correct iff every agreeing pair is correct, since
    # at least two bits agree. A solution is a triangle of compatible pairs.
    graph={a:set() for a in lits}
    for a,b in combinations(lits,2):
        if a[0]==b[0] or (m[a]^target)&(m[b]^target):continue
        graph[a].add(b)
    for a,adj in graph.items():
        for b in adj:
            for c in adj&graph[b]:
                offer((a,b,c),2)
    if not best:return None
    key,order=best
    op=key[-1]
    if op<=2:
        return order,(3,1,2)[op]
    pos,dual=divmod(op-3,2)
    return order+(order[pos],),2+dual

def train(x,y):
    n,p=x.shape
    full=(1<<n)-1
    bits=[]
    for col in x.T:
        hit=pack(col)
        bits.extend((full^hit,hit))
    weights=np.zeros((p+1,y.shape[1]),np.int64)
    solutions={}
    for k,col in enumerate(y.T):
        tag=pack(col)
        if tag not in solutions:
            sol=screen(bits,p,n,tag)
            if sol is None:
                # Fall back to the exact minimum-disagreement solution.
                best=n+1
                for ext in (0,1):
                    for hit,lits,threshold in family(x,ext):
                        err=(hit^tag).bit_count()
                        if err<best:
                            best=err
                            sol=(lits,threshold)
            solutions[tag]=sol
        literals,t=solutions[tag]
        weights[-1,k]=1-2*t
        for j,v in literals:
            weights[j,k]+=2*(2*v-1)
            weights[-1,k]+=2*(1-v)
    return weights

def oracle_check():
    import bitfit
    rng=np.random.default_rng(841)
    trials=0
    # Complete 3-bit cube plus random panels with conflicting rows.
    x=((np.arange(8)[:,None]>>np.arange(3))&1)
    y=((np.arange(256)[:,None]>>np.arange(8))&1).T
    assert np.array_equal(train(x,y),bitfit.train(x,y))
    trials+=y.shape[1]
    for p in range(3,7):
        for n in (1,5,12,21):
            x=rng.integers(2,size=(n,p))
            y=rng.integers(2,size=(n,16))
            assert np.array_equal(train(x,y),bitfit.train(x,y))
            trials+=y.shape[1]
        x=(np.arange(1<<p)[:,None]>>np.arange(p))&1
        sample=list(family(x,True))
        indices=rng.choice(len(sample),size=min(120,len(sample)),replace=False)
        y=np.array([[(sample[i][0]>>j)&1 for j in range(len(x))] for i in indices]).T
        assert np.array_equal(train(x,y),bitfit.train(x,y))
        trials+=y.shape[1]
    return trials
if __name__=='__main__':
    print(oracle_check())
