"""Rational downward conversion; no action search or hidden budget refill."""
from fractions import Fraction
import math

import numpy as np

MAX_U32 = 2**32-1
REPAIR_LIMIT = Fraction(1, 5_000_000_000_000)


def ratio(value):
    if isinstance(value, Fraction):
        return value
    if isinstance(value, (bool, np.bool_)) or not math.isfinite(float(value)):
        raise ValueError("finite numeric policy entry required")
    return Fraction.from_float(float(value))


def upper_float(value):
    """Check the outward display conversion against the exact rational value."""
    result = float(value)
    if Fraction.from_float(result) < value:
        result = math.nextafter(result, math.inf)
    if not math.isfinite(result) or Fraction.from_float(result) < value:
        raise ArithmeticError("failed outward rational conversion")
    return result


def record(value):
    return dict(numerator=str(value.numerator),denominator=str(value.denominator),upper_float=upper_float(value))


def canonical_policy(q):
    """Bind floats to exact ratios; explicitly remove tiny late-only overspend."""
    q = np.asarray(q,dtype=object)
    if q.shape != (5,4):
        raise ValueError("one early row and four contingent late rows required")
    policy = [[ratio(x) for x in row] for row in q]
    if any(x < 0 for row in policy for x in row):
        raise ValueError("negative service is inadmissible")
    early = sum(policy[0]); remaining = 1-early
    if remaining < 0:
        raise ValueError("early budget exceeds one")
    repairs = []
    for row in policy[1:]:
        total = sum(row); excess = max(Fraction(0),total-remaining)
        if excess > REPAIR_LIMIT:
            raise ValueError("late budget violation exceeds explicit representation tolerance")
        repairs.append(excess)
        if excess:
            row[:] = [x*remaining/total for x in row]
    assert all(sum(policy[0])+sum(row) <= 1 for row in policy[1:])
    return policy,repairs


def floor_policy(q,units):
    if isinstance(units,bool) or not isinstance(units,int) or not 1 <= units <= MAX_U32:
        raise ValueError("positive u32 service quantum count required")
    policy,repairs = canonical_policy(q)
    counts = [[x.numerator*units//x.denominator for x in row] for row in policy]
    early,late = counts[0],counts[1:]; carry = units-sum(early)
    if not 0 <= carry <= units or any(sum(row) > carry for row in late):
        raise AssertionError("exact floor conversion violated carry")
    errors = [sum(x-Fraction(k,units) for x,k in zip(row,integer)) for row,integer in zip(policy,counts)]
    assert all(0 <= x < Fraction(4,units) for x in errors)
    return dict(policy=policy,repairs=repairs,counts=counts,units=units,carry=carry,errors=errors,
                late_remaining=[carry-sum(row) for row in late])


def error_bound(profile,rounded):
    if ((profile.dt,profile.discount,profile.utility_curvature,profile.risk_weight) != (.5,.4,.15,.3)
            or profile.noise_profile != "complete" or not .2 <= profile.deadline_probability <= .8
            or not .25 <= profile.budget <= 2 or not 0 <= profile.service_cost <= 1):
        raise ValueError("fixed globally monotone concave NDU profile required")
    alpha = Fraction(51,160)*ratio(profile.budget); d = ratio(profile.budget)*ratio(profile.service_cost)
    polynomial = sum(alpha**i/math.factorial(i) for i in range(5))
    lipschitz = alpha*polynomial/(polynomial-1); c = Fraction(8,9)
    ex,ey = rounded["errors"][0],max(rounded["errors"][1:])
    terminal = 2*lipschitz*ex; late = c*(2*lipschitz*ex+(2*lipschitz+d)*ey)
    bound = c*(d*ex+max(terminal,late))
    return dict(exact=bound,upper=upper_float(bound),early_error=record(ex),late_error=record(ey),
                service_lipschitz_upper=record(lipschitz),rounding_bound=record(bound))


def hia_cases(rounded):
    """Arguments for the unchanged pure u32 remaining function; not execution."""
    units,counts,carry = rounded["units"],rounded["counts"],rounded["carry"]
    cases = [dict(function="remaining",arguments=[units]+counts[0],
                  expected=dict(status="returned",values=[carry]))]
    for row,left in zip(counts[1:],rounded["late_remaining"]):
        cases.append(dict(function="remaining",arguments=[carry]+row,
                          expected=dict(status="returned",values=[left])))
    assert all(all(isinstance(x,int) and 0 <= x <= MAX_U32 for x in case["arguments"]) for case in cases)
    return cases
