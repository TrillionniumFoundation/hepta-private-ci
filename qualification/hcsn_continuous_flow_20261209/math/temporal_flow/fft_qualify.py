"""Qualification of the held-wall Toeplitz inverse and local derivatives."""
from pathlib import Path
import json,sys,time,traceback
import numpy as np
from . import flow as F,history as H,knot_v2 as K,held as A,integer_residual as I
from .qualify import norm,error,hashfile
here=Path(__file__).resolve().parent


def small(d):
    n=40
    q=-.18
    w=H.DEFAULT_MASS
    p=F.DEFAULT.copy()
    p[5]=d
    model=A.Held(p,w,q,n,derivative=True)
    ref=K.simulate(p,w,q,np.full(n,q),prescribed=True)
    rng=np.random.default_rng(20261210)
    bar=rng.normal(size=ref.y.shape)
    grad=np.concatenate(model.vjp(bar))
    eps=1.e-6
    table=[]
    for j,e in enumerate(np.eye(n+10)):
        dp=np.r_[e[:6],np.zeros(6)]
        dw=e[6:9]
        x=e[9:]
        actual=model.jvp(dp,dw,x)
        old=ref.jvp(dp,dw,x[0],x[1:])[0]
        def run(h):
            return K.simulate(p+h*dp,w+h*dw,q+h*x[0],q+h*x[1:],
                              prescribed=True,derivative=False).y
        fd=(run(eps)-run(-eps))/(2*eps)
        table.append([error(actual,old),error(actual,fd),
                      error((bar*actual).sum(),grad[j]),norm(actual[:j-9]) if j>9 else 0.])
    worst=np.max(table,axis=0)
    value=error(model.y,ref.y)
    minimum=float(model.y[:,:2].min())
    return dict(d=d,n=n,values=value,coordinate_errors=table,maximum=worst.tolist(),minimum=minimum,
             passed=bool(value<1e-8 and worst[0]<1e-8 and worst[1]<5e-6 and worst[2]<1e-9
                 and worst[3]<1e-9 and minimum>=-1e-9))


def measure(f):
    runs=[]
    for repeat in range(4):
        start=time.perf_counter()
        v=f()
        runs.append(time.perf_counter()-start)
    return dict(cold=runs[0],all=runs[1:],median=float(np.median(runs[1:]))),v


def pair(p,w,q,n):
    rng=np.random.default_rng(20261210)
    dp=rng.normal(size=12)
    dw=rng.normal(size=3)
    dq=rng.normal(size=n+1)
    bv=rng.normal(size=(n+1,4))
    start=time.perf_counter()
    x=A.Held(p,w,q,n,derivative=True)
    dy=x.jvp(dp,dw,dq)
    result=np.concatenate(x.vjp(bv))
    fast=time.perf_counter()-start
    start=time.perf_counter()
    y=K.simulate(p,w,q,np.full(n,q),prescribed=True)
    d=y.jvp(dp,dw,dq[0],dq[1:])[0]
    gp,gw,q0,hist=y.vjp(bv,np.zeros(n+1))
    old=np.r_[gp[:6],gw,q0,hist]
    slow=time.perf_counter()-start
    return dict(fast=fast,reference=slow,forward=error(dy,d),reverse=error(result,old),
                ratio=slow/fast,passed=bool(max(error(dy,d),error(result,old))<1e-7))


def benchmark(n):
    p=F.DEFAULT.copy()
    p[5]=.16
    q=-.18
    w=H.DEFAULT_MASS
    fast,m=measure(lambda:A.Held(p,w,q,n))
    baseline=None
    val=None
    ratio=None
    cert=None
    deriv=None
    ok=True
    if n<=2560:
        baseline,r=measure(lambda:K.simulate(p,w,q,np.full(n,q),prescribed=True,derivative=False))
        val=error(m.y,r.y)
        ratio=baseline['median']/fast['median']
        start=time.perf_counter()
        cert=I.check(m)
        cert['audit_seconds']=time.perf_counter()-start
        ok=val<1e-7 and cert['passed']
    if n<=640:
        deriv=pair(p,w,q,n)
        ok=ok and deriv['passed']
    minimum=float(m.y[:,:2].min())
    return dict(steps=n,fast=fast,reference=baseline,median_ratio=ratio,
                derivative=deriv,certificate=cert,terminal=m.y[-1].tolist(),min_value=minimum,
                forward_error=val,passed=bool(ok and minimum>=-1.e-9 and np.isfinite(m.y).all()))


def run():
    pin=here/'FFT_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if hashfile(here.parent/f)!=h:raise ValueError(f)
    rng=np.random.default_rng(20261210)
    x=[int(i) for i in rng.integers(-2**55,2**55,size=61)]
    y=[int(i) for i in rng.integers(-2**55,2**55,size=61)]
    audit=all(v==sum(x[j]*y[i-j] for j in range(i+1)) for i,v in enumerate(I.multiply(x,y)))
    tests=[small(d) for d in [.16,.166]]
    timings=[benchmark(n) for n in [160,640,2560,10240,40960]]
    return dict(manifest=hashfile(pin),integer_control=audit,tests=tests,benchmarks=timings,
                passed=bool(audit and all(r['passed'] for r in tests+timings)))


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'FFT_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

