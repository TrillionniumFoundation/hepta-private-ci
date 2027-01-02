"""Outward integer bounds for the NLL derivative of fixed saved logits."""
from fractions import Fraction
from functools import lru_cache
import math
import numpy as np

PRECISION_BITS=112
SCALE=1<<PRECISION_BITS
GRID=1024
CUTOFF=64*GRID
DEGREE=32

def ceildiv(a,b):
    if b<=0: raise ValueError("positive divisor")
    return -((-a)//b)

@lru_cache(maxsize=CUTOFF+1)
def exp_negative_grid(k):
    """Return integer L,U with L/SCALE <= exp(-k/GRID) <= U/SCALE."""
    if type(k) is not int or not 0<=k<=CUTOFF: raise ValueError("bounded integer grid")
    if k==0: return SCALE,SCALE
    s=0
    while k>128*(1<<s): s+=1
    a,b=k,GRID*(1<<s)
    lo=hi=SCALE
    total_lo=total_hi=SCALE
    for j in range(1,DEGREE+1):
        lo=(lo*a)//(b*j)
        hi=ceildiv(hi*a,b*j)
        total_lo+=lo
        total_hi+=hi
    next_hi=ceildiv(hi*a,b*(DEGREE+1))
    tail_hi=ceildiv(next_hi*b*(DEGREE+2),b*(DEGREE+2)-a)
    total_hi+=tail_hi
    lower=(SCALE*SCALE)//total_hi
    upper=ceildiv(SCALE*SCALE,total_lo)
    for _ in range(s):
        lower=(lower*lower)//SCALE
        upper=ceildiv(upper*upper,SCALE)
    return max(0,lower),min(SCALE,upper)

def exp_bin(k):
    """A score in bin k has shifted exponential in this outward interval."""
    k=int(k)
    if k<0: raise ValueError("nonnegative bin")
    if k>=CUTOFF: return 0,exp_negative_grid(CUTOFF)[1]
    return exp_negative_grid(k+1)[0],exp_negative_grid(k)[1]

def outward_float(x,upper):
    f=float(x)
    exact=Fraction.from_float(f)
    if (upper and exact<x) or (not upper and exact>x):
        f=math.nextafter(f,math.inf if upper else -math.inf)
    return f

def row_direction(parent,candidate,columns,label):
    parent=np.asarray(parent);candidate=np.asarray(candidate);columns=np.asarray(columns)
    if parent.dtype!=np.dtype("float64") or candidate.dtype!=np.dtype("float64") or parent.ndim!=1 or candidate.shape!=parent.shape:
        raise ValueError("binary64 endpoint vectors")
    if not len(parent) or len(parent)>50304 or not np.isfinite(parent).all() or not np.isfinite(candidate).all():
        raise ValueError("finite bounded vocabulary")
    if np.max(np.abs(parent))>2**20 or np.max(np.abs(candidate))>2**20:
        raise ValueError("absolute logit bound")
    if columns.ndim!=1 or columns.dtype.kind not in "iu" or np.any(columns<0) or np.any(columns>=len(parent)) or any(int(columns[j+1])<=int(columns[j]) for j in range(len(columns)-1)):
        raise ValueError("unique ascending sparse columns")
    if type(label) is not int or not 0<=label<len(parent): raise ValueError("label")
    outside=np.ones(len(parent),bool);outside[columns]=False
    if not np.array_equal(parent[outside],candidate[outside]): raise ValueError("undeclared endpoint changes")
    if np.array_equal(parent,candidate): return {"lower_units":0,"upper_units":0,"changed_columns":0,"bins":0}
    # Multiplication by 2**10 is exact on admitted binary64 values.
    q=np.floor(parent*GRID).astype(np.int64)
    distance=int(q.max())-q
    values,counts=np.unique(distance,return_counts=True)
    zl=zu=0
    for k,count in zip(values,counts):
        l,u=exp_bin(k);zl+=int(count)*l;zu+=int(count)*u
    if zl<=0 or zu<zl: raise ArithmeticError("positive partition enclosure")
    nl=nu=Fraction(0)
    changes=0
    for j in columns:
        j=int(j)
        delta=Fraction.from_float(float(candidate[j]))-Fraction.from_float(float(parent[j]))
        if delta==0: continue
        changes+=1
        l,u=exp_bin(distance[j])
        nl+=delta*(l if delta>=0 else u)
        nu+=delta*(u if delta>=0 else l)
    endpoints=(nl/zl,nl/zu,nu/zl,nu/zu)
    label_delta=Fraction.from_float(float(candidate[label]))-Fraction.from_float(float(parent[label]))
    lower,upper=min(endpoints)-label_delta,max(endpoints)-label_delta
    l=(lower.numerator*SCALE)//lower.denominator
    u=ceildiv(upper.numerator*SCALE,upper.denominator)
    return {"lower_units":l,"upper_units":u,"changed_columns":changes,"bins":len(values)}

def summarize(rows):
    if not rows: raise ValueError("nonempty rows")
    l=sum(r["lower_units"] for r in rows)
    u=sum(r["upper_units"] for r in rows)
    den=SCALE*len(rows)
    return {"rows":len(rows),"precision_bits":PRECISION_BITS,"grid_denominator":GRID,"cutoff":CUTOFF//GRID,"taylor_degree":DEGREE,
            "mean_lower":outward_float(Fraction(l,den),False),"mean_upper":outward_float(Fraction(u,den),True),
            "mean_exact_lower_numerator":str(l),"mean_exact_upper_numerator":str(u),"mean_exact_denominator":str(den),
            "strictly_positive_proved":l>0,"strictly_negative_proved":u<0,
            "positive_rows_proved":sum(r["lower_units"]>0 for r in rows),
            "negative_rows_proved":sum(r["upper_units"]<0 for r in rows),
            "row_intervals":[[outward_float(Fraction(r["lower_units"],SCALE),False),outward_float(Fraction(r["upper_units"],SCALE),True)] for r in rows]}
