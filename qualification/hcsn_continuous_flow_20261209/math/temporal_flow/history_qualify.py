"""Check analytic history coefficients against end-to-end perturbations."""
import json,sys,time,traceback
from pathlib import Path
import numpy as np
from . import flow as F,history as H,continuum as Q
from .qualify import hashfile,error,norm
here=Path(__file__).resolve().parent


def drive(n):
    u=np.arange(n)/n
    return .55*np.sin(2*np.pi*u)+.22*np.cos(4*np.pi*u)


def launch(z,prescribed,derivative):
    return H.simulate(z[:12],z[12:15],z[15],z[16:],prescribed=prescribed,derivative=derivative)


def check(prescribed):
    n=40
    z=np.r_[F.DEFAULT,H.DEFAULT_MASS,-.18,drive(n)]
    a=launch(z,prescribed,True)
    random=np.random.default_rng(20261210)
    by=random.normal(size=a.y.shape)/np.sqrt(n)
    bq=random.normal(size=a.q.shape)/np.sqrt(n)
    grad=np.concatenate([np.atleast_1d(t) for t in a.vjp(by,bq)])
    broken=np.concatenate([np.atleast_1d(t) for t in a.vjp(by,bq,drop_events=True)])
    def f(y,q):return (by*y).sum()+bq@q
    rows=[]
    h=1e-6
    for k,v in enumerate(np.eye(len(z))):
        dy,dq=a.jvp(v[:12],v[12:15],v[15],v[16:])
        c=launch(z+h*v,prescribed,False)
        d=launch(z-h*v,prescribed,False)
        fd=(f(c.y,c.q)-f(d.y,d.q))/(2*h)
        sy=error((c.y-d.y)/(2*h),dy)
        sq=error((c.q-d.q)/(2*h),dq)
        rows.append([sy,sq,error(fd,grad[k]),error(f(dy,dq),grad[k])])
    trial=z.copy()
    trial[16+23]+=.3
    changed=launch(trial,prescribed,False)
    prefix=max(norm(changed.y[:24]-a.y[:24]),norm(changed.q[:24]-a.q[:24]))
    response=norm(changed.y[24]-a.y[24])
    skip=norm(grad-broken)
    peak=np.max(rows,axis=0)
    positive=float(a.y[:,:2].min())
    return dict(prescribed=prescribed,terminal=a.y[-1].tolist(),minimum=positive,
             prefix=prefix,response=response,missing_event_history=skip,
             gradient=grad.tolist(),missing_gradient=broken.tolist(),errors=rows,maxima=peak.tolist(),
             passed=bool(peak[:3].max()<5e-6 and peak[3]<2e-9 and prefix==0.
                         and response>0. and skip>1.e-7 and positive>=-1e-8))


def compare(n):
    p=Q.DEFAULT.copy()
    u=np.arange(n+1)/n
    shape=np.sin(2*np.pi*u)+.45*np.cos(4*np.pi*u)
    q=p[6]+p[7]*shape
    a=H.simulate(F.DEFAULT,np.zeros(3),q[0],q[1:],prescribed=True,derivative=(n==384))
    x,m,minimum=Q.terminal(p,n)
    sel=[0,1,4,5]
    v=error(a.y[-1],x[sel])
    result=dict(steps=n,terminal=a.y[-1].tolist(),ref=x[sel].tolist(),scaled_error=v,
             minimum=float(a.y[:,:2].min()),passed=bool(a.y[:,:2].min()>=-1e-8))
    if n==384:
        jac=[]
        for d in np.eye(len(p)):
            dq=d[6]+shape*d[7]
            dy,_=a.jvp(np.r_[d[:6],np.zeros(6)],np.zeros(3),dq[0],dq[1:])
            jac.append(dy[-1])
        y=Q.derivative(p,n)[sel]
        delta=error(np.array(jac).T,y)
        result.update(jacobian=np.array(jac).T.tolist(),reference=y.tolist(),
                      scaled_gradient_error=delta,passed=bool(result['passed'] and v<3e-4 and delta<4e-3))
    return result


def run():
    pin=here/'HISTORY_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if hashfile(here.parent/f)!=h:raise ValueError(f)
    tests=[check(False),check(True)]
    levels=[]
    for n in (20,40,80,160):
        a=H.simulate(F.DEFAULT,H.DEFAULT_MASS,-.18,drive(n),derivative=False)
        levels.append(dict(steps=n,terminal=a.y[-1].tolist(),q=float(a.q[-1]),
                      minimum=float(a.y[:,:2].min()),passed=bool(a.y[:,:2].min()>=-1e-8)))
    cross=[compare(n) for n in (96,192,384)]
    return dict(manifest=hashfile(pin),outputs=H.OBS_NAMES,tests=tests,levels=levels,cross=cross,
                passed=all(r['passed'] for r in [*tests,*levels,*cross]))


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'HISTORY_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

