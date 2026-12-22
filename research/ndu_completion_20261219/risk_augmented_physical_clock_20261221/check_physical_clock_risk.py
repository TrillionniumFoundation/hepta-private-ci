"""Exact finite qualification; no diffusion simulation or global HJB claim."""
import json
import sys
from fractions import Fraction as F
from itertools import product
ROWS = []
CURRENT = None
def begin(name, kind="positive", **values):
    global CURRENT
    CURRENT = dict(name=name, kind=kind, values=values, checks=[], passed=False)
    ROWS.append(CURRENT)
def check(condition, name):
    CURRENT["checks"].append(dict(name=name, passed=bool(condition)))
    if not condition: raise AssertionError(name)
def dot(x, y):
    return sum((a*b for a, b in zip(x, y)), F(0))
def witness(p, h, z, m):
    if len(p) != len(h) or not p or sum(p) != 1 or any(v <= 0 for v in p):
        raise ValueError("probability_domain")
    if m < 0 or not 0 <= z <= m or any(not 0 <= v <= m for v in h):
        raise ValueError("loss_budget_domain")
    mean = dot(p, h)
    if z < mean:
        raise ValueError("infeasible")
    k = F(0) if mean == m else (z-mean)/(m-mean)
    return k, tuple(v+k*(m-v) for v in h)
def node(p, r, prefix):
    ids = [i for i,path in enumerate(("LL","LR","RL","RR")) if path.startswith(prefix)]
    mass = sum((p[i] for i in ids), F(0))
    return mass, sum((p[i]*r[i] for i in ids),F(0))/mass
def optimum(a, d):
    if a >= 0:
        raise ValueError("unsupported_curvature")
    return tuple(-v/a for v in d)
def quadratic(nu, a, d):
    return dot(d, nu)+a*dot(nu, nu)/2
def jet(rho, vr, vrr, vx, vxr, sigma):
    a = vrr-rho*vr*vr
    d = tuple(sum((sigma[k][i]*(vxr[k]-rho*vr*vx[k])
                   for k in range(len(vx))), F(0)) for i in range(len(sigma[0])))
    return a, d
def rejected(call, expected):
    try:
        call()
    except ValueError as error:
        check(str(error) == expected, "explicit_rejection")
    else:
        check(False, "missing_rejection")
def run():
    p = (F(1,8), F(3,8), F(1,4), F(1,4))
    h = (F(0), F(1,4), F(1), F(3,4))
    valid = (("slack",h,F(3,4),F(1)), ("zero_slack",h,dot(p,h),F(1)),
             ("maximum",h,F(1),F(1)), ("saturated",(F(1),)*4,F(1),F(1)),
             ("zero_bound",(F(0),)*4,F(0),F(0)))
    for name, losses, z, m in valid:
        k, r = witness(p, losses, z, m)
        nodes = {prefix:node(p,r,prefix) for prefix in ("","L","R","LL","LR","RL","RR")}
        begin(name, p=p, h=losses, z=z, M=m, kappa=k, R=r, nodes=nodes)
        check(sum(p) == 1, "physical_probability")
        check(0 <= k <= 1, "kappa_bounds")
        check(dot(p,r) == z, "terminal_mean")
        check(all(x <= y <= m for x,y in zip(losses,r)), "terminal_domination_bounds")
        check(nodes[""][1] == z, "root_budget")
        for prefix in ("", "L", "R"):
            mass, value = nodes[prefix]
            rhs = sum((nodes[prefix+c][0]*nodes[prefix+c][1] for c in "LR"), F(0))/mass
            check(rhs == value, "martingale_"+(prefix or "root"))
        CURRENT["passed"] = True
    for name, losses, z, reason in (
        ("too_small",h,dot(p,h)-F(1,32),"infeasible"),
        ("negative_budget",h,F(-1,16),"loss_budget_domain"),
        ("above_bound",h,F(17,16),"loss_budget_domain"),
        ("saturated_infeasible",(F(1),)*4,F(3,4),"infeasible")):
        begin(name, "negative", p=p, h=losses, z=z, M=F(1))
        rejected(lambda: witness(p,losses,z,F(1)), reason)
        CURRENT["passed"] = True
    begin("revealed_initial_D","negative",p=(F(1,2),)*2,H=(F(0),F(1)),z=F(1,2),F0="D known")
    check(dot((F(1,2),)*2,(F(0),F(1))) == F(1,2), "unconditional_mean_passes")
    check(F(1) > F(1,2), "D_one_conditional_mean_exceeds_budget")
    rejected(lambda: witness((F(1),),(F(1),),F(1,2),F(1)), "infeasible")
    CURRENT["passed"] = True
    p2,x,r,children = (F(1,2),)*2,F(1,2),F(1,2),(F(1,4),F(3,4))
    constant = (r,r)
    begin("nonzero_viability_boundary","negative",x=x,r=r,p=p2,H=children,Rzero=constant,Rmatch=children)
    check(dot(p2,children) == x and r == x, "boundary_r_equals_m_x")
    check(dot(p2,constant) == r, "zero_nu_mean_alone_passes")
    check(any(v<h for v,h in zip(constant,children)), "zero_nu_violates_domination")
    check(dot(p2,children) == r, "matching_R_martingale")
    check(all(v>=h and v-r == h-x for v,h in zip(children,children)), "matching_R_dominates_and_tracks_X")
    CURRENT["passed"] = True
    jets = ((F(1),F(1,2),F(-3,4),(F(1),F(-1,2)),(F(3,2),F(1,4)),((F(1),F(0)),(F(0),F(2)))),
            (F(2),F(-1,3),F(-7,9),(F(2),F(1)),(F(0),F(1,3)),((F(1),F(1,2)),(F(0),F(2)))))
    for index, values in enumerate(jets):
        a,d = jet(*values)
        star = optimum(a,d)
        begin("completion_"+str(index), jet=values, A=a, d=d, nu_star=star)
        check(all(a*x+y == 0 for x,y in zip(star,d)), "stationarity")
        check(quadratic(star,a,d) >= quadratic((F(0),F(0)),a,d), "unconstrained_zero_nu_subset")
        for nu in product((F(-2),F(0),F(1,2),F(2)), repeat=2):
            delta = tuple(x-y for x,y in zip(nu,star))
            gap = quadratic(star,a,d)-quadratic(nu,a,d)
            check(gap == -a*dot(delta,delta)/2 and gap >= 0, "completion_"+str(nu))
        CURRENT["passed"] = True
    a,d = jet(*jets[0])
    rho,vr,vrr,vx,vxr,sigma = jets[0]
    unpenalized_d = tuple(sum((sigma[k][i]*vxr[k] for k in range(2)),F(0)) for i in range(2))
    no_mixed = tuple(-rho*vr*sum((sigma[k][i]*vx[k] for k in range(2)),F(0)) for i in range(2))
    for name, wrong in (("omit_Vxr_cross",optimum(a,no_mixed)), ("omit_utility_nuVr",optimum(vrr,unpenalized_d))):
        gap = quadratic(optimum(a,d),a,d)-quadratic(wrong,a,d)
        begin(name,"negative",A=a,d=d,wrong_nu=wrong,true_loss=gap)
        check(gap > 0, "strictly_wrong_optimum")
        CURRENT["passed"] = True
    for name,a,d in (("zero_curvature_nonzero_d",F(0),(F(1),F(0))),
                      ("positive_curvature",F(1),(F(0),F(0))),
                      ("flat_nonunique",F(0),(F(0),F(0)))):
        begin(name,"negative",A=a,d=d)
        rejected(lambda: optimum(a,d), "unsupported_curvature")
        check(quadratic((F(1),F(0)),a,d) >= quadratic((F(0),F(0)),a,d), "boundary_witness")
        CURRENT["passed"] = True
    # Affine flow/drift/cost, independent clocks, and no additional viability constraints.
    for name,base in (("clock_positive",(F(-1,4),F(-1,2))),
                       ("clock_idle",(F(-2),F(-3))), ("clock_tie",(F(1,2),F(-1)))):
        a,e,u = F(-1),(F(1),F(2)),F(1)
        beta = tuple(b-v*v/(2*a) for b,v in zip(base,e))
        corners = ((F(0),F(0)),(u,F(0)),(F(0),u))
        bound = u*max(F(0),*beta)
        begin(name,A=a,e=e,base=base,beta=beta,U=u,corners=corners,grid=[])
        check(max(dot(beta,v) for v in corners) == bound, "simplex_corner_bound")
        for roots in product((F(i,4) for i in range(5)),repeat=2):
            allocation = tuple(v*v for v in roots)
            if sum(allocation) > u:
                continue
            d = tuple(x*y for x,y in zip(roots,e))
            value = dot(base,allocation)+quadratic(optimum(a,d),a,d)
            CURRENT["values"]["grid"].append(dict(a=allocation,sqrt_a=roots,H=value))
            check(value == dot(beta,allocation) and value <= bound, "eliminated_clock")
        CURRENT["passed"] = True
    begin("charged_STOP_zero_slack","negative",loss="hinge(cost-tau)",tau=F(0),fee=F(1,4),z=F(0),M=F(1))
    check(dot(p,witness(p,(F(0),)*4,F(0),F(1))[1]) == 0, "free_terminal_feasible")
    rejected(lambda: witness(p,(F(1,4),)*4,F(0),F(1)), "infeasible")
    CURRENT["passed"] = True
def encode(value):
    if isinstance(value,F): return str(value.numerator)+"/"+str(value.denominator)
    if isinstance(value,dict): return {str(k):encode(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)): return [encode(v) for v in value]
    return value
if __name__ == "__main__":
    error = None
    try:
        if sys.version_info[:3] != (3,14,4): raise RuntimeError("python_version")
        run()
        if any(not row["passed"] for row in ROWS): raise AssertionError("unclosed_case")
    except Exception as caught:
        error = dict(type=type(caught).__name__,message=str(caught))
    result = dict(schema="hepta.physical-clock-risk.fraction-qualification.v1",passed=error is None,
                  cases=len(ROWS),checks=sum(len(row["checks"]) for row in ROWS),records=ROWS,error=error,
                  negative_cases=[row["name"] for row in ROWS if row["kind"]=="negative"],
                  validation="Finite exact identities only; no Brownian simulation, PDE solution, or global optimality.")
    print(json.dumps(encode(result),sort_keys=True,separators=(",",":")))
    sys.exit(0 if error is None else 1)
