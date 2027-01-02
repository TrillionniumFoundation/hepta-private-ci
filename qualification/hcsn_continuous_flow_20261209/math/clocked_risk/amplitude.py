"""Enclose maximal admissible amplitude, and check a causal raw-price waiting flow."""
from pathlib import Path
from functools import lru_cache
from hashlib import sha256
from math import factorial
from heapq import heappop,heappush
import time,sys,json,traceback
from mpmath import iv
import mpmath
import numpy as np
from scipy.integrate import quad
from .model import Problem,schedule
from .qualify import controls
here=Path(__file__).resolve().parent
iv.dps=44
I=iv.mpf


def high(x):return float(np.nextafter(float(x.b),np.inf))
def low(x):return float(np.nextafter(float(x.a),-np.inf))


def encloser(p):
    D,r,L,a,V,lam=map(I,[p.D,p.r,p.L,p.a,p.speed,p.lam])
    m=p.order
    constant=I(factorial(m))/lam**(m+1)

    @lru_cache(maxsize=8192)
    def point(b,q):
        Z=L-I(b)
        u=a-I(b) if q is None else I(q)*Z
        z=lam*u
        e=iv.exp(-z)
        total=term=I(1)
        for j in range(1,m+1):
            term=term*z/j
            total=total+term
        M=constant*(1-e*total)
        M1=((m+1)*M-e*u**(m+1))/lam
        return Z*M-M1,M

    def bounds(box):
        b0,b1,q0,q1=box
        b=I([b0,b1])
        Z=L-b
        u=I([q0,q1])*Z
        distance=(1-I([q0,q1]))*Z
        # Both A(q,Z) and M(qZ) increase in q and Z.
        Al,Ml=point(b1,q0)
        Ah,Mh=point(b0,q1)
        A=I([Al.a,Ah.b])
        M=I([Ml.a,Mh.b])
        Nl,Nml=point(b1,None)
        Nh,Nmh=point(b0,None)
        N=I([Nl.a,Nh.b])
        assert N>0
        Nm=I([Nml.a,Nmh.b])
        reset=a-b
        e=iv.exp(-lam*u)
        Ab=-u**m*e*distance-M
        Nb=-reset**m*iv.exp(-lam*reset)*(L-a)-Nm
        xx=e*u**(m-1)*((m-lam*u)*distance-u)
        F=A/N
        Fb=(Ab-F*Nb)/N
        return r*F+V*abs(Fb)-D*xx/N
    return bounds


def certify(p,limit=16000):
    envelope=encloser(p)
    queue=[]
    lower=0.
    witness=None
    for b in [p.lower,p.upper]:
        for q in np.linspace(0.,1.,81):
            value=low(envelope((b,b,q,q)))
            if value>lower:lower=value;witness=[b,q]
    first=(p.lower,p.upper,0.,1.)
    heappush(queue,(-high(envelope(first)),first))
    count=0
    while count<limit:
        upper=-queue[0][0]
        if upper/lower<1.0045:break
        _,(b0,b1,q0,q1)=heappop(queue)
        bm,qm=.5*(b0+b1),.5*(q0+q1)
        if (b1-b0)>(q1-q0)*.25:
            halves=[(b0,bm,q0,q1),(bm,b1,q0,q1)]
        else:
            halves=[(b0,b1,q0,qm),(b0,b1,qm,q1)]
        for cell in halves:
            top=high(envelope(cell))
            if top>lower:heappush(queue,(-top,cell))
        count+=1
        # Occasional better point witnesses at the current best wall.
        if count%64==0:
            value=low(envelope((b1,b1,qm,qm)))
            if value>lower:lower=value;witness=[b1,qm]
    upper=max(-queue[0][0],lower)
    safe=low(I(p.r)/I(upper))
    cap=high(I(p.r)/I(lower))
    chosen=.99*safe
    ratio=cap/safe-1
    floor=low(I(p.r)-I(chosen)*I(upper))
    return dict(order=p.order,lam=p.lam,splits=count,witness=witness,B=[lower,upper],
       epsilon_bounds=[safe,cap],relative_width=ratio,conservative=p.eps,chosen=chosen,
       gain=chosen/p.eps,loss_lower=floor,passed=bool(floor>0 and ratio<.005))


class Tuned(Problem):
    @property
    def eps(self):return self.chosen


def compensation(p):
    k=p.k
    def derivative(t):
        b,v=schedule(t)
        return v*np.cosh(k*(p.L-p.a))/(2*p.r*np.cosh(k*(p.L-b)*.5)**2)
    rows=[]
    for t in np.linspace(0.,2.,25):
        b,v=schedule(t)
        future=schedule(t+p.d)[0]
        src=lambda s:-np.exp(-p.r*(p.d-s))*np.exp(-p.r*s)*derivative(t+s)
        cash=quad(src,0.,p.d,epsabs=1e-13,epsrel=1e-13)[0]
        short=p.eta*p.original(b,p.a)
        next_reset=p.eta*p.original(future,p.a)
        rows.append([t,cash,next_reset-short,next_reset+cash-short])
    gap=max(abs(t[-1]) for t in rows)
    raw=max(abs(t[-2]) for t in rows)
    return dict(rows=rows,max_error=gap,without_compensation=raw,passed=bool(gap<1.e-11 and raw>1e-4))


def run():
    pin=here/'AMPLITUDE_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if sha256((here.parent/f).read_bytes()).hexdigest()!=h:raise ValueError(f)
    results=[certify(Problem(order=j,lam=k)) for j,k in [(1,4.),(3,4.),(5,5.)]]
    p=Tuned()
    p.chosen=results[1]['chosen']
    policy=controls(p)
    cash=compensation(p)
    return dict(manifest=sha256(pin.read_bytes()).hexdigest(),mpmath=mpmath.__version__,
        precision=iv.dps,profiles=results,policy=policy,cash=cash,
        passed=all(r['passed'] for r in results+[policy,cash]))


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'AMPLITUDE_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc())
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],r.get('error'),r['seconds'])
    if not r['passed']:raise SystemExit(1)

