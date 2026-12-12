"""Run as python -B -m temporal_flow.qualify from the math root."""
import json,hashlib,sys,time
from pathlib import Path
import numpy as np
import scipy
from . import flow as F
from . import oracle as O
here=Path(__file__).resolve().parent

def norm(x):return float(np.max(np.abs(x)))
def error(a,b):
    return norm((a-b)/(1+np.maximum(np.abs(a),np.abs(b))))
def hashfile(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def time_test():
    p=F.DEFAULT.copy()
    g=F.Mesh()
    i=np.arange(64)
    x=.52*np.sin(.27*i)+.28*np.cos(.185*i)+.16*np.sin(.81*i)
    a=np.exp(-((g.centers-.56)/.31)**2)
    a=.82*a/a.sum()
    z=np.arange(1,g.m+1,dtype=float)[::-1]
    s=np.r_[a,.18*z/z.sum(),-.18,.55]
    baseline=F.rollout(g,p,s,x)
    S,H=O.reference(g,p,s,x)
    dense=max(error(S,baseline.states),error(H,baseline.values))
    rng=np.random.default_rng(20261210)
    state_seed=rng.normal(size=S.shape)*.01
    val_seed=rng.normal(size=H.shape)*.03
    theta=np.r_[s,p,x]
    n=g.size
    k=n+len(p)
    grad=np.concatenate(baseline.vjp(state_seed,val_seed))
    yj=[]
    diffs=[]
    tcon=[]
    drop=[]
    for j,v in enumerate(np.eye(len(theta))):
        ds=v[:n]
        dp=v[n:k]
        dx=v[k:]
        J,B=baseline.jvp(ds,dp,dx)
        tcon.append(norm(J[:,:-2].sum(1)-ds[:-2].sum()))
        yj.append(float((J*state_seed).sum()+(B*val_seed).sum()))
        eps=1.e-6
        def perturbed(t):
            return O.reference(g,t[n:k],t[:n],t[k:])
        up,upv=perturbed(theta+eps*v)
        dn,dnv=perturbed(theta-eps*v)
        Js=(up-dn)/(2*eps)
        Jv=(upv-dnv)/(2*eps)
        scalar=((up-dn)*state_seed).sum()+((upv-dnv)*val_seed).sum()
        diffs.append([error(J,Js),error(B,Jv),error(grad[j],scalar/(2*eps))])
        if j==n+5:
            noR,noB=baseline.jvp(ds,dp,dx,drop_delay=True)
            drop=[norm(noR-J),norm(noB-B)]
    adjoint=error(np.array(yj),grad)
    err=np.array(diffs)
    ans=dict(states=baseline.states.tolist(),outputs=baseline.values.tolist(),initial=s.tolist(),steps=len(x),
             inputs=x.tolist(),parameters=p.tolist(),initial_state_gradient=grad[:n].tolist(),
             parameter_gradient=dict(zip(F.PARAMS,grad[n:k].tolist())),input_gradient=grad[k:].tolist(),
             density_min=float(baseline.states[:,:-2].min()),
             mass_error=norm(baseline.states[:,:-2].sum(1)-1),directional_mass_error=max(tcon),
             emitted_total=float(g.dt*baseline.states[1:,-1].sum()),released_total=float(baseline.states[:-1,g.n].sum()),
             q_range=[float(S[:,-2].min()),float(S[:,-2].max())],cost_min=float(H[:,-1].min()),
             fd_max=err.max(0).tolist(),worst_coordinates=err.argmax(0).tolist(),
             columns=len(theta),jvp_vjp=adjoint,
             dense_error=dense,missing_waiting_delay_derivative=drop,
             per_parameter_fd=dict(zip(F.PARAMS,err[n:k].tolist())))
    ans['passed']=bool(max(ans['fd_max'])<2e-6 and adjoint<5e-10 and dense<1e-9 and
                       ans['density_min']>=-1e-13 and ans['mass_error']<2e-11 and max(tcon)<5e-10 and min(drop)>1e-6)
    return ans


def spline_test():
    # Cell centers at integer knots, cover both half-knot joins and neighborhoods.
    offs=np.r_[np.linspace(1.6,8.4,401),np.arange(2,8)+.5,np.arange(2,8)+.5+1e-10,np.arange(2,8)+.5-1e-10]
    a=np.arange(0,11)[None,:]-offs[:,None]
    w,dw=F.spline(a)
    d=-dw
    residuals=[norm(w.sum(1)-1),norm((w*a).sum(1)),norm((w*a*a).sum(1)-.25),
               norm(d.sum(1)),norm((a*d).sum(1)-1),norm((a*a*d).sum(1))]
    return dict(errors=residuals,count=len(offs),passed=max(residuals)<2e-12)


def stationary(n):
    p=F.DEFAULT.copy()
    q=-.18
    dt=.4/n
    g=F.Mesh(n,int(np.ceil(p[5]/dt))+3,dt)
    s=F.equilibrium(g,p,q)
    b,db=g.wall(q)
    D,r,c,L,a,d=p[:6]
    Z=L-b
    mean=(Z*Z-(L-a)**2)/(2*D)
    rate=1/(d+mean)
    t=F.rollout(g,p,s,[q],prescribed=True)
    # Differentiate the normalized fixed-point equations. Omit one redundant
    # mass equation and impose unit mass. This is an independent solve using
    # analytic one-step derivatives, not differentiation of equilibrium().
    op=t.maps[0]
    W=np.eye(g.size)-np.stack([op.jvp(ds,p*0,0.) for ds in np.eye(g.size)],axis=1)
    param=np.eye(len(p)+1)[[0,3,4,5,len(p)]]
    drives=np.stack([op.jvp(s*0,dp[:-1],dp[-1]) for dp in param],axis=1)
    W[0]=0.
    W[0,:-2]=1.
    drives[0]=0.
    grads=np.linalg.solve(W,drives)
    exact=-rate**2*np.array([-mean/D,(a-b)/D,(L-a)/D,1.,-Z*db/D])
    wait=error(grads[n:-2].sum(0),d*exact+rate*np.array([0.,0.,0.,1.,0.]))
    vals=F.fields(g,p,b)
    ref=O.legacy_tables(g,p,b)
    legacy=[error(u,v) for u,v in zip(vals,ref)]
    err_rate=abs(rate-s[-1])
    err_s=norm(t.states[-1]-s)
    derivative=error(grads[-1],exact)
    return dict(n=n,dt=dt,rate=rate,computed=float(s[-1]),rate_err=err_rate,state_err=err_s,
        implicit=grads[-1].tolist(),analytic=exact.tolist(),relative_rate_deriv=derivative,
        refractory_deriv=wait,table_errors=legacy,passed=bool(err_rate<1e-9 and err_s<1e-9 and
        max(derivative,wait)<1e-6 and max(legacy)<2e-9))


def history(n):
    p=F.DEFAULT.copy()
    dt=.4/n
    g=F.Mesh(n,int(np.ceil(p[5]/dt))+3,dt)
    q=-.18
    s=F.equilibrium(g,p,q)
    bump=.93*np.sin(np.pi*np.arange(1,n+1)/n)**2
    bump[-1]=0.
    left=q+np.r_[bump,-bump]
    right=q+np.r_[-bump,bump]
    lhs=F.rollout(g,p,s,left,prescribed=True)
    rhs=F.rollout(g,p,s,right,prescribed=True)
    assert np.array_equal(np.sort(left),np.sort(right))
    assert lhs.values[-1,0]==rhs.values[-1,0]
    def end(t):
        return np.r_[t.values[-1],dt*t.values[1:,1].sum(),t.states[-1,n:-2].sum()]
    diff=end(lhs)-end(rhs)
    return dict(n=n,dt=dt,end_lhs=end(lhs).tolist(),end_rhs=end(rhs).tolist(),end_difference=diff.tolist(),
        same_histogram=True,same_endpoint=True,passed=bool(norm(diff[2:6])>1e-4))


def run():
    pin=here/'SOURCE_MANIFEST.json'
    files=json.loads(pin.read_text())['sources']
    for f,h in files.items():
        if hashfile(here.parent/f)!=h:raise ValueError(f)
    a=time_test()
    b=spline_test()
    c=[stationary(n) for n in (12,24,48,96)]
    d=[history(n) for n in (12,24,48,96)]
    return dict(schema='reflected-flow.v1',manifest=hashfile(pin),python=sys.version.split()[0],
                numpy=np.__version__,scipy=scipy.__version__,controller_names=F.PARAMS,observed_names=F.OUTPUT,
                time_test=a,spline=b,stationary=c,history=d,passed=all(v['passed'] for v in [a,b,*c,*d]))

if __name__=='__main__':
    import traceback
    start=time.perf_counter()
    path=here/(sys.argv[1] if len(sys.argv)>1 else 'RESULT.json')
    if path.parent!=here:raise ValueError('local output only')
    with path.open('x') as fp:
        try:
            r=run()
        except Exception:
            r=dict(passed=False,error=traceback.format_exc())
        r['wall']=time.perf_counter()-start
        json.dump(r,fp,indent=2,allow_nan=False)
    for k in ('passed','wall','error'):
        if k in r:print(k,r[k])
    if not r['passed']:raise SystemExit(1)
