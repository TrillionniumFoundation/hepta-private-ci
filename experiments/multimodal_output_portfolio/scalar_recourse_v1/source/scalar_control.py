"""Direct control for the fixed symmetric two-date HCSN-NDU model.
The real-arithmetic result is in THEORY_ZH.md; F64 diagnostics are not intervals.
"""
from dataclasses import asdict, dataclass
import math
import sys

@dataclass(frozen=True)
class Profile:
    budget: float = 1.0
    deadline_probability: float = .35
    dt: float = .5
    discount: float = .4
    utility_curvature: float = .15
    risk_weight: float = .3
    service_cost: float = .15

    def __post_init__(self):
        if any(isinstance(v, bool) or not isinstance(v, (int, float))
               or not math.isfinite(v) for v in asdict(self).values()):
            raise ValueError("finite numeric profile required")
        if not .25 <= self.budget <= 2 or not 1e-6 <= self.dt <= 2:
            raise ValueError("budget/duration outside fixed family")
        if not 0 < self.deadline_probability < 1 or not 0 <= self.service_cost <= 1:
            raise ValueError("interior deadline and price in [0,1] required")
        if not self.discount > self.utility_curvature >= 0 or self.risk_weight < 0:
            raise ValueError("discount > curvature >= 0 and risk >= 0 required")
        d = self.deadline_probability
        factor = self.risk_weight*math.sqrt(self.dt)*math.sqrt(3+4*max((1-d)/d,d/(1-d)))
        if not math.isfinite(factor) or 1-factor <= 64*sys.float_info.epsilon:
            raise ValueError("complete-innovation monotonicity gate")
        if not all(math.isfinite(v) for v in (self.h_linear,self.h_curvature)) or not self.h_linear > self.h_curvature:
            raise ValueError("implicit coefficients not representable")

    @property
    def alpha(self):
        return 51*self.budget/160
    @property
    def price(self):
        return self.service_cost*self.budget
    @property
    def h_linear(self):
        return 1+self.dt*self.discount
    @property
    def h_curvature(self):
        return self.dt*self.utility_curvature
    @property
    def slope_lower(self):
        return 1+self.dt*(self.discount-self.utility_curvature)


def logcosh(x):
    a = abs(x)
    return math.log1p(2*math.sinh(x/2)**2) if a <= 20 else a+math.log1p(math.exp(-2*a))-math.log(2)


def h_value(x,p):
    return p.h_linear*x+p.h_curvature*logcosh(x)


def h_slope(x,p):
    return p.h_linear+p.h_curvature*math.tanh(x)


def _diagnostic_failure(message, **diagnostics):
    error = ArithmeticError(message)
    error.diagnostics = diagnostics
    return error


def implicit_root(rhs,p,stats=None,tolerance=4e-14):
    if (isinstance(rhs,bool) or not isinstance(rhs,(int,float)) or not math.isfinite(rhs)
            or isinstance(tolerance,bool) or not isinstance(tolerance,(int,float))
            or not math.isfinite(tolerance) or not 1e-16 <= tolerance <= 1e-8):
        raise ValueError("finite rhs and bounded tolerance required")
    if stats is not None:
        stats["implicit_root_calls"] += 1
    a,b = p.h_linear,p.h_curvature
    lo,hi = (rhs/(a+b) if rhs >= 0 else rhs/(a-b)),rhs/a
    if not all(math.isfinite(v) for v in (lo,hi)) or lo > hi:
        raise _diagnostic_failure("nonfinite or reversed implicit bracket", rhs=rhs, bracket=[lo,hi])
    x = hi
    for it in range(65):
        if stats is not None:
            stats["implicit_residual_evaluations"] = stats.get("implicit_residual_evaluations",0)+1
        r = h_value(x,p)-rhs
        context = {"rhs":rhs,"x":x,"observed_residual":r,"bracket":[lo,hi],"updates":it}
        if not math.isfinite(x) or not math.isfinite(r):
            raise _diagnostic_failure("nonfinite implicit root", **context)
        if abs(r) <= tolerance*(1+abs(x)):
            if stats is not None:
                stats["implicit_root_completions"] = stats.get("implicit_root_completions",0)+1
                stats["maximum_observed_root_residual"] = max(stats["maximum_observed_root_residual"],abs(r))
            return x,r,it
        if it == 64:
            raise _diagnostic_failure("implicit root iteration limit", **context)
        if r < 0:
            lo = x
        else:
            hi = x
        slope = h_slope(x,p)
        if not math.isfinite(slope) or slope <= 0:
            raise _diagnostic_failure("nonpositive or nonfinite implicit slope", slope=slope, **context)
        proposal = x-r/slope
        next_x = proposal if lo < proposal < hi else lo+(hi-lo)/2
        if not lo < next_x < hi or next_x == x:
            raise _diagnostic_failure("implicit bracket stagnation before residual acceptance", **context)
        x = next_x
        if stats is not None:
            stats["implicit_iterations"] += 1
    raise AssertionError("unreachable")


def target_threshold(alpha,price):
    if (isinstance(alpha,bool) or isinstance(price,bool)
            or not isinstance(alpha,(int,float)) or not isinstance(price,(int,float))
            or not math.isfinite(alpha) or not math.isfinite(price)
            or not 0 < alpha < math.log(2) or price < 0):
        raise ValueError("concave-profile alpha and nonnegative price required")
    a = -math.expm1(-alpha)
    m0 = 2*(alpha/a)
    binding = {"alpha":alpha,"price":price,"marginal_zero":m0}
    if price == 0:
        return {**binding,"share":1.0,"case":"zero_price"}
    if price >= m0:
        return {**binding,"share":0.0,"case":"no_service"}
    # Solve for x=1-t and r=x/A, avoiding exp(-alpha) rounding to 1
    # and A*A underflow in the wider helper domain (not the fixed Profile).
    q = price/m0
    ratio = 2*(1-q)/(1+a+math.hypot(1-a,math.sqrt(4*a*q)))
    x = a*ratio
    log_ratio = 1.0 if x == 0 else -math.log1p(-x)/x
    s = (a/alpha)*ratio*log_ratio
    if not -4e-15 <= s <= 1+4e-15:
        raise _diagnostic_failure("threshold left real domain", **binding, share=s)
    return {**binding,"share":min(1.0,max(0.0,s)),"case":"interior",
            "observed_quadratic_residual":math.fsum((x*x,-(1+a)*x,a*(1-q))),
            "numeric_form":"one_minus_t_rationalized"}


def reduced(u,p,threshold=None,stats=None,root_tolerance=4e-14):
    if isinstance(u,bool) or not isinstance(u,(int,float)) or not math.isfinite(u) or not 0 <= u <= .25:
        raise ValueError("early share must be in [0,1/4]")
    threshold = target_threshold(p.alpha,p.price) if threshold is None else threshold
    if (not isinstance(threshold,dict) or threshold.get("alpha") != p.alpha
            or threshold.get("price") != p.price
            or not isinstance(threshold.get("share"),(int,float))
            or isinstance(threshold["share"],bool) or not math.isfinite(threshold["share"])
            or not 0 <= threshold["share"] <= 1):
        raise ValueError("threshold must be this profile's target_threshold result")
    if stats is not None:
        stats["reduced_evaluation_attempts"] = stats.get("reduced_evaluation_attempts",0)+1
    free,cap = threshold["share"]-u,1-4*u
    if u == .25 and threshold["share"] == .25:
        v,vp,activity = 0.0,-1.0,"target_interior"
    elif free <= 0:
        v,vp,activity = 0.0,0.0,"no_late_service"
    elif free >= cap:
        v,vp,activity = cap,-4.0,"carry_binding"
    else:
        v,vp,activity = free,-1.0,"target_interior"
    a = -math.expm1(-p.alpha)
    g = lambda s: -math.expm1(-p.alpha*s)/a
    gp = lambda s: p.alpha*math.exp(-p.alpha*s)/a
    g0,g1,gp0,gp1 = g(u),g(u+v),gp(u),gp(u+v)
    deadline = -((g0-1)**2+3*g0*g0)
    late_rhs = -((g1-1)**2+3*g0*g0)-p.price*v
    late,residual,iterations = implicit_root(late_rhs,p,stats,root_tolerance)
    marginal = 2*(1-g1)*gp1
    cp = marginal-6*g0*gp0+(marginal-p.price)*vp
    lp,dp = cp/h_slope(late,p),2*gp0*(1-4*g0)
    delta,z = p.deadline_probability,deadline-late
    norm = math.sqrt(delta*(1-delta)/p.dt)*abs(z)
    scale = math.hypot(1,norm)
    risk = norm*(norm/(scale+1))
    rhs = delta*deadline+(1-delta)*late-4*p.price*u-p.risk_weight*p.dt*risk
    wd = delta*(1-p.risk_weight*(1-delta)*z/scale)
    wl = (1-delta)*(1+p.risk_weight*delta*z/scale)
    slope = wd*dp+wl*lp-4*p.price
    if not all(math.isfinite(x) for x in (rhs,slope,wd,wl)) or min(wd,wl) <= 0:
        raise _diagnostic_failure("nonfinite or nonmonotone reduced value",
                                  u=u,v=v,activity=activity,rhs=rhs,slope=slope,wd=wd,wl=wl)
    if stats is not None:
        stats["reduced_evaluations"] += 1
    return {"u":u,"v":v,"activity":activity,"v_derivative":vp,
            "derivative_convention":"left" if u == .25 else ("right" if u == 0 else "branch_or_C1_join"),
            "deadline_value":deadline,"late_value":late,"late_rhs":late_rhs,
            "late_root_residual":residual,"late_root_iterations":iterations,
            "root_rhs":rhs,"rhs_derivative":slope,"deadline_weight":wd,"late_weight":wl,
            "late_rhs_derivative":cp,"complete_risk_norm":norm}


def full_policy(u,v):
    return [[u]*4]+[[v if i == j else 0.0 for i in range(4)] for j in range(4)]


def solve(p,bisection_steps=40,root_tolerance=4e-14):
    if not isinstance(p,Profile):
        raise TypeError("this version's validated Profile required")
    if isinstance(bisection_steps,bool) or not isinstance(bisection_steps,int) or not 1 <= bisection_steps <= 60:
        raise ValueError("bounded integer bisection steps required")
    stats = {"implicit_root_calls":0,"implicit_root_completions":0,"implicit_iterations":0,
             "implicit_residual_evaluations":0,"reduced_evaluation_attempts":0,"reduced_evaluations":0,
             "maximum_observed_root_residual":0.0,"early_bisection_updates":0,
             "neural_forward_backward":0,"integer_action_enumerations":0}
    trace,lo,hi = [],0.0,.25
    try:
        threshold = target_threshold(p.alpha,p.price)
        evaluate = lambda u: reduced(u,p,threshold,stats,root_tolerance)
        left = evaluate(0.0)
        trace.append(left)
        right = evaluate(.25)
        trace.append(right)
        if right["rhs_derivative"] >= 0:
            raise _diagnostic_failure("observed_right_boundary contradicts strict upper-left sign",
                                      right_endpoint=right)
        if left["rhs_derivative"] <= 0:
            selected,status,lo,hi = left,"observed_left_boundary",0.0,0.0
        else:
            status = "observed_interior_bracket"
            for _ in range(bisection_steps):
                middle = lo+(hi-lo)/2
                if not lo < middle < hi:
                    status = "floating_bracket_stagnation"
                    break
                row = evaluate(middle)
                trace.append(row)
                if row["rhs_derivative"] > 0:
                    lo = middle
                else:
                    hi = middle
                stats["early_bisection_updates"] += 1
            selected = evaluate(lo+(hi-lo)/2)
            trace.append(selected)
        value,residual,iterations = implicit_root(selected["root_rhs"],p,stats,root_tolerance)
        return {"schema":"ndu.scalar-recourse.numeric-result.v1","profile":asdict(p),
                "threshold":threshold,"status":status,"u":selected["u"],"v":selected["v"],
                "value":value,"policy":full_policy(selected["u"],selected["v"]),
                "observed_early_interval":[lo,hi],"trace":trace,"counts":stats,
                "final_reduced":selected,"outer_root_residual":residual,"outer_root_iterations":iterations,
                "observed_derivative_width_quantity":abs(selected["rhs_derivative"])*(hi-lo)/(2*p.slope_lower),
                "formal_derivative_enclosure":False,"formal_bracket_guarantee":False,
                "scope":"F64 continuous-share controller; no neural training or physical-cost claim"}
    except BaseException as error:
        cause = getattr(error,"diagnostics",None)
        error.diagnostics = {"profile":asdict(p),"counts":dict(stats),"trace":trace,
                             "observed_early_interval":[lo,hi],"cause":cause}
        raise
