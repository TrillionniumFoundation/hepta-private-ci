"""Finite midpoint candidate generator; it does not accept its own proposal."""
from fractions import Fraction as F

import finite_statistics as statistics
from finite_common import Field, ZERO, ONE, TWO, budget_only
from finite_merit import merit_bounds


def _nearest_grid(value, grid, b):
    scaled = b.mul(value, b.fraction(grid))
    lower = b.floor(scaled)
    remainder = b.sub(scaled, b.fraction(lower))
    relation = b.cmp(remainder, b.div(ONE, TWO))
    if relation > 0 or (relation == 0 and lower % 2 != 0):
        lower += 1
    return b.div(b.fraction(lower), b.fraction(grid))


def propose_candidate(initial, parent, task, budget, generate=True):
    b = budget_only(budget)
    b.check(type(generate) is bool, "generate_flag")
    result = statistics.enclose_parent(initial, parent, task, b)
    plan = result["plan"]
    if result["status"] == "zero_weight":
        return {"status": "zero_weight_noop", "selected": parent,
                "plan": plan, "budget": b.record()}
    if result["status"] == "single_class":
        return {"status": "single_class_stop", "selected": parent,
                "A_upper": ZERO, "plan": plan, "budget": b.record()}
    merit = merit_bounds(parent, result["g_beta"], result["g_B"], b)
    width = b.sub(merit["A"].hi, merit["A"].lo)
    b.check(b.cmp(width, b.div(task.epsilon, F(8))) <= 0,
            "merit_width_not_proven", "numeric")
    if b.cmp(merit["A"].hi, task.epsilon) <= 0:
        return {"status": "stop_claim", "selected": parent, "merit": merit,
                "statistics": result, "plan": plan, "budget": b.record()}
    if not generate:
        return {"status": "update_required", "selected": parent, "merit": merit,
                "statistics": result, "plan": plan, "budget": b.record()}
    K, V = len(parent.B), len(parent.B[0])
    beta = tuple(_nearest_grid(
        b.sub(value, b.mul(plan["eta"], mid)), plan["Q_beta"], b)
        for value, mid in zip(parent.beta, merit["m_beta"]))
    rows, winners = [], []
    for j in range(K):
        winner = 0
        for v in range(1, V):
            if b.cmp(merit["m_B"][j][v], merit["m_B"][j][winner]) < 0:
                winner = v
        winners.append(winner)
        row = list(parent.B[j])
        moved = []
        for v in range(V):
            if v == winner:
                continue
            available = b.sub(parent.B[j][v], parent.delta)
            grid_amount = b.mul(
                b.mul(plan["eta"], available), b.fraction(plan["Q_B"]))
            ticks = b.floor(grid_amount)
            amount = b.div(b.fraction(ticks), b.fraction(plan["Q_B"]))
            row[v] = b.sub(parent.B[j][v], amount)
            moved.append(amount)
        row[winner] = b.add(parent.B[j][winner], b.total(moved))
        rows.append(tuple(row))
    candidate = Field(parent.H, beta, tuple(rows), parent.T,
                      parent.sigma, parent.nu, parent.delta)
    return {
        "status": "proposal", "candidate": candidate, "parent": parent,
        "plan": plan, "statistics": result, "merit": merit,
        "winners": tuple(winners), "minimum_gain": plan["d0"],
        "accepted_by_producer": False, "stored_bytes_authenticated": False,
        "budget": b.record(),
    }
