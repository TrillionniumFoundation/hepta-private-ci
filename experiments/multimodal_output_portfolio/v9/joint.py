"""Learn a distribution over complete policies on the selection set only.

At test, probabilities are frozen. Expectations integrate over a single policy
draw per request. The columns may themselves react to purchased observations.
"""
import media as m
import timing
from media import np, json, Path, sys
from scipy.optimize import minimize, linprog


def columns(actors,x,p,moments):
    plans = [np.full(len(actors),i,dtype=int) for i in range(21)]
    names = [str(j)+str(k) for j,k in m.PLANS]
    fit = np.flatnonzero(actors<48)
    for t in (1,2):
        for j in range(1,5):
            ids = np.array([m.PLANS.index((j,k)) for k in range(1,5)])
            z = timing.design(x,p,t,j)
            target = moments[:,ids]-moments[:,ids[:1]]
            delta = m.ridge(z,target,fit,np.arange(len(z)),.12)
            plans.append(ids[delta.argmin(1)])
            names.append(("early" if t==1 else "late")+str(j))
    return np.column_stack(plans), names


def coefficients(a,p,y,w,moments,age,choices,selected):
    # Joint product Gaussian kernel on actual delivered arrays and target.
    # Construct pairwise distances in three versions per head plus target.
    n = len(selected)
    d = np.zeros((n,22,22))
    for j in range(4):
        z = np.stack([r[j][selected] for r in p]+[y[j][selected]],1)
        gram = (z @ z.transpose(0,2,1))/z.shape[2]
        diag = np.diagonal(gram,axis1=1,axis2=2)
        distances = np.maximum(0., diag[:,:,None]+diag[:,None,:]-2*gram)
        idx = np.r_[age[:,j],3]
        d += distances[:,idx[:,None],idx[None,:]]*(2 if j==0 else 1/w[j])/4
    k = np.exp(-d)
    h = k[:,:21,:21] - k[:,21:,:21] - k[:,:21,21:] + 1.
    idx = np.arange(n)
    c = choices[selected]
    matrices = h[idx[:,None,None],c[:,:,None],c[:,None,:]]
    costs = np.array([(np.array([0,4,960,100,600])[[j,k]]).sum()/1664
                      for j,k in m.PLANS])
    risk = moments[selected][idx[:,None],c]
    groups = a[selected]
    def by_actor(v):
        return np.array([v[groups==i].mean(0) for i in np.unique(groups)])
    return tuple(map(by_actor,(risk,costs[c],matrices)))


def optimize(train,cap,level,base,n):
    risk,cost,h = [x.mean(0) for x in train]
    risk,cost,h = risk[:n],cost[:n],h[:n,:n]
    assert np.linalg.eigvalsh(h).min()>=-1.e-9
    # A tiny inward margin allows for floating point reconstruction.
    fit = minimize(lambda v:risk@v,np.eye(n)[base],jac=lambda v:risk,
                 method="SLSQP",bounds=[(0.,1.)]*n,
                 constraints=[dict(type="eq",fun=lambda v:v.sum()-1.,jac=lambda v:np.ones(n)),
                              dict(type="ineq",fun=lambda v:cap-1e-9-cost@v,jac=lambda v:-cost),
                              dict(type="ineq",fun=lambda v:level-1e-9-v@h@v,jac=lambda v:-2*h@v)],
                 options=dict(maxiter=1000,ftol=1.e-13))
    v = np.maximum(0,fit.x)
    v /= v.sum()
    assert cost@v <= cap and v@h@v <= level
    # Optimize nonnegative tangent prices. Any prices produce a valid lower bound.
    rows = np.column_stack([level+v@h@v-2*h@v,cap-cost,np.ones(n)])
    lp = linprog([0.,0.,-1.],A_ub=rows,b_ub=risk,bounds=[(0,None)]*2+[(None,None)])
    assert lp.success
    price = np.maximum(0,lp.x[:2])
    lb = np.min(risk-rows[:,:2]@price)
    gap = float(v@risk-lb)
    assert -1.e-10 <= gap < 2.e-6, (fit.message,gap)
    return np.pad(v,(0,29-n)),dict(moment_gap=gap,prices=price.tolist(),
                                    success=bool(fit.success),iterations=fit.nit)


def score(c,w):
    risk,cost,h = c
    return np.column_stack([risk@w,cost@w,w@h@w])


def stats(values):
    r,c,h=values.mean(0)
    return dict(ce=float(np.log(r)/m.ETA),incremental=float(c),kernel_score=float(h))


def compute(base,extra,event):
    data,_ = m.load_cache(base,extra)
    a,x,p,y,w = m.banks(data,event)
    moments,age,_ = m.costs(p,y,w)
    cols,names = columns(a,x,p,moments)
    dev,test = [coefficients(a,p,y,w,moments,age,cols,s) for s in
                [np.flatnonzero((a>=48)&(a<64)),np.flatnonzero(a>=64)]]
    risk,cost,h = [arr.mean(0) for arr in dev]
    result = {}
    for budget in (.35,.60):
        candidates = np.flatnonzero(cost[:21]<=budget)
        base_index = min(candidates,key=lambda j:risk[j])
        # Relative calibration criterion, 0.1% allowance over the reference.
        level = h[base_index,base_index]*1.001
        entries, losses = {}, {}
        for key,n in [("one",1),("precommit",21),("feedback",29)]:
            v,proof = ((np.eye(29)[base_index],{}) if n==1 else
                       optimize(dev,budget,level,base_index,n))
            losses[key] = score(test,v)
            entries[key] = dict(train=stats(score(dev,v)),test=stats(losses[key]),
                                mixture={k:float(z) for k,z in zip(names,v,strict=True) if z>1.e-12},
                                proof=proof)
        rng=np.random.default_rng(91934)
        ix=rng.integers(len(losses["feedback"]),size=(9999,len(losses["feedback"])))
        paired = {}
        for key in ("one","precommit"):
            diffs = np.log(losses["feedback"][ix,0].mean(1)/losses[key][ix,0].mean(1))/m.ETA
            paired[key]=np.quantile(diffs,[.025,.975]).tolist()
        result[str(budget)] = dict(level=level,policies=entries,feedback_minus=paired)
    return result


if __name__=="__main__":
    extra = Path(sys.argv[2]) if len(sys.argv)>2 else None
    print(json.dumps({name:compute(Path(sys.argv[1]),extra,e) for name,e in
                      [("event",True),("plain",False)]},allow_nan=False))
