"""Dynamic wall comparison with complete past and no retained dense tape."""
from pathlib import Path
from unittest.mock import patch
import sys,json,time,traceback
import numpy as np
from . import history as H,flow as F,knot_v2 as K,stream as S,history_qualify as R
from .qualify import hashfile,error
here=Path(__file__).resolve().parent


def memory(a):
    seen=set()
    def count(x):
        if id(x) in seen:return 0
        seen.add(id(x))
        if isinstance(x,np.ndarray):
            if x.base is not None:return count(x.base)
            return x.nbytes
        if isinstance(x,(list,tuple)):return sum(count(v) for v in x)
        if isinstance(x,dict):return sum(count(v) for v in x.values())
        if hasattr(x,'__dict__'):return count(vars(x))
        return 0
    return count(a)


def benchmark(p,n):
    x=R.drive(n)
    def trial(module):
        start=time.perf_counter()
        a=module.simulate(p,H.DEFAULT_MASS,-.18,x,derivative=False)
        elapsed=time.perf_counter()-start
        return a,elapsed
    trial(S)
    trial(K)
    times=[]
    delta=[]
    for i in range(5):
        if i%2:
            b,t=trial(K)
            a,s=trial(S)
        else:
            a,s=trial(S)
            b,t=trial(K)
        times.append([s,t])
        delta.append(max(error(a.y,b.y),error(a.q,b.q)))
    m=float(a.y[:,:2].min())
    mob=float(a.db.min())
    med=np.median(np.array(times),axis=0)
    return dict(n=n,seconds=times,median=med.tolist(),speed_ratio=float(med[1]/med[0]),
                minimum=m,mobility=mob,error=max(delta),
                passed=bool(m>=-1.e-9 and mob>=.06299 and max(delta)<1.e-8))


def full(p,n):
    rng=np.random.default_rng(20261210)
    x=R.drive(n)
    seed=rng.normal(size=(n+1,4)),rng.normal(size=n+1)
    e=rng.normal(size=n+16)
    def both(module):
        start=time.perf_counter()
        a=module.simulate(p,H.DEFAULT_MASS,-.18,x)
        forward=time.perf_counter()-start
        count=memory(a)
        start=time.perf_counter()
        y,q=a.jvp(e[:12],e[12:15],e[15],e[16:])
        tangent=time.perf_counter()-start
        start=time.perf_counter()
        g=np.concatenate([np.atleast_1d(v) for v in a.vjp(*seed)])
        reverse=time.perf_counter()-start
        pair=error((y*seed[0]).sum()+q@seed[1],g@e)
        r=dict(forward=forward,tangent=tangent,reverse=reverse,retained_array_bytes=count,
               pairing=pair,mobility=float(a.db.min()),minimum=float(a.y[:,:2].min()),
               passed=bool(pair<1e-8 and a.db.min()>=.06299 and a.y[:,:2].min()>=-1e-9))
        return r,np.r_[a.y.ravel(),a.q],np.r_[y.ravel(),q,g]
    one,v,d=both(S)
    two,x,y=both(K)
    val=error(v,x)
    grad=error(d,y)
    return dict(n=n,stream=one,tape=two,primal_error=val,derivative_error=grad,
                passed=bool(val<1.e-8 and grad<1.e-7 and one['passed'] and two['passed']))


def run():
    pin=here/'STREAM_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if hashfile(here.parent/f)!=h:raise ValueError(f)
    tests=[]
    for d in [.16,.166]:
        p=F.DEFAULT.copy()
        p[5]=d
        with patch.object(H,'simulate',S.simulate),patch.object(F,'DEFAULT',p):
            checks=[R.check(False),R.check(True)]
        levels=[full(p,n) for n in [40,160]]
        ratio=levels[1]['stream']['retained_array_bytes']/levels[0]['stream']['retained_array_bytes']
        tests.append(dict(d=d,checks=checks,levels=levels,storage_growth=ratio,
                    passed=bool(ratio<5 and all(r['passed'] for r in checks+levels))))
    p=F.DEFAULT.copy()
    p[5]=.16
    times=[benchmark(p,n) for n in [80,320,1280]]
    return dict(manifest=hashfile(pin),tests=tests,timings=times,
                passed=all(r['passed'] for r in tests+times))


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'STREAM_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

