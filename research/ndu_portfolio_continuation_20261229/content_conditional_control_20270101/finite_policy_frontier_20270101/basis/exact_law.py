"""Exact finite-law moments from admitted binary64 input words."""
from dataclasses import dataclass, asdict
from fractions import Fraction as F
import math


@dataclass(frozen=True)
class Profile:
    h: float
    rho: float
    lam: float
    beta: float
    c: float


@dataclass(frozen=True)
class Direction:
    h: float = 0.0
    rho: float = 0.0
    lam: float = 0.0
    beta: float = 0.0
    c: float = 0.0


@dataclass
class Work:
    root_attempts: int = 0
    accepted_roots: int = 0
    rejected_roots: int = 0
    proposal_residual_evaluations: int = 0
    proposal_log_evaluations: int = 0
    proposal_exp_evaluations: int = 0
    proposal_tail_approximations: int = 0
    proposal_near_zero_approximations: int = 0
    guard_h_evaluations: int = 0
    guard_jvp_evaluations: int = 0
    proposal_iterations: int = 0
    rational_word_conversions: int = 0
    exact_moment_atoms: int = 0
    exp_endpoint_evaluations: int = 0
    log_endpoint_evaluations: int = 0
    sqrt_endpoint_evaluations: int = 0
    exp_tail_enclosures: int = 0
    root_seconds: float = 0.0
    call_seconds: float = 0.0


def number(x, name):
    if type(x) not in (int, float):
        raise ValueError(name+": finite Python int/float, excluding bool")
    try:
        result = float(x)
    except (ValueError, OverflowError) as error:
        raise ValueError(name+": representable finite input word") from error
    if not math.isfinite(result):
        raise ValueError(name+": finite input word")
    return result


def word(x, name, work):
    value = number(x, name)
    work.rational_word_conversions += 1
    return F.from_float(value)


def vector(xs, name, work, size=None, limit=128):
    if type(xs) not in (tuple, list) or not 1 <= len(xs) <= limit:
        raise ValueError(name+": one to "+str(limit)+" ordered entries")
    if size is not None and len(xs) != size:
        raise ValueError(name+": matching shape")
    return tuple(word(x, name, work) for x in xs)


def parameters(profile, direction, work):
    if type(work) is not Work:
        raise ValueError("explicit v2 Work required")
    if type(profile) is not Profile or type(direction) is not Direction:
        raise ValueError("nominal v2 Profile and Direction")
    p = {k:word(v, k, work) for k,v in asdict(profile).items()}
    d = {k:word(v, "d"+k, work) for k,v in asdict(direction).items()}
    if not (p["h"]>0 and p["rho"]>=p["lam"]>=0 and p["beta"]>=0 and p["c"]>=0):
        raise ValueError("h>0, rho>=lambda>=0, beta>=0 and c>=0")
    return p,d


def moments(y, dy, weights, dw, work):
    if max(y)>0 or min(weights)<0:
        raise ValueError("nonpositive net atoms and nonnegative weights")
    total, dtotal = sum(weights, F(0)), sum(dw, F(0))
    if total<=0:
        raise ValueError("positive probability mass")
    probabilities = tuple(w/total for w in weights)
    dp = tuple((dx*total-w*dtotal)/(total*total) for w,dx in zip(weights,dw))
    mean = sum((p*x for p,x in zip(probabilities,y)), F(0))
    second = sum((p*x*x for p,x in zip(probabilities,y)), F(0))
    dmean = sum((p*dx+q*x for p,q,x,dx in zip(probabilities,dp,y,dy)), F(0))
    dsecond = sum((q*x*x+2*p*x*dx for p,q,x,dx in zip(probabilities,dp,y,dy)), F(0))
    variance, dvariance = second-mean*mean, dsecond-2*mean*dmean
    if variance<0 or sum(probabilities,F(0))!=1 or sum(dp,F(0))!=0:
        raise ArithmeticError("exact moment invariant")
    work.exact_moment_atoms += len(y)
    return {"mean":mean,"variance":variance,"mean_jvp":dmean,"variance_jvp":dvariance,
        "probabilities":probabilities,"probability_jvp":dp,"input_weight_sum":total,
        "input_weight_tangent_sum":dtotal,"atoms":y,"atom_direction":dy}



def finite_inputs(profile, direction, atoms, atom_direction, weights, weight_direction, work):
    p,d = parameters(profile,direction,work)
    y = vector(atoms,"atoms",work)
    dy = vector(atom_direction,"atom_direction",work,len(y))
    w = vector(weights,"weights",work,len(y))
    dw = vector(weight_direction,"weight_direction",work,len(y))
    return p,d,moments(y,dy,w,dw,work)


def euler_inputs(profile,direction,values,value_direction,source,destinations,
                 rates,rate_direction,fees,fee_direction,work):
    p,d = parameters(profile,direction,work)
    values = vector(values,"values",work)
    dv = vector(value_direction,"value_direction",work,len(values))
    q = vector(rates,"rates",work,limit=127)
    dq = vector(rate_direction,"rate_direction",work,len(q),limit=127)
    fee = vector(fees,"fees",work,len(q),limit=127)
    dfee = vector(fee_direction,"fee_direction",work,len(q),limit=127)
    if type(source) is not int or not 0<=source<len(values):
        raise ValueError("source state")
    if type(destinations) not in (list,tuple) or len(destinations)!=len(q):
        raise ValueError("ordered destinations for every mark")
    if any(type(j) is not int or not 0<=j<len(values) for j in destinations):
        raise ValueError("destination state")
    if min(q)<0 or min(fee)<0 or max(values)>0:
        raise ValueError("nonnegative rate/fee and nonpositive continuation")
    h,dh = p["h"],d["h"]
    event = tuple(h*x for x in q)
    devent = tuple(dh*x+h*dx for x,dx in zip(q,dq))
    mass = sum(event,F(0))
    if mass>1:
        raise ValueError("exact Euler h*sum(q)<=1")
    weights = (1-mass,*event)
    dw = (-sum(devent,F(0)),*devent)
    y = (values[source],*(values[j]-k for j,k in zip(destinations,fee)))
    dy = (dv[source],*(dv[j]-dk for j,dk in zip(destinations,dfee)))
    return p,d,moments(y,dy,weights,dw,work)


def fraction_json(x):
    return {"numerator":str(x.numerator),"denominator":str(x.denominator)}


def float_or_none(x):
    try:
        value=float(x)
    except OverflowError:
        return None
    return value if math.isfinite(value) else None


def diagnostic_json(law):
    probabilities = [float_or_none(x) for x in law["probabilities"]]
    dp = [float_or_none(x) for x in law["probability_jvp"]]
    names = ("mean","variance","mean_jvp","variance_jvp","input_weight_sum","input_weight_tangent_sum")
    numeric = {k:float_or_none(law[k]) for k in names}
    try:
        tangent_sum = None if any(x is None for x in dp) else math.fsum(dp)
    except (ValueError, OverflowError):
        tangent_sum = None
    return {**numeric,
        "exact_moments":{k:fraction_json(law[k]) for k in names},
        "probabilities":probabilities,"probability_jvp":dp,
        "normalized_weight_sum":math.fsum(probabilities),
        "normalized_weight_tangent_sum":tangent_sum,
        "diagnostic_probability_underflow_indices":[i for i,(x,q) in enumerate(zip(probabilities,law["probabilities"])) if x==0 and q>0],
        "diagnostic_moment_underflow_fields":[k for k,v in numeric.items() if v==0 and law[k]!=0],
        "diagnostic_moment_unrepresentable_fields":[k for k,v in numeric.items() if v is None],
        "diagnostics_are_not_computation_inputs":True}
