"""One scalar actuator. Exponential moments, log-message curvature, failures."""
from .probe import (np,HERE,Path,save,Cell,DT,GAIN,CENTER,identify,Oracle,
                    chain)


def fan(a,b):
    w=np.zeros((len(a)+2,len(a)+2))
    w[0,1:-1]=b
    w[1:-1,-1]=a
    return w


def read_fast(cell,w,pulses,t=3,linear=False):
    u=np.zeros((len(pulses),t,len(w)))
    u[:,0,-1]=pulses
    raw=cell.terminal(w,u,linear)
    return np.log1p((raw-cell.base)/cell.slope)


def moments(y,r,h):
    # Known minimal rank, 2r nontrivial shots. First point is exactly zero.
    m=np.diff(np.r_[0.,y])
    idx=np.add.outer(np.arange(r),np.arange(r))
    a,b=m[idx],m[idx+1]
    z=np.linalg.eigvals(np.linalg.solve(a,b))
    if np.iscomplexobj(z) or min(z)<=0 or np.min(abs(z-1))<1.e-10:
        raise ValueError('nonreal, nonpositive or unobservable pole')
    z=np.sort(z)
    c=np.linalg.solve(np.vander(z,r,increasing=True).T,m[:r])
    return np.log(z)/h,c/(z-1),np.linalg.cond(a)


def probe_moments(cell):
    rows=[]
    h=.20
    for key,a,b in [('single',[-.68],[.42]),
                    ('opposite',[-.72,.61],[.50,-.35]),
                    ('three',[-.80,.24,.76],[.52,-.33,.41]),
                    ('near',[.55,.56],[.52,-.33])]:
        a,b=np.array(a),np.array(b)
        r=len(a)
        w=fan(a,b)
        x=np.arange(1,2*r+1)*h
        y=read_fast(cell,w,np.log1p(x))
        np.testing.assert_allclose(y,np.expm1(x[:,None]*a)@b,atol=5.e-14,rtol=0)
        aa,bb,cond=moments(y,r,h)
        for eps in (0.,1.e-10,1.e-8,1.e-6,1.e-4):
            errs=[]
            count=1 if eps==0 else 100
            for seed in range(260,260+count):
                rng=np.random.default_rng(seed)
                obs=y+rng.uniform(-eps,eps,len(y))
                try:
                    fit_a,fit_b,_=moments(obs,r,h)
                except (ValueError,np.linalg.LinAlgError):
                    continue
                errs.append(float(np.max(abs(np.r_[fit_a-a,fit_b-b]))))
            if eps==0:
                assert len(errs)==1 and errs[0]<(1.e-4 if key=='near' else 1.e-6)
            rows.append(dict(case=key,rank=r,step=h,noise=eps,condition=cond,count=count,
                             real_solutions=len(errs),within_0p01=sum(e<=.01 for e in errs),
                             median_error=np.median(errs) if errs else '',
                             max_error=np.max(errs) if errs else ''))
    return rows


def intrinsic_curvature(cell):
    # Aggregate debt ODE reconstructs R'' at the equilibrium. I=M_infinity.
    model=cell.model
    t=model.t
    v=model.b*np.exp(CENTER)
    z,d=model.values(v,1.,gradients=True)
    _,bond,m,i,_=z
    mx,ix=d[0,2]*v,d[0,3]*v
    mxx=2*(t.q*m-(1+model.kappa*v)*(t.C+t.p)+bond)/t.sigma**2-2*t.a*mx
    rxx=-mxx/i+2*mx*ix/i**2+m*ix/i**2-2*m*ix**2/i**3
    a,_,ax,_=model.channels(CENTER)
    kx=.25*ax/(1+a)**2
    return -DT*(2*kx+GAIN*rxx)


def log_path(cell):
    # No exponential in any synapse. Only the terminal quote is decoded.
    h=.01
    xs=np.array([-2*h,-h,h,2*h])
    F=lambda z:cell.local(np.asarray(z))[0]
    curvature=intrinsic_curvature(cell)
    v=F(xs)
    def richardson(y):
        return (4*(y[1]+y[2])-(y[0]+y[3])/4)/(3*h*h)
    # An independent central derivative of the derivative checks F''.
    def derivative(x):
        a,r,ax,rx=cell.model.channels(CENTER+x)
        return 1-DT*(1+.25*a/(1+a)+x*.25*ax/(1+a)**2+GAIN*rx)
    numerical=(derivative(1.e-5)-derivative(-1.e-5))/2.e-5
    assert abs(numerical-curvature)<1.e-6 and abs(curvature)>1.
    rows=[]
    # Both examples have the same first-arrival product. The fourth tick separates them.
    for a,b in ((.70,-.40),(-.35,.80)):
        w=fan([a],[b])
        p=read_fast(cell,w,[.25],3,True)[0]/.25
        y=read_fast(cell,w,xs,4,True)
        assert abs(p-a*b)<1.e-12
        np.testing.assert_allclose(y,F(p*xs)+b*F(a*xs)+p*F(xs),atol=5.e-13,rtol=0)
        for eps in (0.,1.e-10,1.e-8,1.e-6):
            count=1 if eps==0 else 64
            errors=[]
            for seed in range(561,561+count):
                delta=np.random.default_rng(seed).uniform(-eps,eps,5)
                pp=p+delta[0]/.25
                residual=y+delta[1:]-F(pp*xs)-pp*v
                a_hat=richardson(residual)/(pp*curvature)
                b_hat=pp/a_hat
                errors.append(max(abs(a-a_hat),abs(b-b_hat)))
            if eps==0:
                assert max(errors)<1.e-3
            rows.append(dict(a=a,b=b,product=p,step=h,curvature=curvature,
                             numeric_curvature=numerical,noise=eps,count=count,
                             y4_at_h=y[2],median_error=np.median(errors),max_error=max(errors)))
    return rows


def impossibility(cell):
    rng=np.random.default_rng(403)
    u=np.zeros((96,18,4))
    u[:,:,-1]=rng.uniform(-.16,.16,(96,18))
    # Equal hidden inputs, different indexed gains whose sums agree.
    a=fan([.42,.42],[.17,-.30])
    b=fan([.42,.42],[-.06,-.07])
    x=cell.terminal(a,u)
    y=cell.terminal(b,u)
    assert np.max(abs(x-y))<1.e-11
    # A distinct hidden input resolves this collision.
    # Use only two ticks so there is a unique short path to the terminal.
    u3=np.zeros((1,2,4))
    u3[:,0,1]=.2
    split=abs(cell.terminal(a,u3)[0]-cell.terminal(b,u3)[0])
    assert split>.01
    # Even full actuation cannot recover an incoming row outside the reverse reachable set.
    c=chain(4)
    c[2,3]=0.
    d=c.copy()
    d[3]=[.08,-.24,.31,.11]
    v=rng.uniform(-.05,.05,(64,8,4))
    invisible=float(np.max(abs(cell.terminal(c,v)-cell.terminal(d,v))))
    assert invisible==0.
    result=identify(4,Oracle(d,cell).noisy(0.,1),cell,reference=True)
    assert result['solved']==[0,1,2]
    # A static b, or any dead sensor, is unchanged across the same interventions.
    return [dict(coincident_quote_delta=np.max(abs(x-y)),direct_pulse_quote_delta=split,
                 unreachable_quote_delta=invisible,known_rows=len(result['solved']),n=4)]


def run(out):
    cell=Cell()
    save(out/'moments.csv',probe_moments(cell))
    save(out/'log_path.csv',log_path(cell))
    save(out/'failure.csv',impossibility(cell))


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=HERE)
    out=p.parse_args().out
    out.mkdir(parents=True,exist_ok=True)
    run(out)
