"""Global interval inversion and exact rounded references for one E6 design."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
import sys
sys.dont_write_bytecode=True
from pathlib import Path
from hashlib import sha256
from functools import lru_cache
from math import factorial,ceil as ceil_real
import json
HERE=Path(__file__).resolve().parent
ORIG=HERE.parent/'fp_identification'
PINS={'inverse.py':'2c05ba891b8d8d89f8cd5da03ba1e6399305b24ae18e44630c56ca4c4d349cb7',
      'enclosure.py':'5411e84e31ed0a2c895678df64d3ab8fa418dad4d12227b78422a9eaad48e1d7',
      'bench.py':'0d63e0deff51033b5c386d8e978ae2f6e753a7e1dfca46f9fab624ff0c050850'}
def digest(p):
    return sha256(p.read_bytes()).hexdigest()
if not __debug__:
    raise RuntimeError('assertions required')
for f,sig in PINS.items():
    assert digest(ORIG/f)==sig
assert digest(HERE/'PROTOCOL.md')=='59a4f6d2d8ea98c19d60a1d0a1face939d40533cfac5a964035394fd1f4ae6f5'
sys.path.insert(0,str(ORIG))
from enclosure import Interval as I, S as UNIT, F, gaussian, ceil
from inverse import np, cdf, CUTS, first, response, Profile, lift, gradient, LOW, HIGH
from scipy.special import expit
from scipy.optimize import brentq

BITS=50
S=1<<BITS
CUT=1,17
LEVELS=tuple(range(8,33,2))
COUNTS=(16,20,24,28,32)
COUNT_SEED=67385719
WORLD_SEED=680350781
C=I.point
DIAM=512


def mass_counts():
    # Count paths whose first visit to +16 occurs at jump n.
    v=[0]*31
    v[15]=1
    out=[0]
    for n in range(1,DIAM+1):
        assert v[0]==v[-1]
        out.append(v[-1])
        a=[0]+v+[0]
        v=[a[j]+a[j+2] for j in range(31)]
    return out

COUNT=mass_counts()


def ratio(a,b):
    return I(a*UNIT//b,ceil(a*UNIT,b))


@lru_cache(maxsize=256)
def fp_interval(rate,frac):
    """Positive Poisson series times integer first-exit path multiplicities."""
    p=C(float(frac))
    mu=C(float(rate))*3/2
    assert 0<p.lo<=p.hi<UNIT and mu.hi<=192*UNIT and mu.lo>0
    right=left=C(1)
    for _ in range(16):
        right*=2*p
        left*=2*(1-p)
    factor=4*p*(1-p)
    weight=normal=C(1)
    alive=weighted=C(0)
    for n in range(1,DIAM+1):
        weight=weight*mu/n
        normal+=weight
        if n>=16 and n%2==0:
            # Common symmetric factor. Powers right/left are applied only once at the end.
            if n==16:
                power=C(1)
            alive+=ratio(COUNT[n],1<<n)*power
            power*=factor
        weighted+=weight*alive
    # Tail probability <= last unnormalized weight divided by the normalizer.
    # Bound the probability of an exit, not the symmetric factor.
    tail=I(0,weight.hi)
    return tuple((weighted*f+tail)/(normal+tail) for f in (left,right))


def no_reset(r):
    x=C(float(r))*3/4
    assert 0<x.lo<=x.hi<2*UNIT
    total=term=C(1)
    for j in range(1,80):
        term=term*x/j
        total+=term
    return C(1)/(total+I(0,term.hi))


@lru_cache(maxsize=32768)
def primitive(c,m,w):
    return gaussian((C(float(c))-C(float(m)))/C(float(w)))[0]


def reset_range(c,m,wl,wh):
    # Monotone primitive evaluated at both endpoints of the width interval.
    assert wl>0 and wh>=wl
    def spread(x):
        a=primitive(x,m,wl)
        b=primitive(x,m,wh)
        return I(min(a.lo,b.lo),max(a.hi,b.hi))
    low=spread(-1.)
    return (spread(c)-low)/(spread(1.)-low)


def direct_observe(x):
    k,p,q,r,l,h,w=map(float,x)
    return (*fp_interval(k,p),fp_interval(k,q)[1],no_reset(r),
            reset_range(CUTS[14],l,w,w),reset_range(CUTS[15],h,w,w),
            reset_range(CUTS[17],h,w,w))


def quantized(readings,bits):
    steps=1<<bits
    indices=[]
    for v in readings:
        j=v.lo*steps//UNIT
        assert j==v.hi*steps//UNIT
        indices.append(j)
    return np.array([[i/steps,(i+1)/steps] for i in indices])


def contains(cell,readings):
    return all(C(float(l)).lo<=v.lo and v.hi<=C(float(h)).hi
               for (l,h),v in zip(cell,readings,strict=True))


def frequency_cells(readings):
    rng=np.random.default_rng(COUNT_SEED)
    # Probability at each recorded midpoint is an API input, rounded to binary64.
    # Keep enough padding in the inverse intervals to cover this representation.
    probs=np.array([v.mid()/UNIT for v in readings])
    assert all((C(float(p))-v).maximum()<=UNIT//(1<<48) for p,v in zip(probs,readings))
    for exponent in COUNTS:
        n=1<<exponent
        events=rng.binomial(n,probs)
        center=events/n
        radius=2/(1<<(exponent//2))+2**-48
        yield exponent,events.tolist(),np.stack([center-radius,center+radius],1)


def eq(f,x,y):
    return brentq(f,x,y,xtol=2e-15,rtol=1e-15,maxiter=128)


def active_corner(minus,plus,lower):
    # Only signs are relied on. Floating root values are untrusted proposals.
    q=float(expit((np.log(plus)-np.log(minus))/16))
    k=eq(lambda r:first(r,q).sum()-(minus+plus),30,120)
    k+=(-1 if lower else 1)*2**-31
    a,b=fp_interval(k,q)
    if lower:
        assert a.hi<C(float(minus)).lo and b.hi<C(float(plus)).lo
    else:
        assert a.lo>C(float(minus)).hi and b.lo>C(float(plus)).hi
    return k


def ratio_bound(minus,plus,lower):
    p=float(expit((np.log(plus)-np.log(minus))/16))+(-1 if lower else 1)*2**-42
    diff=F(p)**16*F(float(minus))-(1-F(p))**16*F(float(plus))
    assert 0<p<1 and (diff<0 if lower else diff>0)
    return p


def upper_corner(k,y,lower):
    p=eq(lambda p:first(k,p)[1]-y,.25,.75)+(-1 if lower else 1)*2**-42
    z=fp_interval(k,p)[1]
    goal=C(float(y)).lo
    assert z.hi<goal if lower else z.lo>goal
    return p


def mean_at(c,y,w):
    return eq(lambda m:cdf(c,m,w)-y,-.6,.6)


def width_corner(y1,y2,lower):
    a,b=CUTS[15],CUTS[17]
    def residual(w):
        return cdf(b,mean_at(a,y1,w),w)-y2
    if residual(.06)<0:
        if not lower:
            raise ValueError('no possible width')
        return .06
    if residual(.12)>0:
        if lower:
            raise ValueError('no possible width')
        return .12
    w=eq(residual,.06,.12)+(-1 if lower else 1)*2**-39
    m=mean_at(a,y1,w)+(1 if lower else -1)*2**-42
    first_read=reset_range(a,m,w,w)
    second=reset_range(b,m,w,w)
    if lower:
        assert first_read.hi<C(float(y1)).lo and second.lo>C(float(y2)).hi
    else:
        assert first_read.lo>C(float(y1)).hi and second.hi<C(float(y2)).lo
    return w


def mean_corner(c,y,wl,wh,lower):
    m=(min if lower else max)(mean_at(c,y,w) for w in (wl,wh))
    for n in range(24):
        trial=m+(-1 if lower else 1)*(2**(n-42))
        z=reset_range(c,trial,wl,wh)
        if z.lo>C(float(y)).hi if lower else z.hi<C(float(y)).lo:
            return trial
    raise ValueError('unresolved mean')


def box(cell):
    if cell.shape!=(7,2) or not np.isfinite(cell).all():
        raise ValueError('invalid measurements')
    lo,hi=cell.T
    if not (0<lo).all() or not (lo<=hi).all() or not (hi<1).all() or hi[0]+hi[1]>=1:
        raise ValueError('unusable probability cell')
    kl=active_corner(lo[0],lo[1],True)
    kh=active_corner(hi[0],hi[1],False)
    pl=ratio_bound(hi[0],lo[1],True)
    ph=ratio_bound(lo[0],hi[1],False)
    ql=upper_corner(kh,lo[2],True)
    qh=upper_corner(kl,hi[2],False)
    rl=-np.log(hi[3])/.75-2**-42
    rh=-np.log(lo[3])/.75+2**-42
    assert no_reset(rl).lo>C(float(hi[3])).hi and no_reset(rh).hi<C(float(lo[3])).lo
    wl=width_corner(lo[5],hi[6],True)
    wh=width_corner(hi[5],lo[6],False)
    means=[(mean_corner(c,hi[i],wl,wh,True),mean_corner(c,lo[i],wl,wh,False))
           for i,c in ((4,CUTS[14]),(5,CUTS[15]))]
    b=np.array([(kl,kh),(pl,ph),(ql,qh),(rl,rh),*means,(wl,wh)])
    if np.any(b[:,0]>b[:,1]) or not np.isfinite(b).all():
        raise ValueError('empty outer box')
    return b


def physical_witness(x):
    """Sufficient exact dyadic checks at b=1 for each positive witness."""
    k,p,q,r,l,h,w=map(lambda z:F(float(z)),x)
    return (F(35,100)**2<k/256<F(4,5)**2 and abs(k*(p-F(1,2))/8)<F(1,5)
            and abs(k*(q-p)/8)<F(9,10) and F(1,4)<r<2 and
            max(abs(l),abs(h))<F(3,5) and F(3,50)<w<F(3,25))


def clipped(z):
    return max(0,z.lo*S//UNIT),min(S,ceil(z.hi*S,UNIT))


def coefficients(b):
    # dt integration uses a 128 Hz uniformization clock.
    assert b.shape==(7,2) and b[0,0]>0 and b[0,1]<=128 and b[3,0]>0 and b[3,1]<2.1
    def realbox(i):
        return I(C(float(b[i,0])).lo,C(float(b[i,1])).hi)
    k,p,q,r=[realbox(i) for i in range(4)]
    records=[clipped(t) for t in (k/128,r/128,2*p-q,p,q)]
    wlo,whi=b[6]
    for l,h in b[4:6]:
        for cut in CUTS:
            lower=reset_range(cut,h,wlo,whi)
            upper=reset_range(cut,l,wlo,whi)
            records.append(clipped(I(lower.lo,upper.hi)))
    assert all(0<=l<=h<=S for l,h in records)
    return np.array(records,dtype='i8')


@lru_cache(maxsize=1)
def poisson_weights():
    # Dyadic positive lower / upper Poisson probabilities for four duration tables.
    nmax=448
    out=np.empty((nmax+1,4,2),dtype='i8')
    for i,mu in enumerate((32,64,96,192)):
        term=total=C(1)
        series=[term]
        for j in range(1,nmax+1):
            term=term*mu/j
            total+=term
            series.append(term)
        assert mu*2<nmax+2 and term.hi*S<total.lo
        for j,t in enumerate(series):
            out[j,i]=clipped(t/(total+I(0,term.hi)))
        assert out[:,i,0].sum()<=S<=out[:,i,1].sum()+1
    return out
