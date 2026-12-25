"""Two exact block minimizers with safeguarded affine extrapolation."""
from .route import (Reduced,fit_dictionary,transform,predict,CLOCK,HERE,load,np,
                    risk,cho_factor,cho_solve,minimize,csv)
from .study import save
from .cost import SETTINGS
from flow.paired import SEEDS
import argparse
from pathlib import Path


TOL=1.e-5
METHODS=('slsqp','plain','extrapolate')


def write(u,d,lam):
    """A ridge write in unweighted blocks. No differentiation."""
    assert min(d)>0 and abs(sum(d)-1)<1.e-10
    q=np.sqrt(np.repeat(d,u.rank))
    mat=(u.g*q)*q[:,None]
    mat.flat[::len(mat)+1]+=lam
    b=cho_solve(cho_factor(mat,overwrite_a=True,check_finite=False),u.b*q[:,None],check_finite=False)
    w=b*q[:,None]
    h=np.linalg.norm((b/q[:,None]).reshape(u.m,-1),axis=1)
    obj=(u.yy-np.sum(w*u.b))/u.n
    # The normal equations turn this certificate into the duality gap.
    gap=(lam/u.n)*(h.max()**2-d@(h*h))
    return w,h,obj,gap


def alternate(u,pen,iters=48,tol=TOL,accel=False):
    """Yield accepted writes. Count all solves including rejected proposals."""
    assert u.yy/u.n<=1 and 0<tol<1
    mu=pen/u.n
    eps=tol/(64*u.m*np.sqrt(mu))
    floor=eps*np.sqrt(mu/(1+(tol/64)**2))/4
    d=np.ones(u.m)/u.m
    w,h,f,gap=write(u,d,pen)
    calls=1
    hist=[]
    yield calls,d,w,f,gap
    for _ in range(iters):
        if gap<=tol:
            return
        smooth=np.hypot(d*h,eps)
        raw=smooth/smooth.sum()
        drop=mu*np.sum((smooth-d*smooth.sum())**2/d)
        current=f+mu*eps**2*np.sum(1/d)
        trial=raw
        if accel:
            hist.append((raw,raw-d))
            hist=hist[-(u.m+1):]
            if len(hist)>1:
                # Anderson mixing of fixed-point images, with a feasibility floor.
                e=np.stack([r for _,r in hist])
                k=e@e.T
                k.flat[::len(k)+1]+=1.e-12*max(np.trace(k),1.e-20)
                alpha=np.linalg.solve(k,np.ones(len(k)))
                mixed=(alpha/alpha.sum())@np.stack([p for p,_ in hist])
                clipped=np.maximum(mixed,0.)
                trial=(1-u.m*floor)*clipped/clipped.sum()+floor
        w,h,next_f,next_gap=write(u,trial,pen)
        calls+=1
        # Like the SLSQP comparator, stop at the first feasible candidate
        # with a valid gap bound. Only nonterminal proposals need the safeguard.
        if next_gap<=tol:
            yield calls,trial,w,next_f,next_gap
            return
        next_smooth=next_f+mu*eps**2*np.sum(1/trial)
        if trial is not raw and next_smooth>current-.5*drop:
            trial=raw
            hist.clear()
            w,h,next_f,next_gap=write(u,trial,pen)
            calls+=1
            next_smooth=next_f+mu*eps**2*np.sum(1/trial)
        assert next_smooth<=current-.5*drop+1.e-10
        d,f,gap=trial,next_f,next_gap
        yield calls,d,w,f,gap


def comparator(u,pen,tol=TOL):
    """SLSQP with explicit gradient, same early stopping certificate as the two writes."""
    class Done(Exception):
        pass
    d0=np.full(u.m,1/u.m)
    u.calls=0
    best=None
    def fun(d):
        nonlocal best
        # Validate feasible points only. Normalize tiny roundoff before certification.
        a=np.maximum(d,0.)
        a/=a.sum()
        obj,g,w=u.solution(a,pen)
        gap=a@g-min(g)
        if best is None or gap<best[-1]:
            best=(u.calls,a,w,obj,gap)
        if gap<=tol:
            raise Done()
        # The feasible SLSQP iterates live on the simplex. Correct the gradient
        # for the normalization off the simplex as well.
        return obj,(g-a@g)/d.sum()
    try:
        minimize(fun,d0,jac=True,method='SLSQP',bounds=[(0.,1.)]*u.m,
                 constraints=[dict(type='eq',fun=lambda a:a.sum()-1,jac=lambda a:np.ones_like(a))],
                 options=dict(ftol=1.e-12,maxiter=110))
    except Done:
        pass
    return (u.calls,*best[1:])


def bench(root,task,seed):
    x,y,who,n,t=load(root,task,seed)
    pen=SETTINGS[task][0]
    start=CLOCK()
    state,f=fit_dictionary(x[:n],task,'hx',seed)
    v=transform(x[n:t],task,'hx',state)
    u=Reduced(f,y[:n])
    prep=CLOCK()-start
    rows=[]
    for m in np.random.default_rng(seed+251).permutation(METHODS):
        tick=CLOCK()
        if m=='slsqp':
            calls,d,w,obj,gap=comparator(u,pen)
        else:
            for calls,d,w,obj,gap in alternate(u,pen,accel=(m=='extrapolate')):
                pass
        opt=CLOCK()-tick
        loss=risk(predict(v,w,u.mean),y[n:t])
        wall=CLOCK()-tick
        rows.append(dict(task=task,seed=seed,pen=pen,method=m,calls=calls,startup=prep,opt_s=opt,
                         total_s=prep+wall,objective=obj,gap=gap,val_mse=loss,
                         **{f'd{i}':p for i,p in enumerate(d)}))
        print(task,seed,m,calls,round(wall,4),round(obj,8),round(gap,8),round(loss,6),flush=True)
    return rows


def summary(rows):
    def med(group,key):
        return np.median([float(r[key]) for r in group])
    ans=[]
    for task in sorted(set(r['task'] for r in rows)):
        for m in METHODS:
            v=[r for r in rows if r['task']==task and r['method']==m]
            ans.append(dict(task=task,method=m,success=sum(float(r['gap'])<=TOL for r in v),
                            count=len(v),calls=med(v,'calls'),opt_s=med(v,'opt_s'),
                            total_s=med(v,'total_s'),loss=med(v,'val_mse'),
                            max_gap=max(float(r['gap']) for r in v)))
    return ans


def test():
    rng=np.random.default_rng(713)
    for m in (3,8):
        f=rng.normal(size=(55,m,7))
        f[:,2]=f[:,1]
        f[:,0]=0.
        y=np.eye(3)[rng.integers(3,size=55)]
        u=Reduced(f,y)
        for mix in (False,True):
            for _,d,w,obj,gap in alternate(u,.25,iters=15,accel=mix):
                val,g,z=u.solution(d,.25)
                np.testing.assert_allclose(val,obj,atol=1.e-9)
                np.testing.assert_allclose(gap,d@g-min(g),atol=1.e-9)
                np.testing.assert_allclose(z,w,atol=1.e-9)
    print('Alternating write checks passed')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root')
    p.add_argument('tasks',nargs='+',choices=tuple(SETTINGS))
    p.add_argument('--out',type=Path,default=HERE)
    args=p.parse_args()
    test()
    rows=[]
    for task in args.tasks:
        for seed in SEEDS:
            rows.extend(bench(args.root,task,seed))
    save(args.out/'alternate.csv',rows)
    save(args.out/'alternate_summary.csv',summary(rows))
