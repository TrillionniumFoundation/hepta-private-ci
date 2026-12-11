"""Cross-check all local analytic blocks and stream the reverse sweep."""
from pathlib import Path
from unittest.mock import patch
import json,sys,time,traceback
import numpy as np
from . import flow as F,history as H,knot_v2 as K,analytic as A
from . import history_qualify as R,stream_qualify as S
from .qualify import hashfile,error
here=Path(__file__).resolve().parent


def cross(p,w,n):
    rng=np.random.default_rng(29639+n)
    x=R.drive(n)+.15*rng.normal(size=n)
    a=A.simulate(p,w,-.18,x)
    b=K.simulate(p,w,-.18,x)
    differences=np.zeros(5)
    for i in range(n+1):
        for j,(u,v) in enumerate(zip(a.coeff[i],b.coeff[i])):
            if u.size:differences[j]=max(differences[j],error(u,v))
    state=error(a.y,b.y)
    e=rng.normal(size=n+16)
    args=e[:12],e[12:15],e[15],e[16:]
    seed=rng.normal(size=a.y.shape),rng.normal(size=a.q.shape)
    def evaluate(obj):
        dy,dq=obj.jvp(*args)
        g=np.concatenate([np.atleast_1d(v) for v in obj.vjp(*seed)])
        gap=error((dy*seed[0]).sum()+seed[1]@dq,g@e)
        return np.r_[dy.ravel(),dq],g,gap
    y,g,v=evaluate(a)
    z,h,u=evaluate(b)
    peak=max(differences.max(),state,v,u,error(g,h),error(y,z))
    return dict(p=p.tolist(),w=w.tolist(),steps=n,block_errors=differences.tolist(),
                state=state,reverse=error(g,h),tangent=error(y,z),pairing=[v,u],peak=peak,
                retained_bytes=[S.memory(a),S.memory(b)],passed=bool(peak<1.e-8))


def benchmark(p,n):
    x=R.drive(n)
    rng=np.random.default_rng(22659)
    seed=rng.normal(size=(n+1,4)),rng.normal(size=n+1)
    def measure(m):
        start=time.perf_counter()
        trace=m.simulate(p,H.DEFAULT_MASS,-.18,x)
        outputs=trace.vjp(*seed)
        seconds=time.perf_counter()-start
        return seconds,np.concatenate([np.atleast_1d(a) for a in outputs])
    measure(A)
    measure(K)
    samples=[]
    gap=[]
    for j in range(3):
        if j%2:
            b,y=measure(K)
            a,z=measure(A)
        else:
            a,z=measure(A)
            b,y=measure(K)
        samples.append([a,b])
        gap.append(error(y,z))
    med=np.median(np.array(samples),axis=0)
    return dict(n=n,samples=samples,median=med.tolist(),speed_ratio=float(med[1]/med[0]),
                difference=max(gap),passed=bool(max(gap)<1e-8))


def run():
    pin=here/'ANALYTIC_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if hashfile(here.parent/f)!=h:raise ValueError(f)
    cases=[]
    for d in [.16,.166]:
        p=F.DEFAULT.copy()
        p[5]=d
        with patch.object(H,'simulate',A.simulate),patch.object(F,'DEFAULT',p):
            checks=[R.check(flag) for flag in [False,True]]
        items=[cross(p,H.DEFAULT_MASS,n) for n in [40,160,320]]
        growth=items[1]['retained_bytes'][0]/items[0]['retained_bytes'][0]
        cases.append(dict(d=d,checks=checks,cross=items,growth=growth,
                   passed=bool(growth<5. and all(v['passed'] for v in checks+items))))
    other=F.DEFAULT.copy()
    other[:6]=[.48,.26,.79,1.24,.66,.191]
    extra=cross(other,np.array([.012,.032,.054]),80)
    bench=F.DEFAULT.copy()
    bench[5]=.16
    timing=[benchmark(bench,n) for n in [40,160,320]]
    return dict(manifest=hashfile(pin),tests=cases,extra=extra,timings=timing,
           passed=all(v['passed'] for v in cases+[extra]+timing))


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'ANALYTIC_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

