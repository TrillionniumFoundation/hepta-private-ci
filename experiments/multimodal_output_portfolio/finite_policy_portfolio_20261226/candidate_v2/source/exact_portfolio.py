"""Exact allocation of a fully priced fixed menu; no model or exp evaluator."""
from dataclasses import dataclass
from fractions import Fraction as F
MAX_ROUTES, MAX_INPUT_BITS = 512, 1024

@dataclass(frozen=True)
class Route:
    name: str
    ndu_loss: F
    external_moment: F

def _positive(value, label):
    if type(value) is not F or value <= 0:
        raise ValueError(label+" requires a positive exact Fraction")
    if max(value.numerator.bit_length(),value.denominator.bit_length())>MAX_INPUT_BITS:
        raise ValueError(label+" exceeds the input-word bound")

def admit(routes, ceiling):
    if type(routes) is not tuple or not 1<=len(routes)<=MAX_ROUTES:
        raise ValueError("Complete bounded tuple of fixed routes required")
    names=set()
    for r in routes:
        if type(r) is not Route or type(r.name) is not str or not r.name or r.name in names:
            raise ValueError("Distinct explicitly named routes required")
        names.add(r.name)
        _positive(r.ndu_loss,"NDU exponential loss")
        _positive(r.external_moment,"External exponential moment")
    _positive(ceiling,"External moment ceiling")

def _dual(routes, ceiling, weights, loss, moment):
    support=[i for i,w in enumerate(weights) if w]
    if len(support)==2:
        i,j=support
        price=(routes[j].ndu_loss-routes[i].ndu_loss)/(routes[i].external_moment-routes[j].external_moment)
    elif moment<ceiling:
        price=F()
    else:
        i=support[0];low,high=F(),None
        for r in routes:
            delta=r.external_moment-ceiling;rhs=routes[i].ndu_loss-r.ndu_loss
            if delta>0:low=max(low,rhs/delta)
            elif delta<0:
                bound=rhs/delta;high=bound if high is None else min(high,bound)
            elif rhs>0:raise ArithmeticError("No dual price for selected vertex")
        if high is not None and low>high:raise ArithmeticError("Empty dual price interval")
        price=low
    intercept=min(r.ndu_loss+price*r.external_moment for r in routes)
    slacks=tuple(r.ndu_loss+price*r.external_moment-intercept for r in routes)
    return {"price":price,"intercept":intercept,"slacks":slacks,
            "dual_value":intercept-price*ceiling,"duality_gap":loss-intercept+price*ceiling}

def solve(routes, ceiling):
    """Every vertex of a simplex cut by one moment halfspace."""
    admit(routes,ceiling)
    if min(r.external_moment for r in routes)>ceiling:
        return {"feasible":False,"minimum_external_moment":min(r.external_moment for r in routes),
                "ceiling":ceiling,"scope":"declared fixed finite menu only"}
    best=None;vertices=0;n=len(routes)
    def consider(loss,support,alpha,moment):
        nonlocal best,vertices
        vertices+=1
        row=(loss,support,alpha,moment)
        if best is None or row[:2]<best[:2]:best=row
    for i,r in enumerate(routes):
        if r.external_moment<=ceiling:
            consider(r.ndu_loss,(i,),F(1),r.external_moment)
    for i in range(n):
        for j in range(i+1,n):
            a,b=routes[i].external_moment,routes[j].external_moment
            if not min(a,b)<ceiling<max(a,b):continue
            alpha=(ceiling-b)/(a-b)
            loss=alpha*routes[i].ndu_loss+(1-alpha)*routes[j].ndu_loss
            consider(loss,(i,j),alpha,ceiling)
    loss,support,alpha,moment=best
    weights=tuple(alpha if k==support[0] else 1-alpha if len(support)==2 and k==support[1] else F()
                  for k in range(n))
    result={"feasible":True,"weights":weights,"ndu_loss":loss,"external_moment":moment,
            "ceiling":ceiling,"support":support,"enumerated_vertices":vertices,
            "dual":_dual(routes,ceiling,weights,loss,moment),
            "scope":"declared fixed finite menu only"}
    verify(routes,ceiling,result)
    return result

def verify(routes, ceiling, result):
    """Primal/dual equalities without repeating the optimization."""
    admit(routes,ceiling)
    if type(result) is not dict:
        raise ValueError("Explicit result mapping required")
    if result.get("feasible") is False:
        minimum=min(r.external_moment for r in routes)
        if minimum<=ceiling or result["minimum_external_moment"]!=minimum or result["ceiling"]!=ceiling:
            raise ValueError("False finite-menu infeasibility statement")
        return True
    if result.get("feasible") is not True:
        raise ValueError("Feasible certificate requires explicit True status")
    w=result["weights"]
    if (type(w) is not tuple or len(w)!=len(routes)
            or any(type(x) is not F or x<0 for x in w) or sum(w,F())!=1):
        raise ValueError("Nonnegative normalized exact weights required")
    loss=sum((x*r.ndu_loss for x,r in zip(w,routes)),F())
    moment=sum((x*r.external_moment for x,r in zip(w,routes)),F())
    d=result["dual"];price,intercept=d["price"],d["intercept"]
    if type(price) is not F or type(intercept) is not F or price<0:
        raise ValueError("Nonnegative exact dual price required")
    slacks=tuple(r.ndu_loss+price*r.external_moment-intercept for r in routes)
    if (moment>ceiling or any(x<0 for x in slacks)
            or any(x*y!=0 for x,y in zip(w,slacks))
            or price*(ceiling-moment)!=0 or loss!=intercept-price*ceiling
            or result["ndu_loss"]!=loss or result["external_moment"]!=moment
            or result["ceiling"]!=ceiling
            or tuple(i for i,x in enumerate(w) if x)!=tuple(result["support"])
            or len(result["support"])>2 or d["slacks"]!=slacks
            or d["dual_value"]!=loss or d["duality_gap"]!=0):
        raise ValueError("Exact fixed-menu primal/dual verification failed")
    return True

def recursive_plan_catalog():
    """19 relaxed zero-floor depth-two plans after deleting unreachable choices.

    (0,) emits. (a,b_minus,b_plus) selects root a in {1,2}, then
    b in {0,1,2} after that innovation. Depth two emits.
    The caller must still enforce its observed-state collision contract.
    """
    return ((0,),)+tuple((a,b,c) for a in (1,2) for b in (0,1,2) for c in (0,1,2))


def floor_corner_catalog():
    """243 floor-corner tables; all five internal histories remain reachable.

    Order: root, (A,-), (A,+), (B,-), (B,+). A label j denotes
    pi=1/16+(13/16)*one_hot(j), not a deterministic selected action.
    Shared-feature/Markov collision restrictions remain the caller's duty.
    """
    from itertools import product
    return tuple(product(range(3), repeat=5))
