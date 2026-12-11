"""Exact-knot controller tests and adaptive integration control."""
from pathlib import Path
from unittest.mock import patch
import json,sys,time,traceback
import numpy as np
from scipy.integrate import quad
from . import flow as F,history as H,continuum as Q,knot as ORIG,knot_v2 as K,history_qualify as R
from .qualify import norm,error,hashfile
here=Path(__file__).resolve().parent


def integral(d):
    r=.4
    n=40
    dt=H.T/n
    u=np.arange(n+1)*dt
    J=(1.-np.exp(-6*u))*(1.+.4*np.sin(11*u))
    def f(s):return np.interp(s,u,J)*np.expm1(r*(H.T-d-s))/r
    def df(s):return -np.interp(s,u,J)*np.exp(r*(H.T-d-s))
    options=dict(points=u[(u>0.)&(u<H.T-d)],epsabs=1e-13,epsrel=1e-13,limit=200)
    target=quad(f,0.,H.T-d,**options)[0]
    slope=quad(df,0.,H.T-d,**options)[0]
    pred=K.integrate(n,dt,r,d)@J[1:-1]
    actual=K.integrate(n,dt,r,d+1j*1.e-27).imag@J[1:-1]/1.e-27
    e=max(abs(pred-target),abs(actual-slope))
    return dict(d=d,target=target,slope=slope,prediction=pred,derivative=actual,
                max_error=e,passed=bool(e<1.e-9))


def sides(p,method):
    def run(g):
        q=p.copy()
        q[5]+=g
        a=method.simulate(q,H.DEFAULT_MASS,-.18,R.drive(40),derivative=False)
        return np.c_[a.y,a.q]
    y=run(0.)
    gaps=[]
    term=[]
    for h in [1e-5,1e-6,1e-7]:
        left=(y-run(-h))/h
        right=(run(h)-y)/h
        gaps.append(norm(left-right))
        term.append([left[-1].tolist(),right[-1].tolist()])
    return dict(gaps=gaps,terminal=term,passed=bool(gaps[-1]<2e-5 if method is K else gaps[-1]>1e-5))


def compare(n,p):
    u=np.arange(n+1)/n
    shape=np.sin(2*np.pi*u)+.45*np.cos(4*np.pi*u)
    q=-.18+.65*shape
    a=K.simulate(p,np.zeros(3),q[0],q[1:],prescribed=True)
    g=Q.DEFAULT.copy()
    g[5]=p[5]
    ref=Q.terminal(g,n)[0][[0,1,4,5]]
    target=Q.derivative(g,n)[[0,1,4,5]]
    jac=[]
    for d in np.eye(len(g)):
        dq=d[6]+shape*d[7]
        dy,_=a.jvp(np.r_[d[:6],np.zeros(6)],np.zeros(3),dq[0],dq[1:])
        jac.append(dy[-1])
    v=error(a.y[-1],ref)
    j=error(np.array(jac).T,target)
    return dict(steps=n,values=a.y[-1].tolist(),reference=ref.tolist(),
                derivative=np.array(jac).T.tolist(),fd=target.tolist(),scaled_values=v,scaled_derivative=j,
                passed=bool(n<320 or (v<3e-4 and j<4e-3)))



def prefix(p,model,mode):
    x=R.drive(40)
    y=x.copy()
    y[23]+=.3
    def trials(u):
        return [model.simulate(p,H.DEFAULT_MASS,-.18,u,prescribed=mode,derivative=v)
                for v in [False,True]]
    A=trials(x)
    B=trials(y)
    gaps=np.array([[max(norm(a.y[:24]-b.y[:24]),norm(a.q[:24]-b.q[:24]))
                    for b in B] for a in A])
    response=min(norm(a.y[24]-b.y[24]) for a in A for b in B)
    return dict(original=model is ORIG,prescribed=mode,gaps=gaps.tolist(),response=response,
                passed=bool(response>0. and (model is ORIG or gaps.max()==0.)))

def run():
    pin=here/'KNOT_V2_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if hashfile(here.parent/f)!=h:raise ValueError(f)
    p=F.DEFAULT.copy()
    p[5]=.16
    with patch.object(H,'simulate',K.simulate),patch.object(F,'DEFAULT',p):
        tests=[R.check(False),R.check(True)]
    raw=sides(p,H)
    corrected=sides(p,K)
    integrals=[integral(d) for d in [.16,.166]]
    cross=[compare(n,p) for n in [40,80,160,320]]
    combos=[prefix(p,model,pre) for model in [ORIG,K] for pre in [False,True]]
    return dict(manifest=hashfile(pin),combinations=combos,d=p[5],tests=tests,original=raw,corrected=corrected,
                integrals=integrals,cross=cross,
                passed=all(r['passed'] for r in [*combos,*tests,raw,corrected,*integrals,*cross]))


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'KNOT_V2_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

