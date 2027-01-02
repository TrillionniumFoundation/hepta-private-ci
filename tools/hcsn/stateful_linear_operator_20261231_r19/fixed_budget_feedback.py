"""Fixed-dual conditional feedback for a complete, bounded HCSN count model.

The root problem and dual are fixed during execution. This research reference
evaluates supplied full states; it does not authenticate an execution history.
It preserves all count states, uses no time grid, and never clips the feedback.
"""

from fractions import Fraction
import itertools
import math

import entropy_control as control
from count_potential import CountPotential, binary_fraction, output_real, weighted_exact


PROBLEM_FIELDS = {"id", "origin_time", "duration", "temperature", "terminal_cost",
                  "cells", "hit_costs", "pair_costs", "resource_weights",
                  "resource_initial", "resource_budget"}
CELL_FIELDS = {"beta", "diffusion", "reset", "refractory", "kind", "coordinate", "count"}
STATE_FIELDS = {"elapsed", "cells"}
CURRENT_FIELDS = {"kind", "coordinate", "added_count"}
ZERO_LOG = -math.inf


def initial_state(problem):
    if type(problem) is not dict or set(problem) != PROBLEM_FIELDS:
        raise ValueError("exact root problem fields required")
    if type(problem["cells"]) is not list or not 1 <= len(problem["cells"]) <= 4 or any(
            type(c) is not dict or set(c) != CELL_FIELDS for c in problem["cells"]):
        raise ValueError("one to four complete root cells required")
    return {"elapsed": 0.0, "cells": [dict(kind=c["kind"], coordinate=c["coordinate"],
            added_count=0) for c in problem["cells"]]}


def _logsum(values):
    values = list(values)
    if not values:
        return ZERO_LOG
    high = max(values)
    return high + math.log(math.fsum(math.exp(v-high) for v in values))


def _positive(log_value):
    if log_value == ZERO_LOG:
        return 0.0
    value = math.exp(log_value)
    if not math.isfinite(value) or value <= 0:
        raise ArithmeticError("positive requested mass is not representable")
    return value


def _exp_difference(right, left):
    if right == left:
        return 0.0
    if right == ZERO_LOG:
        return -_positive(left)
    if left == ZERO_LOG:
        return _positive(right)
    if right > left:
        return _positive(right)*-math.expm1(left-right)
    return -_positive(left)*-math.expm1(right-left)


def _partition(probabilities, logarithms):
    # Use the exact unit-mass identity for nearly constant costs; do not
    # renormalize the returned passive or controlled probabilities.
    if max(logarithms)-min(logarithms) <= .25:
        center = logarithms[0]
        return center + math.log1p(math.fsum(p*math.expm1(v-center)
            for p, v in zip(probabilities, logarithms)))
    return _logsum(math.log(p)+v for p, v in zip(probabilities, logarithms) if p > 0)


def _prepare(problem, state, dual, max_joint_states):
    if type(problem) is not dict or set(problem) != PROBLEM_FIELDS:
        raise ValueError("exact root problem fields required")
    if type(state) is not dict or set(state) != STATE_FIELDS:
        raise ValueError("exact conditional state fields required")
    if type(problem["id"]) is not str or not 1 <= len(problem["id"]) <= 100:
        raise ValueError("bounded nonempty problem id required")
    if type(max_joint_states) is not int or not 1 <= max_joint_states <= 4096:
        raise ValueError("complete joint-state budget must be in [1,4096]")
    origin, duration, elapsed = [control.core.real(v, n) for v, n in (
        (problem["origin_time"], "origin_time"), (problem["duration"], "duration"),
        (state["elapsed"], "elapsed"))]
    if not 0 <= elapsed <= duration:
        raise ValueError("elapsed time must remain inside the fixed root window")
    remaining = Fraction(duration)-Fraction(elapsed)
    horizon = output_real(remaining)
    if Fraction(horizon) != remaining:
        raise ArithmeticError("exact remaining duration is outside the scalar time interface")
    dual = control.core.real(dual, "fixed dual")
    if dual < 0:
        raise ValueError("fixed dual must be nonnegative")
    temperature = control.core.real(problem["temperature"], "temperature")
    terminal = control.core.real(problem["terminal_cost"], "terminal_cost")
    cells, current = problem["cells"], state["cells"]
    if type(cells) is not list or not 1 <= len(cells) <= 4:
        raise ValueError("one to four root cells required")
    if type(current) is not list or len(current) != len(cells):
        raise ValueError("one conditional state per root cell required")
    if type(problem["hit_costs"]) is not list or len(problem["hit_costs"]) != len(cells):
        raise ValueError("one hit cost per cell required")
    if type(problem["pair_costs"]) is not list:
        raise ValueError("ordered pair-cost list required")
    weights = problem["resource_weights"]
    if type(weights) is not list or len(weights) != len(cells) or any(
            type(w) is not int or not 0 <= w <= 1_000_000 for w in weights):
        raise ValueError("one bounded nonnegative integer resource weight per cell required")
    for name in ("resource_initial", "resource_budget"):
        if type(problem[name]) is not int or not 0 <= problem[name] <= 2**31-1:
            raise ValueError("root resource quantities must be bounded nonnegative integers")
    models, laws, root_bounds, increments, derivatives = [], [], [], [], []
    for cell, now in zip(cells, current):
        if type(cell) is not dict or set(cell) != CELL_FIELDS:
            raise ValueError("exact root cell fields required")
        if type(now) is not dict or set(now) != CURRENT_FIELDS:
            raise ValueError("exact conditional cell fields required")
        model = control.core.ConstantClockModel(cell["beta"], cell["diffusion"], 1.0,
                                                cell["reset"], cell["refractory"])
        root_law = control.core.TransientLaw(model, cell["kind"], cell["coordinate"],
                                             duration, max_terms=8)
        past_law = control.core.TransientLaw(model, cell["kind"], cell["coordinate"],
                                             elapsed, max_terms=8)
        added = now["added_count"]
        if type(added) is not int or not 0 <= added <= past_law.terms:
            raise ValueError("history increment exceeds the elapsed-time event bound")
        if added and past_law._remaining_time(added-1) <= 0:
            raise ValueError("a positive first-passage duration is required for each hit")
        if elapsed == 0 and (now["kind"] != cell["kind"] or
                control.core.real(now["coordinate"], "coordinate") != cell["coordinate"]):
            raise ValueError("time-zero conditional state must equal the root state")
        if added == 0 and past_law.atoms:
            atom = past_law.atoms[0]
            if now["kind"] != atom["kind"] or now["coordinate"] != atom["coordinate"]:
                raise ValueError("deterministic no-hit phase must equal the root propagation")
        elif added == 0 and now["kind"] != "active":
            raise ValueError("a new refractory phase requires a new hit")
        if added:
            delay = (Fraction(0) if cell["kind"] == "active" else
                     Fraction(model.refractory)-binary_fraction(cell["coordinate"]))
            if now["kind"] == "refractory":
                last_hit = Fraction(elapsed)-binary_fraction(now["coordinate"])
                minimum = delay+(added-1)*Fraction(model.refractory)
                if not minimum < last_hit <= Fraction(elapsed):
                    raise ValueError("new refractory age violates the physical hit-time bound")
            elif Fraction(elapsed) <= delay+added*Fraction(model.refractory):
                raise ValueError("a completed new refractory phase requires positive active time")
        law = control.core.TransientLaw(model, now["kind"], now["coordinate"],
                                        horizon, max_terms=8)
        future_bound = law.terms - int(bool(law.terms) and law._remaining_time(law.terms-1) <= 0)
        root_bound = root_law.terms - int(bool(root_law.terms) and root_law._remaining_time(root_law.terms-1) <= 0)
        if added + future_bound > root_bound:
            raise ValueError("conditional count range is inconsistent with the root window")
        models.append(model)
        laws.append(law)
        root_bounds.append(root_law.terms)
        increments.append(added)
        derivatives.append([control.cdf_derivatives(model, law.x+(k-1)*model.reset,
            law._remaining_time(k-1)) for k in range(1, law.terms+1)])
    root_grid = list(itertools.product(*(range(k+1) for k in root_bounds)))
    if len(root_grid) > max_joint_states:
        raise ValueError("complete root count grid exceeds the declared budget")
    prior = [c["count"] for c in cells]
    root_potential = CountPotential(problem["hit_costs"], problem["pair_costs"], prior, temperature)
    root_costs = [root_potential.delta(n) for n in root_grid]
    if max(root_costs)-min(root_costs)+Fraction(dual) > 512*root_potential.temperature:
        raise ValueError("root-wide cost span plus fixed dual exceeds the numerical domain")
    potential = CountPotential(problem["hit_costs"], problem["pair_costs"], prior, temperature,
                               history_increments=increments)
    return dict(origin=origin, duration=duration, elapsed=elapsed, horizon=horizon, dual=dual,
        temperature=temperature, terminal=terminal, models=models, laws=laws,
        root_bounds=root_bounds, increments=increments, derivatives=derivatives,
        root_grid_size=len(root_grid), potential=potential,
        resource_used=problem["resource_initial"]+sum(w*n for w,n in zip(weights,increments)))


def evaluate_fixed_feedback(problem, state, dual, *, max_joint_states=4096):
    """Evaluate one conditional state with the original endpoint and dual.

Only minimal state consistency is checked. Physical states and past events
must be supplied by the same full-state execution process as the root problem.
"""
    prepared = _prepare(problem, state, dual, max_joint_states)
    laws, potential = prepared["laws"], prepared["potential"]
    temperature, dual = prepared["temperature"], prepared["dual"]
    passive_rows = [control.count_probabilities(law) for law in laws]
    axes = [range(len(row)) for row in passive_rows]
    grid = list(itertools.product(*axes))
    if len(grid) > max_joint_states:
        raise ValueError("complete conditional count grid exceeds the declared budget")
    costs = [potential.delta(n) for n in grid]
    bad = [prepared["resource_used"]+sum(w*k for w,k in zip(problem["resource_weights"], n))
           > problem["resource_budget"] for n in grid]
    probabilities = [math.prod(passive_rows[i][k] for i,k in enumerate(n)) for n in grid]
    for n,p in zip(grid, probabilities):
        if all(passive_rows[i][k] > 0 for i,k in enumerate(n)) and p <= 0:
            raise ArithmeticError("positive joint passive mass underflowed")
    base_logs = [-potential.ratio(cost) for cost in costs]
    ratio = potential.ratio(Fraction(dual))
    already_overflow = prepared["resource_used"] > problem["resource_budget"]
    # A penalty already made certain is a common factor, not a new force.
    # Remove it before summation so even tiny original fees retain their bits.
    logs = base_logs if already_overflow else [-potential.ratio(cost+Fraction(dual)*flag)
                                              for cost,flag in zip(costs,bad)]
    log_effective = _partition(probabilities, logs)
    log_h = log_effective-ratio if already_overflow else log_effective
    log_base = _partition(probabilities, base_logs)
    log_good = _logsum(math.log(p)+v for p,v,b in zip(probabilities,base_logs,bad) if p > 0 and not b)
    log_bad = _logsum(math.log(p)+v for p,v,b in zip(probabilities,base_logs,bad) if p > 0 and b)
    if log_bad == ZERO_LOG:
        risk,feasible = 0.0,1.0
    elif log_good == ZERO_LOG:
        risk,feasible = 1.0,0.0
    else:
        bad_weight = _logsum(math.log(p)+v for p,v,b in zip(probabilities,logs,bad) if p > 0 and b)
        odds_log = bad_weight-log_good
        odds = _positive(-abs(odds_log))
        if odds_log >= 0:
            risk,feasible = 1/(1+odds),odds/(1+odds)
        else:
            risk,feasible = odds/(1+odds),1/(1+odds)
    optimal = [p*_positive(v-log_effective) if p > 0 else 0.0 for p,v in zip(probabilities,logs)]
    if any(p > 0 and q <= 0 for p,q in zip(probabilities,optimal)):
        raise ArithmeticError("positive controlled probability underflowed")
    if max(abs(math.fsum(probabilities)-1), abs(math.fsum(optimal)-1)) > 2e-10:
        raise ArithmeticError("unmodified complete probability mass failed its gate")
    h = _positive(log_h)
    components, time_ratios, risk_times = [], [], []
    cavity_terms = 0
    for index, (cell,now,law,partials) in enumerate(zip(problem["cells"],state["cells"],laws,prepared["derivatives"])):
        cavity, tail_cavity = [[] for _ in axes[index]], [[] for _ in axes[index]]
        for counts, exponent, overflow in zip(grid,logs,bad):
            factors = [passive_rows[j][counts[j]] for j in range(len(laws)) if j != index]
            if any(p == 0 for p in factors):
                continue
            term = math.fsum(math.log(p) for p in factors)+exponent-log_effective
            cavity[counts[index]].append(term)
            if overflow == (risk <= feasible):
                tail_cavity[counts[index]].append(term)
            cavity_terms += 1
        cavity, tail_cavity = [[_logsum(row) for row in rows] for rows in (cavity,tail_cavity)]
        differences = [_exp_difference(cavity[k],cavity[k-1]) for k in range(1,len(cavity))]
        tail_differences = [_exp_difference(tail_cavity[k],tail_cavity[k-1]) for k in range(1,len(cavity))]
        rx,rxx,rt = [math.fsum(w*d[j] for w,d in zip(differences,partials)) for j in range(3)]
        bx,bxx,bt = [math.fsum(w*d[j] for w,d in zip(tail_differences,partials)) for j in range(3)]
        tail_probability,sign = (risk,1.) if risk <= feasible else (feasible,-1.)
        tx,tt = bx-tail_probability*rx, bt-tail_probability*rt
        qx,qt = sign*tx,sign*tt
        qxx = sign*(bxx-tail_probability*rxx-2*rx*tx)
        active, diffusion = now["kind"] == "active", prepared["models"][index].diffusion
        vx, vxx, vz = -temperature*rx, -temperature*(rxx-rx*rx), -temperature*rt
        time_ratios.append(rt)
        risk_times.append(qt)
        components.append(dict(kind=now["kind"], history_count=potential.prior[index],
            log_h_x=rx if active else None, h_xx_over_h=rxx if active else None,
            log_h_z=None if active else rt, V_x=vx if active else None,
            V_xx=vxx if active else None, V_z=None if active else vz,
            risk_x=qx if active else None, risk_xx=qxx if active else None,
            risk_z=None if active else qt, u_star=2*diffusion*rx if active else 0.0,
            Z=math.sqrt(2*diffusion)*vx if active else 0.0))
    rt, qt = math.fsum(time_ratios), math.fsum(risk_times)
    linear_terms, hjb_terms, risk_terms = [rt], [-temperature*rt], [-qt]
    for cell,model,row in zip(problem["cells"],prepared["models"],components):
        if row["kind"] == "active":
            linear_terms += [model.beta*row["log_h_x"], -model.diffusion*row["h_xx_over_h"]]
            hjb_terms += [model.beta*row["V_x"], -model.diffusion*row["V_xx"],
                          temperature*(model.diffusion*row["log_h_x"]**2)]
            risk_terms += [(-model.beta+row["u_star"])*row["risk_x"],
                           model.diffusion*row["risk_xx"]]
        else:
            linear_terms.append(-row["log_h_z"])
            hjb_terms.append(-row["V_z"])
            risk_terms.append(row["risk_z"])
    base_value = prepared["terminal"]-temperature*log_base
    penalized = math.fsum((base_value,dual)) if already_overflow else prepared["terminal"]-temperature*log_h
    original = (base_value if already_overflow else
                math.fsum((prepared["terminal"],-temperature*log_h,-dual*risk)))
    kl = math.fsum(p*control.entropy_kernel(v-log_effective) for p,v in zip(probabilities,logs) if p > 0)
    objective = math.fsum((prepared["terminal"],weighted_exact(costs,optimal),temperature*kl))
    if kl < 0 or abs(objective-original) > 2e-10*(1+abs(original)):
        raise ArithmeticError("relative entropy and original policy objective disagree")
    result = dict(id=problem["id"], dual=dual, temperature=temperature,
        clock=dict(origin_time=prepared["origin"], duration=prepared["duration"],
            elapsed=prepared["elapsed"], remaining=prepared["horizon"],
            absolute_endpoint_exact=str(Fraction(prepared["origin"])+Fraction(prepared["duration"]))),
        root_event_bounds=prepared["root_bounds"], complete_event_bounds=[law.terms for law in laws],
        resource_used=prepared["resource_used"], resource_budget=problem["resource_budget"],
        h=h, log_h=log_h, unpenalized_log_h=log_base,
        unpenalized_good_log=None if log_good == ZERO_LOG else log_good,
        unpenalized_bad_log=None if log_bad == ZERO_LOG else log_bad,
        structural_safe=log_bad == ZERO_LOG, structural_overflow=log_good == ZERO_LOG,
        conditional_risk=risk, conditional_feasible=feasible,
        penalized_value=penalized, original_policy_value=original,
        unpenalized_optimal_value=base_value,
        original_objective_via_entropy=objective, relative_entropy_to_passive=kl,
        h_horizon_over_h=rt, V_horizon=-temperature*rt, risk_horizon=qt,
        linear_residual_ratio=math.fsum(linear_terms), hjb_residual=math.fsum(hjb_terms),
        risk_martingale_residual=math.fsum(risk_terms), cells=components,
        joint=[dict(counts=list(n), passive=p, controlled=q, overflow=b,
                    cost=output_real(c)) for n,p,q,b,c in zip(grid,probabilities,optimal,bad,costs)],
        counters=dict(root_cost_rows=prepared["root_grid_size"],joint_rows=len(grid),
            cavity_terms=cavity_terms,tail_derivative_rows=sum(law.terms for law in laws),
            time_steps=0,sampled_paths=0,dual_reoptimizations=0,owner_writes=0))
    def finite(item):
        if isinstance(item,float):
            return math.isfinite(item)
        if isinstance(item,dict):
            return all(finite(v) for v in item.values())
        if isinstance(item,list):
            return all(finite(v) for v in item)
        return True
    if not finite(result):
        raise ArithmeticError("conditional feedback output is not finite")
    return result


def solve_initial_budget(problem, violation_limit, *, max_joint_states=4096):
    """Fit a finite root dual once, then evaluate its actual binary64 value."""
    epsilon = control.core.real(violation_limit, "violation_limit")
    if not 0 < epsilon < 1:
        raise ValueError("finite positive-tilt fitting requires 0 < violation_limit < 1")
    state = initial_state(problem)
    base = evaluate_fixed_feedback(problem,state,0.0,max_joint_states=max_joint_states)
    if base["structural_overflow"]:
        raise ValueError("root overflow is unavoidable in the equivalent path-law class")
    binding = not base["structural_safe"] and (
        base["unpenalized_bad_log"]-base["unpenalized_log_h"] > math.log(epsilon))
    if binding:
        ratio = math.fsum((base["unpenalized_bad_log"],-base["unpenalized_good_log"],
                          -math.log(epsilon),math.log1p(-epsilon)))
        dual = output_real(binary_fraction(problem["temperature"])*Fraction(ratio))
        result = evaluate_fixed_feedback(problem,state,dual,max_joint_states=max_joint_states)
        if abs(result["conditional_risk"]-epsilon) > 5e-12:
            raise ArithmeticError("saved root dual missed the numerical risk gate")
    else:
        dual,result = 0.0,base
    return dict(dual=dual,violation_limit=epsilon,binding=binding,base=base,result=result,
                probability_tolerance=5e-12)
