"""Finite game over admitted policies. Approximate LP, integer primal/dual checks."""
from pool import F,np
from matrix import Constraints,integer,M
from ordered import Ordered
from scipy.optimize import linprog,OptimizeWarning
import warnings

def round_prob(v):
    assert np.isfinite(v).all() and len(v)
    p=M*np.maximum(v,0.)/sum(np.maximum(v,0.))
    a=[int(x) for x in p]
    left=M-sum(a)
    assert 0<=left<=len(a)
    for j in np.argsort(-(p-np.array(a)),kind='stable')[:left]:
        a[j]+=1
    assert min(a)>=0 and sum(a)==M
    return a

def solve(s,allowed):
    ids=sorted(set(allowed))
    assert min(ids)>=0 and max(ids)<s.n
    lookup={}
    def add(k):
        if k in lookup:
            return False
        lookup[k]=s.inequality(k)[ids]
        return True
    for i in ids:
        _,key=s.separate(s.A[:,:,:,i])
        add(key)
    best=upper=None
    solution=None
    for it in range(1,41):
        rows=list(lookup.values())
        g=np.asarray(rows,dtype=float)/float(s.d)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',OptimizeWarning)
            res=linprog(np.r_[np.zeros(len(ids)),-1.],
                A_ub=np.column_stack((-g,np.ones(len(g)))),b_ub=np.zeros(len(g)),
                A_eq=np.r_[np.ones(len(ids)),0.][None,:],b_eq=np.ones(1),
                bounds=[(0,None)]*len(ids)+[(None,None)],
                method='highs-ds',options=dict(threads=1,dual_feasibility_tolerance=1.e-10,
                                        primal_feasibility_tolerance=1.e-10))
        if not res.success:
            break
        dual=round_prob(-res.ineqlin.marginals)
        opt=F(max(integer(dual)@np.asarray(rows,dtype=object)),s.d*M)
        if upper is None or opt<upper:
            upper=opt
            proof=[(k,v) for k,v in zip(lookup,dual,strict=True) if v]
        x=[0]*s.n
        for j,w in zip(ids,round_prob(res.x[:-1]),strict=True):
            x[j]=w
        score,flags=s.proc.worst(s.costs(x))
        lo=F(score.min(),s.d*M)
        if best is None or best<lo:
            best=lo
            solution=x
        assert upper>=best
        if upper-best<F(1,10**10):
            break
        level=F(float(res.x[-1]))-F(1,10**10)
        violated=score*level.denominator<level.numerator*s.d*M
        changed=False
        for a,b in np.argwhere(violated):
            changed|=add((int(a),int(b),int(flags[a,b])))
        if not changed:
            break
    assert solution is not None and best==s.assess(solution)[0]
    return best,solution,dict(high=str(upper),proof=proof,iterations=it)
