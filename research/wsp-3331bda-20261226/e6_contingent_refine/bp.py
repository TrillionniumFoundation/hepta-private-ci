"""Unchanged four-stage loss with cumulative budgets or feasible-iterate stopping."""
from prior import (np,BASE,BASE_WORDS,CTX,check,inputs,MAX,MARGIN,RADIUS,RIDGE,
                   solve,matrices,certify)
from scipy.optimize import minimize


def projected(x):
    norm=float(np.linalg.norm(x))
    if not np.isfinite(norm):
        raise ValueError('nonfinite')
    bound=float(RADIUS)*(1-2**-33)
    return (x*(bound/norm) if norm>bound else x.copy()).reshape(4,49)


def edited(d):
    new=BASE_WORDS.copy()
    nz=d!=0
    new[nz]+=d[nz]
    return new


def screen(p,tree):
    states,actions,labels=check(p,tree)
    actions.update({h:4+int(y) for h,y in labels.items()})
    hidden=[]
    compare=[]
    target=[]
    for h,state in states.items():
        hidden.append(inputs(p,state,BASE.predict(p,state)))
        mask=list(CTX.legal(p,state))
        y=actions[h]
        assert mask[y]
        mask[y]=False
        compare.append(mask)
        target.append(y)
    H=np.asarray(hidden)
    mask=np.asarray(compare,dtype=bool)
    idx=np.arange(len(H))
    def margin(x):
        y=H@edited(projected(x)).T
        a=2*BASE.sigmoid(y[:,3])-1
        q=np.column_stack((np.zeros(len(y)),y[:,:3],-a,a))
        best=np.max(np.where(mask,q,-np.inf),axis=1)
        return float(np.min(q[idx,target]-best))
    return margin


def train(A,b,method,probe=None):
    assert method in ('fixed','carry','first')
    if len(b)==0 or b.max()<=0:
        return np.zeros(A.shape[1]),dict(trivial=True,calls=0,stages=[])
    x=np.zeros(A.shape[1])
    stages=[]
    total=0
    first=None
    best=None
    it=0
    for k,rho in enumerate((2**-8,2**-16,2**-24,RIDGE)):
        calls=0
        budget=MAX//4 if method=='fixed' else MAX//4*(k+1)-total
        def loss(z):
            nonlocal calls,total
            if calls>=budget:
                raise RuntimeError('readout gradient budget')
            calls+=1
            total+=1
            v=np.minimum(A@z-b,0.)
            return float((v@v+rho*(z@z))*.5),A.T@v+rho*z
        def callback(z):
            nonlocal first,best,it
            it+=1
            if first is not None:
                return
            gap=probe(z)
            best=gap if best is None else max(gap,best)
            if gap>=MARGIN/8:
                first=dict(stage=k+1,step=it,calls=total,gap=gap,norm=float(np.linalg.norm(z)))
                if method=='first':
                    raise StopIteration
        try:
            sol=minimize(loss,x,jac=True,method='L-BFGS-B',
                         callback=callback if probe else None,
                         options=dict(maxiter=budget,maxfun=budget,maxls=48,maxcor=32,
                                      ftol=2**-52,gtol=1e-12))
        except RuntimeError as e:
            if str(e)!='readout gradient budget':
                raise
            stages.append(dict(budget=budget,calls=calls,denied=calls+1))
            return None,dict(reason=str(e),stage=k+1,first=first,best=best,calls=total,stages=stages)
        assert sol.nfev==calls and total<=MAX
        x=sol.x
        stages.append(dict(budget=budget,calls=calls,status=int(sol.status),nit=int(sol.nit),
                      norm=float(np.linalg.norm(x)),cost=float(sol.fun)))
        if first and method=='first':
            assert sol.status==99 and callback is not None
            break
    return x,dict(stages=stages,calls=total,first=first,best=best)


def propose(p,tree,method,trace=False):
    sig=matrices(p,tree,'all')
    if sig is None:
        return None,dict(reason='linear screen')
    ids,A,b=sig
    assert np.array_equal(ids,np.arange(196))
    if method=='direct':
        try:
            x,meta=solve(A,b,'direct')
        except (RuntimeError,np.linalg.LinAlgError):
            return None,dict(reason='direct failed')
    else:
        watcher=screen(p,tree) if trace or method=='first' else None
        x,meta=train(A,b,method,watcher)
        if x is None:
            return None,meta
    d=projected(x)
    residual=np.minimum(A@d.ravel()-b,0.)
    surrogate=float((residual@residual+RIDGE*(d.ravel()@d.ravel()))*.5)
    return d,dict(**meta,raw_norm=float(np.linalg.norm(x)),cost=surrogate)
