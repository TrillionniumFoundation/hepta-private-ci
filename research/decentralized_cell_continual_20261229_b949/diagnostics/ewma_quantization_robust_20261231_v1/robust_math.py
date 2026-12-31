"""Exact construction for one quantization-robust EWMA slack LP.

No solver is called here. Stored F32 acceptance always uses the original gates.
"""
from fractions import Fraction as F
import math
import sys
import warnings
import numpy as np
import exact_check as original

U32=F(1,2**24)
ETA32=F(1,2**149)
U64=F(1,2**53)
GAMMA=51*U64/(1-51*U64)
TAU=F(100,2**1074)
KAPPA=U32+GAMMA*(1+U32)
MAX32=F((2**24-1)*2**104)
MAX64=F(sys.float_info.max)
WIDTH=24
ROWS=332
VARIABLES=73
INEQUALITIES=429

def exact(value):
    return original.q(value)

def finite_outer_bound(value):
    if value<=0 or value>2*MAX32:
        raise ValueError("Budget box does not fit the finite F32 domain")
    rounded=float(value)
    if F(rounded)<value:
        rounded=math.nextafter(rounded,math.inf)
    if not math.isfinite(rounded) or F(rounded)<value or F(rounded)>2*MAX32:
        raise ValueError("Outward dyadic bound leaves the finite F32 domain")
    return rounded

def build(problem):
    p=problem
    if p["representation"]!="ewma" or len(p["indices"])!=ROWS:
        raise ValueError("Only the frozen EWMA 332-row problem is authorized")
    prior=original.coefficients(p["prior"].tolist())
    scale=[exact(v) for v in p["scale"].tolist()]
    if len(scale)!=WIDTH or min(scale)<=0:
        raise ValueError("Positive original RMS required")
    ideal_box=[abs(w)+original.BUDGET/s for w,s in zip(prior,scale)]
    box=[finite_outer_bound(v) for v in ideal_box]
    box_q=list(map(F,box))
    all_h=[[exact(v) for v in row] for row in p["h"].tolist()]
    if len(all_h)!=384 or any(len(row)!=WIDTH for row in all_h):
        raise ValueError("All original train rows required for consumer domain")
    consumer_bounds=[sum((abs(x)*((1+U32)*b+ETA32)
                         for x,b in zip(row,box_q)),F(0)) for row in all_h]
    if max(consumer_bounds)>=MAX64/4:
        raise ValueError("Binary64 product/sum overflow cannot be excluded")
    h=[all_h[i] for i in p["indices"]]
    a=[];rhs=[]
    for row,sign in zip(h,p["signs"]):
        if sign not in (-1,1):
            raise ValueError("Original binary labels required")
        coefficients=[F(0)]*VARIABLES
        for j,value in enumerate(row):
            coefficients[j]=-sign*value
            coefficients[48+j]=KAPPA*abs(value)
        coefficients[72]=F(1)
        a.append(coefficients)
        rhs.append(-original.MARGIN-(1+GAMMA)*ETA32*sum(map(abs,row))-TAU)
    for direction in (1,-1):
        for j in range(WIDTH):
            row=[F(0)]*VARIABLES
            row[j]=F(direction);row[24+j]=-F(1)
            a.append(row);rhs.append(direction*prior[j])
    for direction in (1,-1):
        for j in range(WIDTH):
            row=[F(0)]*VARIABLES
            row[j]=F(direction);row[48+j]=-F(1)
            a.append(row);rhs.append(F(0))
    row=[F(0)]*VARIABLES
    for j,s in enumerate(scale):
        row[24+j]=s;row[48+j]=U32*s
    a.append(row);rhs.append(original.BUDGET-ETA32*sum(scale))
    if len(a)!=INEQUALITIES or any(len(row)!=VARIABLES for row in a):
        raise ValueError("Fixed 429-by-73 robust LP required")
    aa=np.asarray([[float(v) for v in row] for row in a],dtype="<f8")
    bb=np.asarray([float(v) for v in rhs],dtype="<f8")
    objective=np.zeros(VARIABLES,dtype="<f8");objective[72]=-1.
    if not np.isfinite(aa).all() or not np.isfinite(bb).all():
        raise ValueError("Finite robust numerical proposal required")
    bounds=[(-b,b) for b in box]+[(0.,None)]*49
    return dict(a_exact=a,b_exact=rhs,a=aa,b=bb,objective=objective,
        bounds=bounds,box=box_q,
        domain=dict(original_rows=384,named_constraints=ROWS,
            f32_max=str(MAX32),f64_max=str(MAX64),
            original_budget_box=[str(v) for v in ideal_box],
            enclosing_binary64_box=[str(v) for v in box_q],
            maximum_binary64_absolute_sum_bound=str(max(consumer_bounds)),
            all_binary64_sum_bounds_below_quarter_max=True),
        constants=dict(u32=str(U32),eta32=str(ETA32),gamma51=str(GAMMA),
            tau=str(TAU),kappa=str(KAPPA)),
        variables=dict(w=[0,24],d=[24,48],z=[48,72],sigma=72),
        row_groups=dict(original_robust_margin=[0,332],
            absolute_increment=[332,380],absolute_weight=[380,428],
            certified_stored_budget=[428,429]))

def centered_field(raw):
    w=np.asarray(raw,dtype="<f8")
    if w.shape!=(WIDTH,) or not np.isfinite(w).all():
        raise ValueError("Exactly 24 finite score coefficients required")
    if any(abs(exact(v))>2*MAX32 for v in w.tolist()):
        raise ValueError("Coefficient half is outside finite F32 range")
    # Binary64 halving is exact except for binary64 underflow. In that range
    # both the exact and rounded halves round to binary32 zero.
    with warnings.catch_warnings(record=True) as messages:
        warnings.simplefilter("always")
        field=np.asarray(np.stack((-.5*w,.5*w)),dtype="<f4")
    if not np.isfinite(field).all() or not np.array_equal(field[0],-field[1]):
        raise ValueError("Finite actual centered F32 field required")
    observed=original.coefficients(field.tolist())
    checks=[]
    for value,actual in zip(w.tolist(),observed):
        q=exact(value);error=abs(actual-q);bound=U32*abs(q)+ETA32
        checks.append(dict(raw=str(q),stored=str(actual),error=str(error),
                           bound=str(bound),passed=error<=bound))
    return field,dict(coordinates=checks,
        all_quantization_bounds_pass=all(x["passed"] for x in checks),
        warnings=[dict(category=type(m.message).__name__,message=str(m.message))
                  for m in messages],
        rounding_assumption="IEEE binary32 RN ties-to-even with gradual underflow; every actual local error is independently checked")

def inspect_exact_proposal(model,decision):
    if np.shape(decision)!=(VARIABLES,) or not np.isfinite(decision).all():
        raise ValueError("All 73 finite original decision values required")
    x=[exact(v) for v in np.asarray(decision).tolist()]
    residuals=[sum((a*b for a,b in zip(row,x)),F(0))-rhs
               for row,rhs in zip(model["a_exact"],model["b_exact"])]
    bad_bounds=[]
    for j,(value,(lo,hi)) in enumerate(zip(x,model["bounds"])):
        if (lo is not None and value<F(lo)) or (hi is not None and value>F(hi)):
            bad_bounds.append(j)
    return dict(exact_inequalities=INEQUALITIES,
        positive_residual_count=sum(v>0 for v in residuals),
        maximum_positive_residual=str(max(F(0),max(residuals))),
        bound_violations=bad_bounds,
        exact_robust_lp_point_feasible=not bad_bounds and all(v<=0 for v in residuals),
        raw_sigma=str(x[72]),residuals=[str(v) for v in residuals],
        acceptance_note="Diagnostic only: actual F32 still must independently pass all original norm, margin and consumer enclosure gates")

def preflight_controls():
    # Executed only inside a separately authorized future invocation.
    values=[0.,1.+2.**-24,1.+3.*2.**-24,-(1.+2.**-24),
            2.**-149,3.*2.**-149,float(2*MAX32)]
    w=np.zeros(WIDTH,dtype="<f8");w[:len(values)]=values
    field,check=centered_field(w)
    expected=[F(0),F(1),F(1)+F(1,2**22),-F(1),
              F(0),F(4,2**149),2*MAX32]
    if original.coefficients(field.tolist())[:len(values)]!=expected or not check["all_quantization_bounds_pass"]:
        raise ValueError("Actual F32 tie, subnormal or endpoint control")
    over=np.zeros(WIDTH,dtype="<f8")
    over[0]=math.nextafter(float(2*MAX32),math.inf)
    try:
        centered_field(over)
    except ValueError:
        pass
    else:
        raise ValueError("F32 overflow domain must refuse before casting")
    w=np.zeros(WIDTH,dtype="<f8")
    w[0]=1.+2.**-24;w[1]=-1.-3.*2.**-24
    field,check=centered_field(w);raw=list(map(exact,w.tolist()))
    stored=original.coefficients(field.tolist())
    row=[F(1,3),F(-2,5)]+[F(0)]*22
    error=abs(sum((h*(a-b) for h,a,b in zip(row,stored,raw)),F(0)))
    bound=U32*sum((abs(h*v) for h,v in zip(row,raw)),F(0))+ETA32*sum(map(abs,row))
    norm=sum(map(abs,stored))
    norm_upper=(1+U32)*sum(map(abs,raw))+WIDTH*ETA32
    if error>bound or norm>norm_upper or not check["all_quantization_bounds_pass"]:
        raise ValueError("Quantized score and norm upper-bound control")
    return dict(controls=3,solver_calls=0,model_calls=0,
        names=["actual_f32_ties_subnormals_finite_endpoint",
               "overflow_refused_before_f32_cast",
               "quantized_score_and_norm_upper_bounds"])
