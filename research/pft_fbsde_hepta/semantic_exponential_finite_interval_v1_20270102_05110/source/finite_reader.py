"""Independent bytes reader and fresh statistics loop; never imports the producer.

Shared exact arithmetic, planner, exponential enclosure and merit formula are
explicit dependencies. This is not a second independent software stack.
"""
import hashlib
from fractions import Fraction as F

import finite_exponential as exponential
import finite_plan as planning
import finite_storage as storage
from finite_common import (
    Interval, ZERO, ONE, TWO, budget_only, iscale, isub, iadd, isum,
    positive_ratio, unit_clip, midpoint, radius,
)
from finite_inputs import validate_field, validate_task, fixed_match
from finite_merit import merit_bounds


def _fresh_statistics(initial, parent, task, b):
    plan = planning.build_plan(initial, task, b)
    validate_field(parent, b)
    fixed_match(initial, parent, b)
    validate_task(task, parent, b)
    if plan["status"] != "planned":
        return {"status": plan["status"], "plan": plan, "W": plan["W"],
                "g_beta": None, "g_B": None, "counts_raw": None}
    K, V = len(parent.B), len(parent.B[0])
    for value in parent.beta:
        b.check(b.cmp(b.absolute(value), plan["Bmax"]) <= 0, "reader_parent_beta_bound")
    for row in parent.B:
        for value in row:
            b.check(plan["Q_B"] % value.denominator == 0, "reader_parent_B_grid")
    zero = Interval(ZERO, ZERO)
    gb = [zero for _ in range(K)]
    gB = [[zero for _ in range(V)] for _ in range(K)]
    counts = [[zero for _ in range(V)] for _ in range(K)]
    orders = []
    for row_index in range(len(task.xs)):
        weight, label = task.weights[row_index], task.labels[row_index]
        if b.cmp(weight, ZERO) == 0:
            continue
        z = plan["z"][row_index]
        logits = tuple(b.sub(parent.beta[j], b.dot(parent.B[j], z)) for j in range(K))
        largest = b.maximum(logits)
        exps = []
        for j in range(K):
            a = b.sub(largest, logits[j])
            b.check(b.cmp(a, plan["Amax"]) <= 0, "reader_logit_span")
            reply = exponential.exp_negative_bounds(a, plan["zeta"], b)
            exps.append(reply["interval"])
            orders.append(reply["order"])
        gate_den = isum(exps, b)
        selected = tuple(iscale(exps[j], parent.B[j][label], b) for j in range(K))
        target_den = isum(selected, b)
        fraction_weight = b.div(weight, plan["W"])
        for j in range(K):
            p = unit_clip(positive_ratio(exps[j], gate_den, b), b)
            r = unit_clip(positive_ratio(selected[j], target_den, b), b)
            diff = isub(p, r, b)
            gb[j] = iadd(gb[j], iscale(diff, fraction_weight, b), b)
            counts[j][label] = iadd(counts[j][label], iscale(r, weight, b), b)
            for v in range(V):
                gate_term = iscale(diff, b.neg(b.mul(fraction_weight, z[v])), b)
                if v == label:
                    emission = iscale(r, b.neg(b.div(fraction_weight, parent.B[j][v])), b)
                    gate_term = iadd(gate_term, emission, b)
                gB[j][v] = iadd(gB[j][v], gate_term, b)
    for item in tuple(gb) + tuple(item for row in gB for item in row):
        b.check(b.cmp(radius(item, b), plan["xi"]) <= 0,
                "reader_gradient_halfwidth", "numeric")
    return {"status": "enclosed", "plan": plan, "W": plan["W"],
            "g_beta": tuple(gb), "g_B": tuple(tuple(row) for row in gB),
            "counts_raw": tuple(tuple(row) for row in counts),
            "exp_orders": tuple(orders),
            "binding": {"initial": initial, "parent": parent, "task": task}}


def _read_sources(initial_bytes, parent_bytes, b):
    initial = storage.read_field_bytes(initial_bytes, b)["field"]
    parent = storage.read_field_bytes(parent_bytes, b)["field"]
    fixed_match(initial, parent, b)
    ids = {"initial_sha256": hashlib.sha256(initial_bytes).hexdigest(),
           "parent_sha256": hashlib.sha256(parent_bytes).hexdigest()}
    return initial, parent, ids


def _oscillation(parent, candidate, task, plan, b):
    K, d = len(parent.B), len(parent.H)
    old_v = tuple(tuple(b.dot(hrow, row) for hrow in parent.H) for row in parent.B)
    new_v = tuple(tuple(b.dot(hrow, row) for hrow in parent.H) for row in candidate.B)
    dv = tuple(tuple(b.sub(new_v[j][a], old_v[j][a]) for a in range(d)) for j in range(K))
    norm_change = tuple(b.sub(b.dot(new_v[j], new_v[j]), b.dot(old_v[j], old_v[j]))
                        for j in range(K))
    dbeta = tuple(b.sub(candidate.beta[j], parent.beta[j]) for j in range(K))
    lam = plan["lam"]
    factor = b.div(b.mul(b.mul(parent.sigma, parent.sigma), parent.T),
                   b.mul(TWO, b.mul(lam, lam)))
    omega = ZERO
    for j in range(K):
        for k in range(K):
            spatial = b.div(b.total(
                b.mul(radius_, b.absolute(b.sub(dv[j][a], dv[k][a])))
                for a, radius_ in enumerate(task.box)), lam)
            at_zero = b.add(b.sub(dbeta[j], dbeta[k]), spatial)
            at_end = b.sub(at_zero, b.mul(factor, b.sub(norm_change[j], norm_change[k])))
            omega = b.maximum((omega, at_zero, at_end))
    return omega


def verify_stop(initial_bytes, parent_bytes, task, budget):
    b = budget_only(budget)
    initial, parent, identities = _read_sources(initial_bytes, parent_bytes, b)
    stats = _fresh_statistics(initial, parent, task, b)
    if stats["status"] == "zero_weight":
        return dict(identities, status="zero_weight_noop", stopped=False, selected=parent,
                    statistics=stats, budget=b.record(), external_origin_authenticated=False)
    if stats["status"] == "single_class":
        return dict(identities, status="stopped", stopped=True, selected=parent,
                    A_upper=ZERO, statistics=stats, budget=b.record(),
                    external_origin_authenticated=False)
    merit = merit_bounds(parent, stats["g_beta"], stats["g_B"], b)
    b.check(b.cmp(b.sub(merit["A"].hi, merit["A"].lo), b.div(task.epsilon, F(8))) <= 0,
            "reader_merit_width", "numeric")
    stopped = b.cmp(merit["A"].hi, task.epsilon) <= 0
    return dict(identities, status="stopped" if stopped else "not_stopped",
                stopped=stopped, selected=parent, merit=merit, statistics=stats,
                budget=b.record(), disk_readback_performed=False,
                external_origin_authenticated=False)


def verify_candidate(initial_bytes, parent_bytes, candidate_bytes, task, budget):
    b = budget_only(budget)
    initial, parent, identities = _read_sources(initial_bytes, parent_bytes, b)
    candidate = storage.read_field_bytes(candidate_bytes, b)["field"]
    fixed_match(parent, candidate, b)
    identities["candidate_sha256"] = hashlib.sha256(candidate_bytes).hexdigest()
    stats = _fresh_statistics(initial, parent, task, b)
    plan = stats["plan"]
    if plan["status"] != "planned":
        return dict(identities, status="zero_weight_noop" if plan["status"] == "zero_weight"
                    else "single_class_noop", accepted=False, selected=parent,
                    statistics=stats, budget=b.record(), external_origin_authenticated=False)
    for value in candidate.beta:
        b.check(plan["Q_beta"] % value.denominator == 0, "candidate_beta_grid")
        b.check(b.cmp(b.absolute(value), plan["Bmax"]) <= 0, "candidate_beta_bound")
    keeps_parent = True
    for old_row, row in zip(parent.B, candidate.B):
        for old, value in zip(old_row, row):
            b.check(plan["Q_B"] % value.denominator == 0, "candidate_B_grid")
            if b.cmp(value, b.mul(task.c, old)) < 0:
                keeps_parent = False
    increments = tuple(b.sub(new, old) for new, old in zip(candidate.beta, parent.beta))
    increments += tuple(b.sub(new, old) for nrow, orow in zip(candidate.B, parent.B)
                        for new, old in zip(nrow, orow))
    raw_gradient = stats["g_beta"] + tuple(item for row in stats["g_B"] for item in row)
    linear_terms = []
    for gradient, change in zip(raw_gradient, increments):
        linear_terms.append(b.sub(
            b.neg(b.mul(midpoint(gradient, b), change)),
            b.mul(radius(gradient, b), b.absolute(change))))
    norm2 = b.total(b.mul(change, change) for change in increments)
    gain = b.sub(b.total(linear_terms), b.div(b.mul(plan["L_star"], norm2), TWO))
    omega = _oscillation(parent, candidate, task, plan, b)
    conditional_retention = b.mul(task.c, b.maximum((ZERO, b.sub(ONE, omega))))
    retention_lower = conditional_retention if keeps_parent else None
    retention_ok = (keeps_parent and b.cmp(omega, plan["rho"]) <= 0
                    and b.cmp(conditional_retention, task.retention) >= 0)
    gain_ok = b.cmp(gain, plan["d0"]) >= 0 and b.cmp(gain, ZERO) > 0
    accepted = retention_ok and gain_ok
    status = "accepted" if accepted else (
        "retention_not_proven" if not retention_ok else "gain_not_proven")
    return dict(
        identities, status=status, accepted=accepted, selected=candidate if accepted else parent,
        gain_lower=gain, required_gain=plan["d0"], norm_squared=norm2, Omega=omega,
        retention_lower=retention_lower, conditional_retention_if_coefficients_retained=conditional_retention,
        retains_parent_coefficients=keeps_parent,
        statistics=stats, budget=b.record(), stored_bytes_authenticated=False,
        disk_readback_performed=False, external_origin_authenticated=False,
        producer_imported=False,
        shared_components=("rational_budget", "planner", "exponential", "merit", "bytes"),
    )
