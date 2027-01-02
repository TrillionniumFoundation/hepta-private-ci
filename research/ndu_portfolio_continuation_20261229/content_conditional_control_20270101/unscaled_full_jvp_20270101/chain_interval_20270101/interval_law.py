"""Exact Euler marks and pairwise moments for interval-valued child states."""
from dataclasses import dataclass, asdict
from fractions import Fraction as F
import time

from exact_law import Profile, Direction, word, vector, fraction_json
from directed_decimal import I, Z, ZERO, FLOOR, CEILING


@dataclass
class ChainWork:
    law_attempts: int = 0
    law_completed: int = 0
    law_admission_rejections: int = 0
    law_numeric_failures: int = 0
    law_interruptions: int = 0
    node_enclosure_attempts: int = 0
    accepted_node_enclosures: int = 0
    rejected_node_enclosures: int = 0
    interrupted_node_enclosures: int = 0
    rational_word_conversions: int = 0
    child_interval_checks: int = 0
    pair_terms: int = 0
    same_child_cancellations: int = 0
    zero_probability_pair_visits: int = 0
    square_enclosures: int = 0
    guard_h_evaluations: int = 0
    guard_jvp_evaluations: int = 0
    exp_endpoint_evaluations: int = 0
    log_endpoint_evaluations: int = 0
    sqrt_endpoint_evaluations: int = 0
    exp_tail_enclosures: int = 0
    law_seconds: float = 0.0
    node_seconds: float = 0.0
    node_call_seconds: float = 0.0


def parameters(profile,direction,work):
    if type(profile) is not Profile or type(direction) is not Direction:
        raise ValueError("nominal frozen Profile and Direction")
    p={k:word(v,k,work) for k,v in asdict(profile).items()}
    d={k:word(v,"d"+k,work) for k,v in asdict(direction).items()}
    if not (p["h"]>0 and p["rho"]>=p["lam"]>=0 and p["beta"]>=0 and p["c"]>=0):
        raise ValueError("h>0, rho>=lambda>=0, beta,c>=0")
    return p,d


def boxes(values,name,work,size=None,nonpositive=False):
    if type(values) not in (list,tuple) or not 1<=len(values)<=128:
        raise ValueError(name+": one to 128 intervals")
    if size is not None and len(values)!=size:
        raise ValueError(name+": matching shape")
    for value in values:
        if type(value) is not I:
            raise ValueError(name+": nominal frozen interval")
        value.__post_init__()
        work.child_interval_checks += 1
        if nonpositive and value.hi>ZERO:
            raise ValueError(name+": nonpositive interval required")
    return tuple(values)


def square(value,work):
    work.square_enclosures += 1
    lower=(ZERO if value.lo<=ZERO<=value.hi else
           min(FLOOR.multiply(value.lo,value.lo),FLOOR.multiply(value.hi,value.hi)))
    upper=max(CEILING.multiply(value.lo,value.lo),CEILING.multiply(value.hi,value.hi))
    return I(lower,upper)


def moments(ids,child_values,child_tangents,p,dp,fees,dfees,work):
    if min(p)<0 or sum(p,F(0))!=1 or sum(dp,F(0))!=0:
        raise ValueError("exact normalized Euler mass and zero mass derivative")
    y=tuple(child_values[j]-I.rational(fee) for j,fee in zip(ids,fees))
    dy=tuple(child_tangents[j]-I.rational(fee) for j,fee in zip(ids,dfees))
    if any(value.hi>ZERO for value in y):
        raise ValueError("all net atoms nonpositive")
    mean=sum((I.rational(q)*v for q,v in zip(p,y)),Z)
    dmean=sum((I.rational(dq)*v+I.rational(q)*dv for q,dq,v,dv in zip(p,dp,y,dy)),Z)
    variance,dvariance=Z,Z
    pairs=[]
    for i in range(len(p)):
        for j in range(i+1,len(p)):
            work.pair_terms += 1
            same=ids[i]==ids[j]
            if same:
                work.same_child_cancellations += 1
                delta=I.rational(fees[j]-fees[i])
                tangent=I.rational(dfees[j]-dfees[i])
            else:
                delta=y[i]-y[j]
                tangent=dy[i]-dy[j]
            if p[i]==0 or p[j]==0:
                work.zero_probability_pair_visits += 1
            squared=square(delta,work)
            weight=p[i]*p[j]
            dweight=dp[i]*p[j]+p[i]*dp[j]
            variance=variance+I.rational(weight)*squared
            dvariance=dvariance+I.rational(dweight)*squared+I.rational(2*weight)*delta*tangent
            pairs.append({"i":i,"j":j,"same_child":same,"weight":fraction_json(weight),
                "weight_jvp":fraction_json(dweight),"delta_value":delta.json(),
                "delta_tangent":tangent.json(),"delta_value_squared":squared.json()})
    if variance.lo<ZERO or mean.hi>ZERO:
        raise ArithmeticError("nonpositive mean and nonnegative pairwise variance invariant")
    return {"mean":mean,"mean_jvp":dmean,"variance":variance,"variance_jvp":dvariance,
        "probabilities":p,"probability_jvp":dp,"destination_ids":ids,"fees":fees,
        "fee_direction":dfees,"net_atoms":y,"net_tangents":dy,"pair_records":pairs}


def euler_law(profile,direction,child_values,child_tangents,source,destinations,
              rates,rate_direction,fees,fee_direction,work):
    if type(work) is not ChainWork:
        raise ValueError("explicit ChainWork")
    work.law_attempts += 1
    started=time.perf_counter()
    try:
        p,d=parameters(profile,direction,work)
        values=boxes(child_values,"child_values",work,nonpositive=True)
        tangents=boxes(child_tangents,"child_tangents",work,len(values))
        if type(source) is not int or not 0<=source<len(values):
            raise ValueError("source state")
        q=vector(rates,"rates",work,limit=127)
        dq=vector(rate_direction,"rate_direction",work,len(q),limit=127)
        fee=vector(fees,"fees",work,len(q),limit=127)
        dfee=vector(fee_direction,"fee_direction",work,len(q),limit=127)
        if type(destinations) not in (list,tuple) or len(destinations)!=len(q):
            raise ValueError("ordered destination per mark")
        if any(type(j) is not int or not 0<=j<len(values) for j in destinations):
            raise ValueError("destination state")
        if min(q)<0 or min(fee)<0:
            raise ValueError("nonnegative rates and fees")
        event=tuple(p["h"]*x for x in q)
        devent=tuple(d["h"]*x+p["h"]*dx for x,dx in zip(q,dq))
        total=sum(event,F(0))
        if total>1:
            raise ValueError("exact Euler h*sum(q)<=1")
        probabilities=(1-total,*event)
        dp=(-sum(devent,F(0)),*devent)
        law=moments((source,*destinations),values,tangents,probabilities,dp,
            (F(0),*fee),(F(0),*dfee),work)
        work.law_completed += 1
        return p,d,law
    except ValueError:
        work.law_admission_rejections += 1
        raise
    except ArithmeticError:
        work.law_numeric_failures += 1
        raise
    except BaseException:
        work.law_interruptions += 1
        raise
    finally:
        work.law_seconds += time.perf_counter()-started


def law_record(law):
    return {**{k:law[k].json() for k in ("mean","mean_jvp","variance","variance_jvp")},
        "probabilities":[fraction_json(x) for x in law["probabilities"]],
        "probability_jvp":[fraction_json(x) for x in law["probability_jvp"]],
        "destination_ids":list(law["destination_ids"]),
        "fees":[fraction_json(x) for x in law["fees"]],
        "fee_direction":[fraction_json(x) for x in law["fee_direction"]],
        "net_atoms":[x.json() for x in law["net_atoms"]],
        "net_tangents":[x.json() for x in law["net_tangents"]],
        "pair_records":law["pair_records"]}
