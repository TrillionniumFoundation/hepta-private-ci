"""One interval-input node verification; proposals never replace child intervals."""
from dataclasses import asdict
from decimal import Decimal as D, DecimalException
from fractions import Fraction as F
import time

from exact_law import word, fraction_json
from directed_decimal import I, O, T, ZERO, FLOOR, CEILING, IntervalBound
from directed_decimal import sqrt_interval, log_interval, log_shift_and_slope
from unscaled_jvp_v2 import coefficients
from interval_law import ChainWork, euler_law, law_record

VALUE_FACTOR=F(1,2**45)
TANGENT_FACTOR=F(1,2**42)


class ChainBound(ArithmeticError):
    def __init__(self,reason,work,record):
        super().__init__(reason)
        self.reason=reason
        self.work_after=asdict(work)
        self.record=record


def enclose(p,d,law,uword,zword,work,record):
    exact=coefficients(p,d)
    k={name:I.rational(value) for name,value in exact.items()}
    point=I.point(D.from_float(float(uword)))
    zpoint=I.point(D.from_float(float(zword)))
    record.update(schema="hepta.fixed-policy-interval-input-node.v1",accepted=False,
        point_value=float(uword),point_jvp=float(zword),law=law_record(law),
        exact_coefficients={name:fraction_json(value) for name,value in exact.items()},
        child_midpoints_used_for_moments=False,conditional_law_calibration_claimed=False,
        policy_argmax_derivative_claimed=False)
    s=sqrt_interval(O+law["variance"],work)
    risk=law["variance"]/(s+O)
    rhs=law["mean"]-I.rational(p["beta"])*risk-k["hc"]
    rhs=I(rhs.lo,min(ZERO,rhs.hi))
    log2=log_interval(T,work)
    lower=FLOOR.divide(rhs.lo,k["m"].lo)
    upper=CEILING.divide(rhs.hi,(k["m"]+k["A"]).hi)
    global_bounds=I(lower,min(ZERO,upper))
    work.guard_h_evaluations += 1
    shifted,_=log_shift_and_slope(point,log2,work)
    residual=k["m"]*point+k["A"]*shifted-rhs
    radius=CEILING.divide(residual.maxabs(),k["m"].lo)
    u=I(FLOOR.subtract(point.lo,radius),CEILING.add(point.hi,radius)).intersect(global_bounds)
    value_error=(point-u).maxabs()
    value_tolerance=I.rational(VALUE_FACTOR*(1+abs(uword)))
    record.update(rhs_interval=rhs.json(),residual_interval=residual.json(),
        residual_over_m_upper=str(radius),root_interval=u.json(),
        value_error_upper=str(value_error),value_tolerance_lower=str(value_tolerance.lo))
    if value_error>value_tolerance.lo:
        raise ChainBound("parent_value_error_gate",work,record)
    work.guard_jvp_evaluations += 1
    shifted,slope=log_shift_and_slope(u,log2,work)
    numerator=(law["mean_jvp"]-I.rational(p["beta"])*law["variance_jvp"]/(T*s)
        -risk*I.rational(d["beta"])-k["dhc"]-u*k["dm"]-shifted*k["dA"])
    denominator=k["m"]+k["A"]*slope
    record.update(numerator_interval=numerator.json(),denominator_interval=denominator.json())
    if denominator.lo<=ZERO:
        raise ChainBound("nonpositive_parent_denominator",work,record)
    tangent=numerator/denominator
    tangent_error=(zpoint-tangent).maxabs()
    tangent_tolerance=I.rational(TANGENT_FACTOR*(1+abs(zword)))
    record.update(jvp_interval=tangent.json(),jvp_error_upper=str(tangent_error),
        jvp_tolerance_lower=str(tangent_tolerance.lo))
    if tangent_error>tangent_tolerance.lo:
        raise ChainBound("parent_jvp_error_gate",work,record)
    record.update(accepted=True,reason="both_propagated_error_gates_passed",
        certificate_scope="parent_for_all_values_and_tangents_in_the_supplied_child_intervals")
    return u,tangent,record


def euler_interval_node(profile,direction,child_values,child_tangents,source,destinations,
        rates,rate_direction,fees,fee_direction,proposal_value,proposal_jvp,*,work):
    if type(work) is not ChainWork:
        raise ValueError("explicit ChainWork")
    began=time.perf_counter()
    counted=False;node_started=None;record={};result=None;error=None
    try:
        p,d,law=euler_law(profile,direction,child_values,child_tangents,source,destinations,
            rates,rate_direction,fees,fee_direction,work)
        uword=word(proposal_value,"proposal_value",work)
        zword=word(proposal_jvp,"proposal_jvp",work)
        if uword>0:
            raise ValueError("nonpositive finite value proposal")
        work.node_enclosure_attempts += 1
        counted=True;node_started=time.perf_counter()
        result=enclose(p,d,law,uword,zword,work,record)
        work.accepted_node_enclosures += 1
    except ChainBound as caught:
        error=caught
        if counted:
            work.rejected_node_enclosures += 1
    except (DecimalException,IntervalBound,ArithmeticError) as caught:
        error=ChainBound("bounded_interval_failure:"+type(caught).__name__,work,
            dict(record,exception_detail=str(caught)))
        if counted:
            work.rejected_node_enclosures += 1
    except BaseException:
        resolved=(work.accepted_node_enclosures+work.rejected_node_enclosures+
                  work.interrupted_node_enclosures)
        if counted and work.node_enclosure_attempts>resolved:
            work.interrupted_node_enclosures += 1
        raise
    finally:
        if counted:
            work.node_seconds += time.perf_counter()-node_started
        work.node_call_seconds += time.perf_counter()-began
    if error is not None:
        error.work_after=asdict(work)
        raise error
    result[2]["work_after"]=asdict(work)
    return result
