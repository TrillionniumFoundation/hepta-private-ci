"""Tighten Jensen by covering both clean maximizers, with integer rechecks."""
from front import F,np,Ordered,integer,linprog,OptimizeWarning,warnings
from floor import adverse,prices

def surviving(h):
    a=h.values
    return [j for j,row in enumerate(a) if not any(min(other-row)>0 for other in a)]

def bound(s,H,prior,goal):
    options=adverse(s,prior,goal)
    values=[prices(s,g) for g in options]
    robust=np.asarray([[float(F(v,d)-goal) for v in r] for r,d in values])
    def run(a,b):
        hp=H[0].values[a]-max(H[0].values[:,prior])
        hq=H[1].values[b]-max(H[1].values[:,prior])
        clean=[(hp,H[0].den),(hq,H[1].den)]
        rows=np.asarray([[float(F(v,d)) for v in y] for y,d in clean])
        mat=np.column_stack((robust.T,rows.T,-np.ones(s.n)))
        m=len(options)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',OptimizeWarning)
            result=linprog(np.r_[np.zeros(m+2),1.],A_ub=mat,b_ub=np.zeros(s.n),
                 A_eq=np.r_[np.zeros(m),1.,1.,0.][None,:],b_eq=np.ones(1),
                 bounds=[(0,None)]*(m+2)+[(None,None)],method='highs-ds',
                 options=dict(threads=1,dual_feasibility_tolerance=1.e-10,
                              primal_feasibility_tolerance=1.e-10))
        assert result.success,result.message
        v=[max(0,round(float(a)*(1<<42))) for a in result.x[:-1]]
        terms=[(x,t) for x,t in zip(v,values+clean,strict=True) if x]
        den=sum(v[-2:])
        assert den>0
        upper=max(sum(F(k*z[j],d) for k,(z,d) in terms)-sum(v[:-2])*goal for j in range(s.n))
        return max(F(0),-upper/den)
    return min(run(a,b) for a in surviving(H[0]) for b in surviving(H[1]))
