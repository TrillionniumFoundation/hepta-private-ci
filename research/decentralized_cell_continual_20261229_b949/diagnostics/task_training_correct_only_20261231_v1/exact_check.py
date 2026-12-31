"""Exact finite-row contracts and a bounded nonnegative dual certificate."""
from fractions import Fraction as F
import math

ZERO=F(0)
MARGIN=F(1,10000)
BUDGET=F(4)

def q(value):
    if type(value) not in (float,int) or isinstance(value,bool) or not math.isfinite(value):
        raise ValueError("Finite real input word required")
    return F(value)

def coefficients(field):
    if len(field)!=2 or any(len(row)!=24 for row in field):
        raise ValueError("Two-by-24 field required")
    a,b=([q(x) for x in row] for row in field)
    if any(x!=-y for x,y in zip(a,b)):
        raise ValueError("Centered field required")
    return [y-x for x,y in zip(a,b)]

def rows(h,scale,prior,signs):
    """C delta >= t, delta_j=S_j*(w_j-w0_j); H/S is an exact ratio."""
    if len(scale)!=24 or len(h)!=len(signs):
        raise ValueError("Exact row shape")
    s=[q(v) for v in scale];old=coefficients(prior)
    if any(v<=0 for v in s):
        raise ValueError("Positive stored scales required")
    c=[];t=[]
    for values,sign in zip(h,signs):
        if type(sign) is not int or sign not in (-1,1) or len(values)!=24:
            raise ValueError("Named finite binary halfspace required")
        x=[q(v) for v in values]
        if any(abs(v)>1+F(1,10**10) for v in x):
            raise ValueError("Original bounded features required")
        c.append([sign*v/sj for v,sj in zip(x,s)])
        t.append(MARGIN-sign*sum((v*w for v,w in zip(x,old)),ZERO))
    return c,t

def dual_certificate(c,t,proposal):
    """Any nonnegative weights give t.lambda <= ||C^T lambda||inf ||delta||1.

    Float solver marginals are proposals only. No stationarity assumption,
    tolerance, clipping, extra solver call or claimed exact optimizer is used.
    """
    if len(c)!=len(t) or len(proposal)!=len(t) or not c:
        raise ValueError("Complete dual domain required")
    weights=[q(v) for v in proposal]
    if any(v<0 for v in weights):
        return dict(status="rejected_negative_dual",proved_budget_infeasible=False)
    columns=[sum((weight*row[j] for weight,row in zip(weights,c)),ZERO) for j in range(24)]
    rhs=sum((weight*value for weight,value in zip(weights,t)),ZERO)
    support=max(map(abs,columns))
    gap=rhs-BUDGET*support
    return dict(status="exact_combination_checked",
        weights=[str(v) for v in weights],column_sums=[str(v) for v in columns],
        weighted_rhs=str(rhs),support_infinity=str(support),
        budget=str(BUDGET),contradiction_gap=str(gap),
        nonnegative_weights=True,
        lower_bound_l1=str(rhs/support) if support and rhs>0 else None,
        exact_unbounded_halfspaces_infeasible=bool(support==0 and rhs>0),
        proved_budget_infeasible=bool(gap>0),
        scope="Only the frozen 332 halfspaces, exact stored H/prior/RMS and L1<=4.")

def candidate_certificate(field,prior,h,scale,signs,row_ids,actual_scores):
    if len(scale)!=24 or any(len(v)!=332 for v in (h,signs,row_ids,actual_scores)):
        raise ValueError("All exact domains must have their complete fixed lengths")
    w=coefficients(field);old=coefficients(prior)
    metric=sum((abs(q(s)*(a-b)) for s,a,b in zip(scale,w,old)),ZERO)
    unit=F(1,2**53);gamma=51*unit/(1-51*unit);tiny=F(100,2**1074)
    components=[[q(v) for v in row] for row in field]
    evidence=[];okay=True
    for values,sign,identity,actual in zip(h,signs,row_ids,actual_scores):
        x=[q(v) for v in values]
        exact=sum((a*b for a,b in zip(x,w)),ZERO)
        magnitude=sum((abs(x[j]*components[k][j]) for j in range(24) for k in (0,1)),ZERO)
        error=gamma*magnitude+tiny
        lower=sign*exact-error
        enclosed=abs(q(actual)-exact)<=error
        passed=lower>=MARGIN and enclosed
        okay=okay and passed
        evidence.append(dict(row_id=int(identity),sign=sign,exact_score=str(exact),
            evaluation_error_bound=str(error),certified_signed_lower=str(lower),
            margin_pass=bool(lower>=MARGIN),actual_score_inside_bound=enclosed))
    if len(evidence)!=len(h) or len(h)!=332:
        raise ValueError("All 332 frozen halfspaces must be checked")
    return dict(stored_metric=str(metric),budget=str(BUDGET),metric_pass=metric<=BUDGET,
        all_margin_rows_pass=okay,rows=evidence,
        accepted=bool(metric<=BUDGET and okay),
        arithmetic="Stored F64 H and F32 weights; binary64 nearest dot/subtraction, no overflow, gradual underflow. No feature-generation enclosure.")

def check_controls():
    """Three hand-exact algebra controls, zero solver/model calls."""
    zero=[F(0)]*23
    a=dual_certificate([[F(1)]+zero],[F(5)],[1.0])
    if not a["proved_budget_infeasible"] or a["lower_bound_l1"]!="5":
        raise ValueError("Bounded dual positive control")
    b=dual_certificate([[F(1)]+zero,[-F(1)]+zero],[F(1),F(1)],[1.0,1.0])
    if not b["exact_unbounded_halfspaces_infeasible"]:
        raise ValueError("Exact zero-column contradiction")
    c=dual_certificate([[F(1)]+zero],[F(2)],[1.0])
    if c["proved_budget_infeasible"]:
        raise ValueError("Feasible bound must not be rejected")
    return dict(exact_controls=3,solver_calls=0,model_calls=0)
