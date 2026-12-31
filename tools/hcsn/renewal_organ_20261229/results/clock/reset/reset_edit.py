"""Two-distance renewal cell with deterministic refractory delay and interval-certified writes."""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal
import math,hashlib
import mpmath as mp
import numpy as np
from scipy.special import ndtr
from scipy.optimize import brentq
import first_reset as kernel

SOURCE="1790ab7b763d6b97ac48148719cec9d4676778426faf08633a7da7a736f93715"
if hashlib.sha256(Path(kernel.__file__).read_bytes()).hexdigest()!=SOURCE:raise ValueError('kernel')
SLOTS=('x','reset','mu','sigma','delay','time')
NAMES=('m','j')+tuple(v+'_'+s for v in ('m','j')for s in SLOTS)

def require(ok,why):
    if not ok:raise ValueError(why)
def frac(x):
    if isinstance(x,F):return x
    return F(Decimal(kernel.real_decimal(x)))

def validate(params):
    x,r,mu,s,d,t=map(frac,params)
    require(F(3,4)<=x<=F(5,4)and F(3,4)<=r<=F(5,4),'distances')
    require(abs(mu)<=F(3,5)and F(3,5)<=s<=1,'diffusion')
    require(F(1,8)<=d<=1 and 0<=t<=3,'positive delay and horizon')
    return x,r,mu,s,d,t

def active(params):
    x,r,mu,s,d,t=validate(params)
    # Rational test on the time edge; never truncate an infinite positive tail.
    for k in range(24):
        time=t-k*d
        if time<=0:return
        yield k,(x+k*r,mu,s,time)

class Counters:
    def __init__(self):
        self.operations=dict(cdf_endpoints=0,taylor_terms=0,continued_fraction_levels=0)
        self.terms=0
def iv(x):
    x=frac(x)
    return mp.iv.mpf(x.numerator)/x.denominator
def enclosure(params,budget):
    mp.iv.dps=80
    sums=[mp.iv.mpf(0)for _ in NAMES]
    for k,values in active(params):
        z=kernel.term(tuple(map(iv,values)),1,64,budget)
        budget.terms+=1
        m,j,md,mu,ms,mt,jd,ju,js,jt=z
        v=(m,j,md,k*md,mu,ms,-k*mt,mt,jd,k*jd,ju,js,-k*jt,jt)
        for i,q in enumerate(v):sums[i]+=q
    return dict(zip(NAMES,sums))

def converted(a):
    with mp.workdps(110):v=float((mp.mpf(a.a)+mp.mpf(a.b))/2)
    require(math.isfinite(v),'finite output')
    return v,kernel.simple_upper(abs(iv(v)-a))
def eval64(params,budget):
    z=enclosure(params,budget)
    values={k:converted(v)for k,v in z.items()}
    require(max(t[1]for t in values.values())<=1e-12,'rounding')
    return {k:v[0]for k,v in values.items()},{k:v[1]for k,v in values.items()}

def propose(x,r,mu,s,d,t):
    """Only a numerical proposal. Sign, feasibility and the actual F32 return are rechecked."""
    y=0.
    for k in range(24):
        w=t-k*d
        if w<=0:break
        a=x+k*r
        b=s*math.sqrt(w)
        y+=ndtr(-(a+mu*w)/b)+math.exp(-2*mu*a/(s*s))*ndtr(-(a-mu*w)/b)
    return y/t

def edit(mu,s,d,ta,tb,rate_a,rate_b,budget):
    """Identify x from the first rate, reset from the second. Both targets in events/time."""
    mp.iv.dps=80
    mu,s,d,ta,tb,ya,yb=map(frac,(mu,s,d,ta,tb,rate_a,rate_b))
    require(0<ta<=d<tb<=3 and min(ya,yb)>0,'two separated positive target times')
    lo,hi=F(3,4),F(5,4)
    validate((lo,lo,mu,s,d,tb))
    def rate(x,r,t):
        return enclosure((x,r,mu,s,d,t),budget)['m']/iv(t)
    def gap(x,r,t,v):
        return rate(x,r,t)-iv(v)
    first=(gap(lo,lo,ta,ya),gap(hi,lo,ta,ya))
    if first[0].b<0 or first[1].a>0:return dict(status='first_excluded')
    if not(first[0].a>0 and first[1].b<0):return dict(status='first_unresolved')
    M,S,D,A,B,Y,Z=map(float,(mu,s,d,ta,tb,ya,yb))
    try:
        x=brentq(lambda z:propose(z,1.,M,S,D,A)-Y,.75,1.25,xtol=1.e-14)
    except ValueError:return dict(status='first_proposal_failed')
    mid=frac(x)
    for j in (42,38,34,30,26):
        l=max(lo,mid-F(1,2**j));h=min(hi,mid+F(1,2**j))
        if gap(l,lo,ta,ya).a>0 and gap(h,lo,ta,ya).b<0:break
    else:return dict(status='first_bracket_failed')
    if gap(l,lo,tb,yb).b<0 or gap(h,hi,tb,yb).a>0:return dict(status='second_excluded')
    try:
        r=brentq(lambda z:propose(x,z,M,S,D,B)-Z,.75,1.25,xtol=1.e-14)
    except ValueError:return dict(status='second_proposal_failed')
    mid=frac(r)
    for j in (39,35,31,27,23,19):
        rl=max(lo,mid-F(1,2**j));rh=min(hi,mid+F(1,2**j))
        # Worst x for a positive lower-r residual is h, and conversely for negative.
        if gap(h,rl,tb,yb).a>0 and gap(l,rh,tb,yb).b<0:break
    else:return dict(status='second_bracket_failed')
    data=np.asarray([x,r],dtype='<f4').tobytes()
    px,pr=map(frac,np.frombuffer(data,dtype='<f4'))
    err=[kernel.simple_upper(abs(gap(px,pr,t,v)))for t,v in ((ta,ya),(tb,yb))]
    radii=[kernel.simple_upper(iv(max(abs(a-p),abs(b-p))))for p,a,b in ((px,l,h),(pr,rl,rh))]
    ok=max(err)<=2.e-7 and max(radii)<=2.e-7
    return dict(status='accepted'if ok else 'stored_precision_failed',written_f32=list(map(float,(px,pr))),
        exact_bracket=list(map(str,(l,h,rl,rh))),coordinate_error=radii,rate_error=err,
        hex=data.hex()if ok else None)
