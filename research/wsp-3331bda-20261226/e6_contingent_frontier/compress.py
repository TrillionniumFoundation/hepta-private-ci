"""Exact finite occupancy rewrite. Try one then two new components, never add edits."""
from front import F,np,tag,M,fit
from itertools import combinations

def occupancy(s):
    atoms=list(s.flow.table)
    return np.array([[int(row in t) for t in s.trees] for row in atoms],dtype=np.int64)

def compress(s,x,ready,cap=24):
    A=occupancy(s)
    assert A.shape[1]==len(x)
    b=A@np.asarray(x,dtype=np.int64)
    allowed=set(int(i) for i in np.flatnonzero((A[b==0]==0).all(axis=0)))
    kept=sorted(ready&allowed)
    free=sorted(allowed-ready)
    out=dict(total=len(free),old=len(kept),calls=[],trials=0)
    work=x
    budget=len(set(np.flatnonzero(x))-ready)
    for n in range(min(3,budget)):
        for more in combinations(free,n):
            cols=kept+list(more)
            if not cols:
                continue
            out['trials']+=1
            # Float proposes integer coefficients. Check occupancy entry by entry exactly.
            y=np.linalg.lstsq(A[:,cols],b,rcond=None)[0]
            v=[int(round(w)) for w in y]
            if min(v)<0 or sum(v)!=M or sum(bool(w) for w in v)>len(s.batch):
                continue
            z=[0]*s.n
            for a,w in zip(cols,v,strict=True):
                z[a]=w
            if not np.array_equal(A@np.array(z,dtype=np.int64),b):
                continue
            ok=True
            for j in more:
                if z[j]:
                    if len(out['calls'])>=cap:
                        return x,out
                    valid,where=fit(s.p,s.trees[j],'edit')
                    out['calls'].append([j,valid,where])
                    if not valid:
                        ok=False
                        break
            if ok:
                assert np.array_equal(s.costs(x),s.costs(z))
                return z,out
    return work,out

if __name__=='__main__':
    from panels import challenge,target
    from scope import setup,match
    from front import read,hypotheses,auditor
    from clean import Clean
    p=dict(challenge())['92-0']
    old,batch,goal,t=target('92-0',p)
    s,ready,j,b=setup('92-0',p,old,batch,goal)
    H=[Clean(s,law,j) for law in (hypotheses(),auditor())]
    x=[0]*s.n
    for i,d in read('scope.json')['92-0_all']['verified']['plan']:
        x[i]=d
    z,detail=compress(s,x,ready)
    print(detail,match(s,ready,j,H,z,goal))
