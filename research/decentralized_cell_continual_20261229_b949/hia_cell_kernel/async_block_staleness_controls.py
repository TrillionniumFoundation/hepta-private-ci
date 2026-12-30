#!/usr/bin/env python3
"""Exact controls for stale proposals on a fixed synthetic SPD quadratic.

No original datasets, model forwards, owner adoption or native Q24 execution.
"""
import hashlib
import json
import random
import sys
import time
from fractions import Fraction as F
from pathlib import Path

def transpose(a):
    return [list(row) for row in zip(*a)]


def multiply(a, b):
    bt = transpose(b)
    return [[sum((u * v for u, v in zip(row, col)), F(0)) for col in bt] for row in a]


def add(a, b, scale=F(1)):
    return [[u + scale * v for u, v in zip(ar, br)] for ar, br in zip(a, b)]


def inner(a, b):
    return sum((u * v for ar, br in zip(a, b) for u, v in zip(ar, br)), F(0))


def solve(a, b):
    """Exact elimination, independent of the direct objective implementation."""
    n, outputs = len(a), len(b[0])
    aug = [list(ar) + list(br) for ar, br in zip(a, b)]
    for col in range(n):
        pivot = next(i for i in range(col, n) if aug[i][col])
        aug[col], aug[pivot] = aug[pivot], aug[col]
        denom = aug[col][col]
        aug[col] = [v / denom for v in aug[col]]
        for row in range(n):
            if row != col:
                factor = aug[row][col]
                aug[row] = [v - factor * u for v, u in zip(aug[row], aug[col])]
    return [row[n:n + outputs] for row in aug]



def objective(a, b, w):
    return inner(w, multiply(a, w)) / 2 - inner(b, w)


def gradient(a, b, w):
    return add(multiply(a, w), b, F(-1))


def proposal(a, b, current, blocks, old_points):
    g = gradient(a, b, current)
    delta = [[F(0)] for _ in current]
    t = e = epsilon2 = F(0)
    for ids, old in zip(blocks, old_points):
        diagonal = [[a[i][j] for j in ids] for i in ids]
        old_g = gradient(a, b, old)
        step = solve(diagonal, [[-old_g[i][0]] for i in ids])
        error = [[g[i][0] - old_g[i][0]] for i in ids]
        t += inner(step, multiply(diagonal, step))
        e += inner(error, step)
        epsilon2 += inner(error, solve(diagonal, error))
        for i, value in zip(ids, step):
            delta[i] = value
    s = inner(delta, multiply(a, delta))
    assert inner(g, delta) == -t + e
    assert e * e <= t * epsilon2
    assert s <= len(blocks) * t
    assert (t == 0 and s == 0) or (t > 0 and s > 0)
    return dict(delta=delta, t=t, e=e, s=s, epsilon2=epsilon2, k=len(blocks))


def choose_step(p):
    if p["t"] == 0:
        return None, 0, "zero_direction"
    if p["e"] >= p["t"]:
        return None, 0, "non_descent"
    eta = F(1, 2 * p["k"])
    for halves in range(65):
        if eta * p["k"] * p["t"] <= p["t"] - p["e"]:
            mode = "epsilon" if p["epsilon2"] <= p["t"] / 4 else "current_e"
            return eta, halves, mode
        if halves < 64:
            eta /= 2
    return None, 64, "step_budget"


def apply_checked(a, b, current, p, eta, mode):
    following = add(current, p["delta"], eta)
    change = objective(a, b, following) - objective(a, b, current)
    assert change == -eta * (p["t"] - p["e"]) + eta * eta * p["s"] / 2
    assert change < 0
    assert eta * p["s"] < 2 * (p["t"] - p["e"])
    bound = -p["t"] / (8 * p["k"]) if mode == "epsilon" else -eta * (p["t"] - p["e"]) / 2
    assert change <= bound
    return following

def main():
    started = time.perf_counter()
    rng = random.Random(2026123013)
    counts = dict(
        seed_descent_steps=0, warmup_descent_steps=0, proposals=0,
        heterogeneous_age_proposals=0, non_descent_rejections=0,
        zero_direction_rejections=0, step_budget_rejections=0,
        refreshes=0, stationary_refresh_noops=0, accepted_updates=0,
        accepted_without_refresh=0, accepted_after_refresh=0,
        strict_descent_updates=0, fixed_epsilon_steps=0, current_e_steps=0,
        dyadic_halvings=0, max_snapshot_age=0,
        direction_evaluations=0, proposal_checks=0, accepted_step_checks=0,
    )
    def evaluated(a, b, current, blocks, old_points):
        value = proposal(a, b, current, blocks, old_points)
        counts["direction_evaluations"] += 1
        counts["proposal_checks"] += 4
        return value

    summaries = []
    for case in range(24):
        width = 2 + case % 5
        m = min(width, 2 + case % 2)
        blocks = [list(range(i, width, m)) for i in range(m)]
        factors = [[F(rng.randint(-2, 2)) for _ in range(width)] for _ in range(width + 2)]
        a = multiply(transpose(factors), factors)
        for i in range(width):
            a[i][i] += F(1 + case % 3, 2)
        center = [[F(rng.randint(-3, 3), 3)] for _ in range(width)]
        offset = [[F(rng.randint(-3, 3), 2)] for _ in range(width)]
        if not any(row[0] for row in offset):
            offset[0][0] = F(1)
        b = multiply(a, center)
        old = add(center, offset, F(-2))
        newton = add(center, old, F(-1))
        current = add(old, newton, F(3, 2))
        assert multiply(a, newton) == [[-v[0]] for v in gradient(a, b, old)]
        assert objective(a, b, current) < objective(a, b, old)
        counts["seed_descent_steps"] += 1
        history = [old, current]
        initial_gap = objective(a, b, current) - objective(a, b, center)
        for _ in range(3):
            p = evaluated(a, b, current, blocks, [current for _ in blocks])
            eta, _, mode = choose_step(p)
            assert eta is not None
            current = apply_checked(a, b, current, p, eta, mode)
            counts["warmup_descent_steps"] += 1
            counts["accepted_step_checks"] += 4
            history.append(current)
        before_case = counts.copy()
        case_max_age = 0
        for attempt in range(12):
            active = blocks[:-1] if attempt % 5 == 2 and m > 1 else blocks
            k = len(active)
            if attempt == 0:
                ages = [len(history) - 1] * k
            elif attempt % 4 == 0:
                ages = [0] * k
            else:
                ages = [(case + attempt + j) % len(history) for j in range(k)]
            counts["proposals"] += 1
            counts["heterogeneous_age_proposals"] += int(len(set(ages)) > 1)
            counts["max_snapshot_age"] = max(counts["max_snapshot_age"], *ages)
            case_max_age = max(case_max_age, *ages)
            p = evaluated(a, b, current, active, [history[-1 - age] for age in ages])
            eta, halves, mode = choose_step(p)
            refreshed = eta is None
            if refreshed:
                reason = dict(non_descent="non_descent_rejections",
                              zero_direction="zero_direction_rejections",
                              step_budget="step_budget_rejections")[mode]
                counts[reason] += 1
                counts["refreshes"] += 1
                unchanged = [row[:] for row in current]
                p = evaluated(a, b, current, active, [current for _ in active])
                assert current == unchanged
                eta, halves, mode = choose_step(p)
                if eta is None:
                    assert mode == "zero_direction"
                    counts["stationary_refresh_noops"] += 1
                    continue
            counts["dyadic_halvings"] += halves
            current = apply_checked(a, b, current, p, eta, mode)
            counts["accepted_step_checks"] += 4
            counts["accepted_updates"] += 1
            counts["strict_descent_updates"] += 1
            counts["accepted_after_refresh" if refreshed else "accepted_without_refresh"] += 1
            counts["fixed_epsilon_steps" if mode == "epsilon" else "current_e_steps"] += 1
            history.append(current)
        final_gap = objective(a, b, current) - objective(a, b, center)
        assert 0 <= final_gap < initial_gap
        summaries.append(dict(
            case=case, width=width, total_blocks=m, max_snapshot_age=case_max_age,
            initial_gap=str(initial_gap), final_gap=str(final_gap),
            accepted=counts["accepted_updates"] - before_case["accepted_updates"],
            rejected=counts["refreshes"] - before_case["refreshes"],
            refreshed_updates=counts["accepted_after_refresh"] - before_case["accepted_after_refresh"],
        ))
    assert counts["accepted_updates"] + counts["stationary_refresh_noops"] == counts["proposals"]
    assert counts["accepted_updates"] == counts["strict_descent_updates"]
    assert counts["accepted_without_refresh"] + counts["accepted_after_refresh"] == counts["accepted_updates"]
    assert counts["non_descent_rejections"] >= 24
    assert counts["heterogeneous_age_proposals"] > 0
    a, b, current = [[F(1)]], [[F(0)]], [[F(1)]]
    stale = proposal(a, b, current, [[0]], [[[F(-1)]]])
    assert choose_step(stale)[2] == "non_descent"
    positive_steps = [F(1, 1024), F(1, 2), F(1), F(2), F(10)]
    for eta in positive_steps:
        wrong = add(current, stale["delta"], eta)
        change = objective(a, b, wrong) - objective(a, b, current)
        assert change == eta + eta * eta / 2 > 0
    zero = proposal(a, b, current, [[0]], [[[F(0)]]])
    assert choose_step(zero)[2] == "zero_direction"
    fresh = proposal(a, b, current, [[0]], [current])
    eta, _, mode = choose_step(fresh)
    refreshed = apply_checked(a, b, current, fresh, eta, mode)
    tiny = [[F(1, 1 << 70)]]
    limited = proposal(a, b, tiny, [[0]], [[[F(1)]]])
    assert limited["e"] < limited["t"]
    assert choose_step(limited) == (None, 64, "step_budget")
    limited_fresh = proposal(a, b, tiny, [[0]], [tiny])
    limited_eta, _, limited_mode = choose_step(limited_fresh)
    assert limited_eta is not None
    limited_result = apply_checked(a, b, tiny, limited_fresh, limited_eta, limited_mode)
    witnesses = dict(
        positive_direction_exhausts_finite_step_budget=dict(
            current=str(tiny[0][0]), stale="1", T=str(limited["t"]),
            E=str(limited["e"]), S=str(limited["s"]),
            strict_descent_direction_exists=True,
            decision="refresh_after_64_halvings", old_edit_applied=False,
            refreshed_eta=str(limited_eta), refreshed_current=str(limited_result[0][0]),
            refreshed_loss_change=str(objective(a, b, limited_result) - objective(a, b, tiny)),
        ),
        opposite_scalar=dict(
            current="1", stale="-1", delta="1",
            T=str(stale["t"]), E=str(stale["e"]), S=str(stale["s"]),
            epsilon_squared=str(stale["epsilon2"]),
            decision="rejected_without_applying",
            change_for_any_positive_eta="eta + eta^2/2 > 0",
            additional_exact_positive_steps_checked=[str(x) for x in positive_steps],
        ),
        zero_old_gradient=dict(
            current="1", stale="0", delta=str(zero["delta"][0][0]),
            decision="zero_direction_requires_refresh",
            refreshed_eta=str(eta), refreshed_current=str(refreshed[0][0]),
            refreshed_loss_change=str(objective(a, b, refreshed) - objective(a, b, current)),
            counted_as_original_useful_update=False,
        ),
    )
    result = dict(
        schema="hepta.async-block-staleness-controls.v1",
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        source_commit=sys.argv[2] if len(sys.argv) > 2 else None,
        arithmetic="fractions.Fraction; all decisions and assertions are exact",
        synthetic_spd_cases=24, main_proposals_per_case=12,
        snapshot_history="one verified descending Newton overshoot, then three fresh warmups and actual accepted updates",
        step_rule="1/(2k); halve until eta*k*T <= T-E, at most 64 halvings; reject/refresh otherwise",
        counts_scope="24 cases including seed/warmups where named; separate witnesses are not added to these counters",
        counts=counts, witnesses=witnesses, case_summaries=summaries,
        elapsed_seconds=time.perf_counter() - started,
        scope=dict(
            original_data_fits=0, model_forwards=0, heldout_predictions=0,
            native_q24_runs=0, owner_publications=0, owner_adoptions=0,
            rewards_or_settlements=0, unknown_job_interactions=0,
            mathematical_quadratic_reference_only=True,
            universal_statement_evidence="analytic proof, not finite controls",
        ),
    )
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("ASYNC_BLOCK_STALENESS_RESULTS.json")
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(dict(source_sha256=result["source_sha256"], counts=counts,
                         elapsed_seconds=result["elapsed_seconds"])))

if __name__ == "__main__":
    main()
