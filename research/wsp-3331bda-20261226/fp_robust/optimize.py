"""Static E6 terminal labels at fixed action times. Shared normalized min-margin problem."""
from core import np,F,LAWS,CAP,WIDTH,MIN_GAP,targets
from scipy.optimize import linprog,minimize,OptimizeWarning
import warnings
BUDGET=4096
TEMPERATURES=(16,128,1024,8192,65536,524288,4194304,33554432)


def constraints(rows,selected):
    active=set(selected)
    A=[]
    b=[]
    for j,r in enumerate(rows):
        if not np.isfinite(r.bound):
            assert r.original<4
            continue
        if r.original<4:
            A.extend([r.h,-r.h])
            b.extend([-r.bound-r.z,-r.bound+r.z])
        else:
            sign=-r.sign if j in active else r.sign
            A.append(sign*r.h)
            b.append(r.bound-sign*r.z)
    H=np.array(A)
    lengths=np.linalg.norm(H,axis=1)
    assert (lengths>=1).all() and (lengths<=7+1e-12).all()
    return np.ascontiguousarray(H/lengths[:,None]),np.array(b)/lengths


def margin(x,A,b):
    return float(np.min(A@x-b))


def exact_bracket(A,b,x,dual):
    # Bounds the LP with binary64 A,b treated as exact dyadics.
    # Floor each row after scaling by 2^40, then account for each row's lost ulp.
    S=1<<40
    a=np.floor(A*S).astype('i8')
    d=np.ceil(b*S).astype('i8')
    t=1<<16
    w=np.rint(x*t).astype('i8')
    assert np.max(abs(a))<=S and np.max(abs(w))<=t//10 and np.max(abs(d))<40*S
    # Distinguish a conservative integer-screen bound from the exact active-row bound.
    low=(a@w-d*t)
    assert len(low)==len(A)
    gap=A@x-b
    j=int(np.argmin(gap))
    xx=[F(v) for v in x]
    best=sum((u*F(v) for u,v in zip(xx,A[j],strict=True)),F(0))-F(b[j])
    # Screening by a second, exact outward-rounded vector product in Python integers.
    # Coordinatewise x may have different denominators, use their common dyadic multiple.
    de=max(v.denominator for v in xx)
    ix=[int(v*de) for v in xx]
    assert all(F(n,de)==v for n,v in zip(ix,xx,strict=True))
    # |<A_i,d>-<floor(S A_i)/S,d>| <= |d|_1/S.
    lo=np.array(a,dtype=object)@np.array(ix,dtype=object)-d.astype(object)*de-sum(map(abs,ix))
    pending=np.flatnonzero(lo*best.denominator<best.numerator*de*S)
    for k in pending:
        exact=sum((u*F(v) for u,v in zip(xx,A[k],strict=True)),F(0))-F(b[k])
        best=min(best,exact)
    assert best>=F(int(np.min(low))-int(abs(w).sum()),S*t)-sum(
        abs(v-F(int(n),t)) for v,n in zip(xx,w,strict=True))
    assert all(abs(v)<=F(CAP) for v in xx)
    # Any nonnegative row combination gives an upper bound by box support.
    ids=np.flatnonzero(dual>0)
    y=[F(dual[k]) for k in ids]
    total=sum(y)
    assert total>0
    y=[w/total for w in y]
    v=[sum(q*F(A[k,j]) for q,k in zip(y,ids,strict=True)) for j in range(49)]
    sup=F(CAP)*sum(map(abs,v))-sum(q*F(b[k]) for q,k in zip(y,ids,strict=True))
    assert best<=sup
    p=10**13
    return dict(lower=int(best*p//1),upper=int(-((-sup*p)//1)),scale=p,dual_support=len(ids))


def simplex(A,b,certificate=False):
    c=np.r_[np.zeros(49),-1.]
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',OptimizeWarning)
        result=linprog(c,np.column_stack([-A,np.ones(len(A))]),-b,
                       bounds=[(-CAP,CAP)]*49+[(None,None)],method='highs-ds',
                       options={'maxiter':BUDGET,'threads':1,'primal_feasibility_tolerance':1e-9,
                                'dual_feasibility_tolerance':1e-9})
    if not result.success:
        raise RuntimeError(result.message)
    x=np.clip(result.x[:-1],-CAP,CAP)
    m=margin(x,A,b)
    info=dict(pivots=int(result.nit),margin=m)
    if certificate:
        info['exact_lp']=exact_bracket(A,b,x,-result.ineqlin.marginals)
    return x,info


def smooth(x,A,b,beta):
    r=b-A@x
    peak=r.max()
    weights=np.exp(beta*(r-peak))
    total=weights.sum()
    return peak+np.log(total)/beta,-A.T@(weights/total)


def gradient(A,b):
    x=np.zeros(49)
    best=x.copy()
    best_val=margin(x,A,b)
    n=0
    stages=[]
    for beta in TEMPERATURES:
        limit=(BUDGET//len(TEMPERATURES))*(len(stages)+1)
        count=0
        class End(Exception):
            pass
        def cost(z):
            nonlocal n,best,best_val,count
            if n>=limit:
                raise End
            n+=1
            count+=1
            m=margin(z,A,b)
            if m>best_val:
                best=z.copy()
                best_val=m
            return smooth(z,A,b,beta)
        try:
            result=minimize(cost,x,method='L-BFGS-B',jac=True,bounds=[(-CAP,CAP)]*49,
                            options={'maxiter':BUDGET,'maxfun':BUDGET,'ftol':1e-15,
                                     'gtol':1e-12,'maxls':40,'maxcor':32})
            x=result.x
        except End:
            x=best.copy()
        stages.append(dict(beta=beta,queries=count,margin=best_val))
    assert n<=BUDGET and np.max(abs(best))<=CAP+1e-15
    return best,dict(queries=n,stages=stages,margin=best_val)


def select(rows,bits=WIDTH):
    target=targets(rows,bits)
    costs=[]
    def enough(group):
        _,info=simplex(*constraints(rows,group))
        costs.append(info['pivots'])
        return info['margin']>=MIN_GAP
    if enough(target):
        return target,dict(full=True,trials=len(costs),pivots=sum(costs))
    keep=[]
    for i in sorted(target,key=lambda j:-rows[j].lower(bits)):
        if enough(keep+[i]):
            keep.append(i)
    return sorted(keep),dict(full=False,trials=len(costs),pivots=sum(costs))


def compare(rows):
    selected,search=select(rows)
    A,b=constraints(rows,selected)
    x,lp=simplex(A,b,True)
    y,grad=gradient(A,b)
    return selected,dict(selection=search,rows=len(A),target=len(targets(rows)),
                         chosen=len(selected),objective=lp['exact_lp'],
                         direct=dict(delta=x.tolist(),**lp),
                         gradient=dict(delta=y.tolist(),**grad))
