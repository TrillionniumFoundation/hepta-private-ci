"""Guarded unscaled NDU JVP, v2; exact-law semantics and independent outward checks."""
from dataclasses import asdict
from decimal import Decimal as D, DecimalException
from fractions import Fraction as F
import math
import time

from exact_law import (Profile, Direction, Work, finite_inputs, euler_inputs,
                       diagnostic_json, fraction_json)
from directed_decimal import (I, Z, O, T, ZERO, ONE, TWO, FLOOR, CEILING,
    NEAREST, PRECISION, IntervalBound, fraction_decimal, sqrt_interval,
    log_interval, log_shift_and_slope)

MAX_PROPOSAL_ITERATIONS = 384
VALUE_TOLERANCE_FACTOR = F(1, 2**45)
JVP_TOLERANCE_FACTOR = F(1, 2**42)


class NumericalBound(ArithmeticError):
    def __init__(self, reason, work, last_guard=None):
        super().__init__(reason)
        self.reason = reason
        self.work_after = asdict(work)
        self.last_guard = last_guard


def coefficients(p,d):
    h,rho,lam,c = (p[k] for k in ("h","rho","lam","c"))
    dh,drho,dlam,dc = (d[k] for k in ("h","rho","lam","c"))
    return {"m":1+h*(rho-lam),"A":h*lam,
        "dm":(rho-lam)*dh+h*(drho-dlam),"dA":lam*dh+h*dlam,
        "hc":h*c,"dhc":c*dh+h*dc}


class Node:
    def __init__(self,p,d,law,work):
        self.p,self.d,self.law,self.work = p,d,law,work
        self.guard_decisions = []
        self.exact = coefficients(p,d)
        self.k = {name:I.rational(value) for name,value in self.exact.items()}
        self.s = sqrt_interval(O+I.rational(law["variance"]),work)
        self.risk = I.rational(law["variance"])/(self.s+O)
        self.rhs = I.rational(law["mean"])-I.rational(p["beta"])*self.risk-self.k["hc"]
        self.rhs = I(self.rhs.lo,min(ZERO,self.rhs.hi))
        self.log2 = log_interval(T,work)
        self.base = (I.rational(law["mean_jvp"])
            -I.rational(p["beta"])*I.rational(law["variance_jvp"])/(T*self.s)
            -self.risk*I.rational(d["beta"])-self.k["dhc"])
        lo = FLOOR.divide(self.rhs.lo,self.k["m"].lo)
        hi = CEILING.divide(self.rhs.hi,(self.k["m"]+self.k["A"]).hi)
        self.global_root_bounds = I(lo,min(ZERO,hi))
        self.pm = fraction_decimal(self.exact["m"],NEAREST)
        self.pa = fraction_decimal(self.exact["A"],NEAREST)
        self.prhs = self.rhs.midpoint()
        work.proposal_log_evaluations += 1
        self.plog2 = NEAREST.ln(TWO)

    def proposal_residual(self,u):
        self.work.proposal_residual_evaluations += 1
        if u==ZERO:
            shifted=ZERO
        elif u<=D(-2048):
            shifted=self.plog2.copy_negate()
            self.work.proposal_tail_approximations += 1
        elif u.copy_abs()<=D("1e-24"):
            shifted=NEAREST.add(u,NEAREST.divide(NEAREST.multiply(u,u),TWO))
            self.work.proposal_near_zero_approximations += 1
        else:
            self.work.proposal_exp_evaluations += 1
            e=NEAREST.exp(NEAREST.multiply(TWO,u))
            self.work.proposal_log_evaluations += 1
            shifted=NEAREST.ln(NEAREST.divide(NEAREST.add(ONE,e),TWO))
        h=NEAREST.add(NEAREST.multiply(self.pm,u),NEAREST.multiply(self.pa,shifted))
        return NEAREST.subtract(h,self.prhs)

    def check(self,candidate):
        try:
            value=float(candidate)
        except (ValueError,OverflowError):
            return None,{"accepted":False,"reason":"unrepresentable_value_proposal"}
        if not math.isfinite(value) or value>0:
            return None,{"accepted":False,"reason":"nonfinite_or_positive_value_proposal"}
        point=I.point(D.from_float(value))
        self.work.guard_h_evaluations += 1
        shifted,_=log_shift_and_slope(point,self.log2,self.work)
        residual=self.k["m"]*point+self.k["A"]*shifted-self.rhs
        epsilon=CEILING.divide(residual.maxabs(),self.k["m"].lo)
        root=I(FLOOR.subtract(point.lo,epsilon),CEILING.add(point.hi,epsilon))
        root=root.intersect(self.global_root_bounds)
        error_u=(point-root).maxabs()
        tolerance_u=I.rational(VALUE_TOLERANCE_FACTOR*(1+abs(F.from_float(value))))
        audit={"accepted":False,"value":value,"residual_interval":residual.json(),
            "residual_over_m_upper":str(epsilon),"root_interval":root.json(),
            "value_error_upper":str(error_u),"value_tolerance_lower":str(tolerance_u.lo)}
        if error_u>tolerance_u.lo:
            return None,dict(audit,reason="value_error_gate")
        self.work.guard_jvp_evaluations += 1
        shifted,slope=log_shift_and_slope(root,self.log2,self.work)
        numerator=self.base-root*self.k["dm"]-shifted*self.k["dA"]
        denominator=self.k["m"]+self.k["A"]*slope
        if denominator.lo<=ZERO:
            raise IntervalBound("nonpositive implicit derivative enclosure")
        tangent=numerator/denominator
        z=float(tangent.midpoint())
        if not math.isfinite(z):
            return None,dict(audit,reason="unrepresentable_jvp")
        zword=D.from_float(z)
        error_z=(I.point(zword)-tangent).maxabs()
        tolerance_z=I.rational(JVP_TOLERANCE_FACTOR*(1+abs(F.from_float(z))))
        audit.update(jvp=z,jvp_interval=tangent.json(),jvp_error_upper=str(error_z),
            jvp_tolerance_lower=str(tolerance_z.lo),denominator_interval=denominator.json(),
            numerator_interval=numerator.json())
        if error_z>tolerance_z.lo:
            return None,dict(audit,reason="jvp_error_gate")
        audit.update(accepted=True,reason="both_independent_error_gates_passed")
        return {"value":value,"jvp":z,"certificate":audit},audit



def _attempt(node,work):
    trials=node.guard_decisions
    candidate=node.global_root_bounds.hi
    result,audit=node.check(candidate)
    trials.append(audit)
    if result is not None:
        result["guard_decisions"]=trials
        return result
    lo,hi=node.global_root_bounds.lo,node.global_root_bounds.hi
    for step in range(MAX_PROPOSAL_ITERATIONS):
        work.proposal_iterations += 1
        middle=NEAREST.add(lo,NEAREST.divide(NEAREST.subtract(hi,lo),TWO))
        adjacent=(middle==lo or middle==hi)
        residual=node.proposal_residual(middle)
        if residual<ZERO:
            lo=middle
        elif residual>ZERO:
            hi=middle
        if adjacent or residual==ZERO or (step+1)%16==0:
            result,audit=node.check(middle)
            trials.append(audit)
            if result is not None:
                result["guard_decisions"]=trials
                return result
            if adjacent or residual==ZERO:
                raise NumericalBound("proposal_stalled_without_certificate",work,trials)
    raise NumericalBound("proposal_iteration_budget_without_certificate",work,trials)


def _solve(p,d,law,work):
    work.root_attempts += 1
    started=time.perf_counter()
    error=None
    result=None
    node=None
    try:
        node=Node(p,d,law,work)
        result=_attempt(node,work)
    except NumericalBound as caught:
        error=caught
    except (DecimalException,IntervalBound,OverflowError,ValueError,ArithmeticError) as caught:
        error=NumericalBound("bounded_numeric_failure:"+type(caught).__name__,work,
            {"detail":str(caught),"guard_decisions":[] if node is None else node.guard_decisions})
    finally:
        work.root_seconds += time.perf_counter()-started
    if error is not None:
        work.rejected_roots += 1
        error.work_after=asdict(work)
        raise error
    work.accepted_roots += 1
    result.update(schema="hepta.unscaled-exact-law-guarded-jvp.v2",
        semantic_family="normalized_exact_binary64_words",
        interval_backend="directed_decimal96_with_explicit_transcendental_enclosures",
        decimal_precision=PRECISION,interval_certified=True,
        formal_direction_feasibility_not_certified=True,
        exact_profile_combinations={k:fraction_json(v) for k,v in node.exact.items()},
        native_calls=0,model_calls=0,owner_calls=0,
        **diagnostic_json(law))
    return result


def _entry(admit,args,work):
    if type(work) is not Work:
        raise ValueError("explicit v2 Work required")
    began=time.perf_counter()
    try:
        p,d,law=admit(*args,work)
        result=_solve(p,d,law,work)
    except BaseException as error:
        work.call_seconds += time.perf_counter()-began
        if isinstance(error,NumericalBound):
            error.work_after=asdict(work)
        raise
    work.call_seconds += time.perf_counter()-began
    result["work_after"]=asdict(work)
    return result


def finite_law_jvp(profile,direction,atoms,atom_direction,weights,weight_direction,*,work):
    return _entry(finite_inputs,(profile,direction,atoms,atom_direction,weights,weight_direction),work)


def euler_mark_jvp(profile,direction,values,value_direction,source,destinations,
                   rates,rate_direction,fees,fee_direction,*,work):
    result=_entry(euler_inputs,(profile,direction,values,value_direction,source,destinations,
        rates,rate_direction,fees,fee_direction),work)
    result["parallel_marks_preserved"]=True
    result["euler_products_and_net_atoms_computed_exactly"]=True
    return result
