"""Paired comparisons, alternating which method runs first."""
from pathlib import Path
import json,sys,time,traceback
import numpy as np
from . import held as A,shared as S,history as H,flow as F
from .qualify import hashfile,error
here=Path(__file__).resolve().parent


def compare(fast,base):
    def measure(f):
        t=time.perf_counter()
        value=f()
        return value,time.perf_counter()-t
    init=error(fast(),base())
    times=[]
    maximum=init
    for i in range(9):
        if i%2:
            b,slow=measure(base)
            a,quick=measure(fast)
        else:
            a,quick=measure(fast)
            b,slow=measure(base)
        times.append([quick,slow])
        maximum=max(maximum,error(a,b))
    a,b=np.array(times).T
    return dict(raw=times,fft_median=float(np.median(a)),direct_median=float(np.median(b)),
                median_ratio=float(np.median(b)/np.median(a)),ratio_median=float(np.median(b/a)),
                fft_wins=int(np.sum(a<b)),difference=maximum,passed=bool(maximum<1e-7))


def run_one(n):
    p=F.DEFAULT.copy()
    p[5]=.16
    w,q=H.DEFAULT_MASS,-.18
    full=compare(lambda:A.Held(p,w,q,n).y,lambda:S.Shared(p,w,q,n).y)
    m=S.Shared(p,w,q,n)
    args=m.k,m.f,m.a
    solve=compare(lambda:S.spectral(*args),lambda:S.direct(*args))
    grad=None
    ok=full['passed'] and solve['passed']
    if n in (640,2560):
        rng=np.random.default_rng(20261210)
        dp=rng.normal(size=12)
        dw=rng.normal(size=3)
        dx=rng.normal(size=n+1)
        by=rng.normal(size=(n+1,4))
        def both(cls):
            v=cls(p,w,q,n,derivative=True)
            return np.r_[v.jvp(dp,dw,dx).ravel(),np.concatenate(v.vjp(by))]
        grad=compare(lambda:both(A.Held),lambda:both(S.Shared))
        ok=ok and grad['passed']
    return dict(n=n,full=full,solve=solve,combined_derivatives=grad,passed=bool(ok))


def run():
    pin=here/'SHARED_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if hashfile(here.parent/f)!=h:raise ValueError(f)
    data=[run_one(n) for n in (160,640,2560,10240)]
    return dict(manifest=hashfile(pin),timings=data,passed=all(q['passed'] for q in data))


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'SHARED_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

