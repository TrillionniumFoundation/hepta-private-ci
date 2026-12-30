"""Exact finite corroboration of the retry-event adapter; not a live ledger."""
from __future__ import annotations

import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path

ZERO, ONE = F(0), F(1)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def gain(q, p, k, v):
    return max(ZERO, q + p - 1) - k * q - v


def event_cap(k, v):
    require(k >= 0 and v >= 0, "NONNEGATIVE_COSTS")
    if k + v >= 1:
        return ONE
    a, b = 1 + v, 1 - k
    return a * a / (4 * b) if a <= 2 * b else k + v


def witness(k, v):
    if k + v >= 1:
        return ONE, ONE
    a, b = 1 + v, 1 - k
    q = min(ONE, a / (2 * b))
    return q, min(ONE, a - b * q)


def minimal_overlap_coupling(q, p):
    both = max(ZERO, q + p - 1)
    # A-fail/B-success; A-fail/B-fail; A-success/B-success; neither.
    mass = (both, q - both, p - both, 1 - q - p + both)
    assert min(mass) >= 0 and sum(mass) == 1
    assert mass[0] + mass[1] == q and mass[0] + mass[2] == p
    return mass


def wire(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


def check_caps():
    counts = dict(cost_pairs=0, null_equivalence=0, null_event_bounds=0,
                  exact_extrema=0, sharp_witnesses=0, factors=0,
                  expected_factors=0, normalized_scores=0)
    grid = [F(i, 24) for i in range(25)]
    for k, v in itertools.product((F(i, 8) for i in range(13)),
                                   (F(i, 8) for i in range(9))):
        counts["cost_pairs"] += 1
        m = event_cap(k, v)
        assert F(1, 4) <= m <= 1
        for q, p in itertools.product(grid, repeat=2):
            null = gain(q, p, k, v) <= 0
            if k + v < 1:
                assert null == (p <= min(ONE, 1 + v - (1 - k) * q))
                counts["null_equivalence"] += 1
            if null:
                assert q * p <= m
                counts["null_event_bounds"] += 1
        if k + v < 1:
            b = 1 - k
            candidate_q = {ZERO, ONE, min(ONE, v / b), min(ONE, (1 + v) / (2 * b))}
            assert max(q * min(ONE, 1 + v - b * q) for q in candidate_q) == m
        else:
            assert m == 1 and gain(ONE, ONE, k, v) <= 0
        counts["exact_extrema"] += 1
        q, p = witness(k, v)
        coupling = minimal_overlap_coupling(q, p)
        assert q * p == m and gain(q, p, k, v) <= 0
        assert coupling[0] - k * q - v == gain(q, p, k, v)
        if k + v <= 1:
            assert gain(q, p, k, v) == 0
        counts["sharp_witnesses"] += 1
        scale = max(m, 1 - m)
        for z in (ZERO, ONE):
            assert -1 <= (z - m) / scale <= 1
            counts["normalized_scores"] += 1
        for fraction in (ZERO, F(1, 4), F(1, 2), ONE):
            bet = fraction / m
            factors = [1 + bet * (z - m) for z in (ZERO, ONE)]
            assert min(factors) >= 0
            counts["factors"] += 2
            for prob in (ZERO, m / 2, m):
                expectation = (1 - prob) * factors[0] + prob * factors[1]
                assert expectation <= 1
                assert expectation == 1 + bet * (prob - m)
                counts["expected_factors"] += 1
    boundaries = []
    for v in (ZERO, F(1, 4), F(1, 2), F(3, 4)):
        k = (1 - v) / 2
        assert event_cap(k, v) == k + v == (1 + v)**2 / (4 * (1 - k))
        boundaries.append(dict(k=k, v=v, cap=event_cap(k, v), branch="equal"))
    for k, v in ((F(1, 4), F(749, 1000)), (F(1, 4), F(3, 4)),
                 (F(1, 4), F(751, 1000)), (ONE, ZERO), (F(3, 2), ZERO)):
        boundaries.append(dict(k=k, v=v, cap=event_cap(k, v), branch="unit-cost"))
    assert event_cap(F(1, 4), ZERO) == F(1, 3)
    assert event_cap(ZERO, ZERO) == F(1, 4)
    return dict(counts=counts, boundaries=boundaries)


CONFIGS = ((ZERO, ZERO), (F(1, 4), ZERO),
           (F(1, 2), ZERO), (F(1, 2), F(1, 8)))


def policy(kind, history):
    if kind in ("fixed_full", "fixed_half"):
        m = F(1, 3)
        return m, m, (ONE if kind == "fixed_full" else F(1, 2)) / m
    # All decisions depend on completed earlier events only.
    t, count = len(history), sum(history)
    k, v = CONFIGS[(t + 2 * count) % len(CONFIGS)]
    m = event_cap(k, v)
    prob = m / 2 if kind == "adaptive_strict" and count % 2 else m
    q, p = witness(k, v)
    p *= prob / m
    assert q * p == prob and gain(q, p, k, v) <= 0
    fraction = (F(1, 4), F(1, 2), ONE)[(t + count) % 3]
    return m, prob, fraction / m


def exact_tree(kind, depth=12):
    alphas = (F(1, 20), F(1, 4))
    # History, path probability, current wealth, first-crossing flags.
    nodes = [((), ONE, ONE, (False, False))]
    expectations, crossings_by_depth = [], []
    previous, node_checks = ONE, 0
    for _ in range(depth):
        expanded = []
        for history, probability, wealth, crossed in nodes:
            m, prob, bet = policy(kind, history)
            assert 0 <= prob <= m <= 1 and 0 <= bet <= 1 / m
            factors = tuple(1 + bet * (z - m) for z in (ZERO, ONE))
            assert min(factors) >= 0
            assert (1 - prob) * factors[0] + prob * factors[1] <= 1
            node_checks += 1
            for z in (0, 1):
                mass = probability * (prob if z else 1 - prob)
                new_wealth = wealth * factors[z]
                seen = tuple(old or new_wealth >= 1 / a
                             for old, a in zip(crossed, alphas))
                expanded.append((history + (z,), mass, new_wealth, seen))
        nodes = expanded
        assert sum(row[1] for row in nodes) == 1
        expectation = sum(row[1] * row[2] for row in nodes)
        assert expectation <= previous
        if kind != "adaptive_strict":
            assert expectation == 1
        previous = expectation
        expectations.append(expectation)
        crossings = tuple(sum(row[1] for row in nodes if row[3][j])
                          for j in range(len(alphas)))
        assert all(prob <= alpha for prob, alpha in zip(crossings, alphas))
        crossings_by_depth.append(crossings)
    if kind == "fixed_full":
        assert crossings_by_depth[-1] == (F(1, 27), F(1, 9))
    return dict(kind=kind, depth=depth, leaves=len(nodes), node_checks=node_checks,
                alpha=alphas, expected_wealth_by_depth=expectations,
                first_crossing_probability_by_depth=crossings_by_depth)


def negative_controls():
    k, v, m = F(1, 4), ZERO, F(1, 3)
    q, p, overlap = F(2, 3), F(1, 2), F(1, 2)
    mass = (overlap, q - overlap, p - overlap, 1 - q - p + overlap)
    assert sum(mass) == 1 and min(mass) >= 0
    assert gain(q, p, k, v) == 0 and overlap > m and 3 * overlap > 1
    replay_crossing = q * p
    assert replay_crossing == F(1, 3) > F(1, 20)
    gains = (F(3, 4),) * 3 + (F(-1, 4),) * 9
    assert sum(gains) == 0 and 3**3 >= 20
    after_bet_mean = (1 - m) + 3 * m
    max_mean = 3 * (1 - (1 - m)**2)
    restart_crossing = 1 - (1 - m**3)**2
    assert after_bet_mean == max_mean == F(5, 3)
    assert restart_crossing == F(53, 729) > F(1, 20)
    positive, negative = (ONE, F(3, 10)), (F(2, 3), F(9, 20))
    pos_gain, neg_gain = (gain(*pair, k, v) for pair in (positive, negative))
    assert pos_gain == F(1, 20) and neg_gain == F(-1, 20)
    z_pos, z_neg = (a * b for a, b in (positive, negative))
    assert z_pos == z_neg == F(3, 10)
    pos_coupling, neg_coupling = (minimal_overlap_coupling(*pair)
                                 for pair in (positive, negative))
    assert pos_coupling[0] - k * positive[0] == pos_gain
    assert neg_coupling[0] - k * negative[0] == neg_gain
    law_checks = 0
    for bits in itertools.product((0, 1), repeat=6):
        n = sum(bits)
        assert z_pos**n * (1 - z_pos)**(6 - n) == z_neg**n * (1 - z_neg)**(6 - n)
        law_checks += 1
    return dict(
        same_task_pairing=dict(q=q, p=p, conservative_gain=ZERO, event_probability=overlap,
            event_cap=m, factor_expectation=3 * overlap, actual_coupled_gain=overlap - k * q),
        replay_old_pair=dict(crossing_probability_at_3=replay_crossing, alpha=F(1, 20)),
        average_null=dict(gains=gains, total=sum(gains), first_crossing=3,
            crossing_probability=ONE, final_gain=gains[-1]),
        outcome_selected_bet=dict(factor_expectation=after_bet_mean),
        selected_maximum=dict(wealth_expectation=max_mean),
        free_restart=dict(two_disjoint_three_step_blocks=restart_crossing,
            valid_no_restart_crossing=F(1, 27), alpha=F(1, 20)),
        z_only_nonidentifiability=dict(positive_qp=positive, negative_qp=negative,
            positive_gain=pos_gain, negative_gain=neg_gain, common_bernoulli_parameter=z_pos,
            positive_coupling=pos_coupling, negative_coupling=neg_coupling,
            exact_length_six_law_checks=law_checks))


def main():
    require(__debug__, "PYTHON_OPTIMIZATION_FORBIDDEN")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), "CREATE_ONLY_OUTPUT")
    base = Path(__file__).resolve().parent
    pinned = {}
    for name in ("PROTOCOL.md", "PROTOCOL_ADDENDUM.md", "SOURCE_MANIFEST.json", "check.py"):
        raw = (base / name).read_bytes()
        pinned[name] = dict(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    result = dict(schema="r17-conditional-retry-event-math-v1", passed=True,
        new_user_or_model_samples=0, scope="finite exact corroboration; no production integration",
        sources=pinned, cap_checks=check_caps(),
        trees=[exact_tree(kind) for kind in
               ("fixed_full", "fixed_half", "adaptive_boundary", "adaptive_strict")],
        negative_controls=negative_controls())
    with args.output.open("x") as stream:
        json.dump(wire(result), stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(dict(passed=True, output=str(args.output),
        cap_checks=result["cap_checks"]["counts"],
        exact_tree_nodes=sum(t["node_checks"] for t in result["trees"])), sort_keys=True))


if __name__ == "__main__":
    main()
