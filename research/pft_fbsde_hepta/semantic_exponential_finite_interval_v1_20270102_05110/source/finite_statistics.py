"""Producer statistics from current rows; no cached or producer-supplied counts."""
from fractions import Fraction as F

import finite_exponential as exponential
import finite_plan as planning
from finite_common import (
    Interval, ZERO, ONE, budget_only, positive_ratio, unit_clip,
    iscale, isub, iadd, isum, radius,
)
from finite_inputs import validate_field, validate_task, fixed_match


def enclose_parent(initial, parent, task, budget):
    b = budget_only(budget)
    plan = planning.build_plan(initial, task, b)
    validate_field(parent, b)
    fixed_match(initial, parent, b)
    validate_task(task, parent, b)
    if plan["status"] != "planned":
        return {"status": plan["status"], "plan": plan, "g_beta": None, "g_B": None,
                "counts_raw": None, "W": plan["W"], "budget": b.record()}
    K, V = len(parent.B), len(parent.B[0])
    for value in parent.beta:
        b.check(b.cmp(b.absolute(value), plan["Bmax"]) <= 0, "parent_beta_bound")
    for row in parent.B:
        for value in row:
            b.check(plan["Q_B"] % value.denominator == 0, "parent_common_B_grid")
    empty = Interval(ZERO, ZERO)
    gb = [empty for _ in range(K)]
    gate_B = [[empty for _ in range(V)] for _ in range(K)]
    raw = [[empty for _ in range(V)] for _ in range(K)]
    orders = []
    skipped = []
    for i, (z, label, weight) in enumerate(zip(plan["z"], task.labels, task.weights)):
        if b.cmp(weight, ZERO) == 0:
            skipped.append(i)
            continue
        logits = tuple(b.sub(beta, b.dot(row, z)) for beta, row in zip(parent.beta, parent.B))
        top = b.maximum(logits)
        exps = []
        for logit in logits:
            argument = b.sub(top, logit)
            b.check(b.cmp(argument, plan["Amax"]) <= 0, "parent_logit_span")
            item = exponential.exp_negative_bounds(argument, plan["zeta"], b)
            exps.append(item["interval"])
            orders.append(item["order"])
        normalizer = isum(exps, b)
        gates = tuple(unit_clip(positive_ratio(item, normalizer, b), b) for item in exps)
        numerators = tuple(iscale(item, parent.B[j][label], b) for j, item in enumerate(exps))
        target_sum = isum(numerators, b)
        resp = tuple(unit_clip(positive_ratio(item, target_sum, b), b) for item in numerators)
        mean_weight = b.div(weight, plan["W"])
        for j in range(K):
            difference = isub(gates[j], resp[j], b)
            gb[j] = iadd(gb[j], iscale(difference, mean_weight, b), b)
            raw[j][label] = iadd(raw[j][label], iscale(resp[j], weight, b), b)
            for v in range(V):
                factor = b.neg(b.mul(mean_weight, z[v]))
                gate_B[j][v] = iadd(gate_B[j][v], iscale(difference, factor, b), b)
    gB = []
    for j in range(K):
        row = []
        for v in range(V):
            mean_count = iscale(raw[j][v], b.div(ONE, plan["W"]), b)
            emission = iscale(mean_count, b.neg(b.div(ONE, parent.B[j][v])), b)
            row.append(iadd(gate_B[j][v], emission, b))
        gB.append(tuple(row))
    for item in tuple(gb) + tuple(item for row in gB for item in row):
        b.check(b.cmp(radius(item, b), plan["xi"]) <= 0,
                "gradient_halfwidth_not_proven", "numeric")
    return {
        "status": "enclosed", "plan": plan, "W": plan["W"],
        "g_beta": tuple(gb), "g_B": tuple(gB),
        "counts_raw": tuple(tuple(row) for row in raw),
        "exp_orders": tuple(orders), "zero_weight_rows": tuple(skipped),
        "binding": {"initial": initial, "parent": parent, "task": task},
        "mean_units": True, "budget": b.record(),
    }
