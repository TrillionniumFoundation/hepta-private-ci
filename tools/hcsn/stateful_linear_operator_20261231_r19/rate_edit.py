"""Analytic proposals for a fixed single-event count target in the matched cell.

Pure research functions: the input is never modified and no owner is committed.
All physical parameters remain fixed. The dual hit cost enforces the supplied
expectation constraint; values from different hit costs are not compared as gains.
"""

import hashlib
import json
import math

import entropy_control as control


def case_identity(case):
    data = json.dumps(case, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def value_sensitivities(case):
    """Compute derivatives at fixed physics, including the cost-scale null direction."""
    result = control.evaluate_control(case)
    mean = result["optimal_moments"]["mean"]
    variance = math.fsum(row["optimal"]*(row["number"]-mean)**2
                         for row in result["counts"])
    temperature = float(case["temperature"])
    ratio = float(case["hit_cost"])/temperature if result["complete_event_bound"] else 0.0
    factor = -variance/temperature
    hessian = [[factor, -factor*ratio], [-factor*ratio, factor*ratio*ratio]]
    if result["complete_event_bound"] and variance <= 0:
        raise ArithmeticError("strictly positive count variance underflowed")
    if not all(math.isfinite(x) for row in hessian for x in row):
        raise ArithmeticError("value sensitivity is not representable")
    return dict(case_sha256=case_identity(case), result=result,
                variance=variance, gradient=dict(hit_cost=mean,
                temperature=result["kl"], terminal_cost=1.0),
                hessian_order=["hit_cost", "temperature"], hessian=hessian,
                evaluated_control_calls=1, iterative_steps=0)


def prepare_single_event_rate_edit(case, target_mean):
    """Propose the unique finite entropy-minimizing law with E[N]=target_mean."""
    target = control.core.real(target_mean, "target_mean")
    if not 0 < target < 1:
        raise ValueError("a strictly interior single-event target is required")
    original = dict(case) if type(case) is dict else case
    before = control.evaluate_control(original)
    support = [row["number"] for row in before["counts"] if row["passive"] > 0]
    if support != [0, 1]:
        raise ValueError("exactly the nondegenerate zero/one count support is required")
    survival, passage = (before["counts"][n]["passive"] for n in (0, 1))
    ratio = math.log(passage)-math.log(survival)+math.log1p(-target)-math.log(target)
    hit_cost = float(original["temperature"])*ratio
    if not math.isfinite(hit_cost) or (ratio != 0 and hit_cost == 0):
        raise ArithmeticError("edited hit cost is not representable")
    proposed = dict(original, hit_cost=hit_cost)
    after = control.evaluate_control(proposed)
    achieved = after["optimal_moments"]["mean"]
    error = abs(achieved-target)
    if error > 2e-10*(1+abs(target)):
        raise ArithmeticError("edited count mean did not meet the fixed numerical gate")
    if case != original:
        raise AssertionError("input changed during pure parameter proposal")
    return dict(status="validated_research_proposal", owner_committed=False,
                original_case=original, proposed_case=proposed,
                original_case_sha256=case_identity(original),
                proposed_case_sha256=case_identity(proposed),
                target_mean=target, achieved_mean=achieved, absolute_error=error,
                analytic_ratio=ratio, stored_ratio=hit_cost/float(original["temperature"]),
                control_energy=after["energy_cost"], before=before, after=after,
                evaluated_control_calls=2, iterative_steps=0,
                claim="fixed initial-state count constraint; no rolling-window or owner adoption claim")
