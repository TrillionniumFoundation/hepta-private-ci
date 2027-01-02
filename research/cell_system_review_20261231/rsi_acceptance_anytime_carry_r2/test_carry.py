"""Focused R2 checks; no rerun of historical agent or HIA experiments."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
from random import Random

from reference import (CarryMixture, DENOMINATORS, INVALID, MAX_INVERSE_ALPHA,
                       Q, WEIGHTS, carry_step, crossed, evaluate_prefix,
                       exact_step, rsi_carry_crossing, rsi_carry_step,
                       score_lower_q16, threshold_upper_q16)


def r1_step(capitals, x, b, inverse):
    return tuple(min(4 * inverse * Q, c * (d + x - b) // d)
                 for c, d in zip(capitals, DENOMINATORS, strict=True))


def coordinate_checks():
    count = 0
    def one(s, x, b, k, inverse):
        nonlocal count
        d = DENOMINATORS[k]
        n = d + x - b
        q, r = divmod(s, d)
        assert q * n < 1 << 59 and r * n < 1 << 41
        assert q * n + r * n // d < 1 << 60
        expected = min(4 * inverse * Q * d, int(F(s * n, d)))
        assert carry_step(s, x, b, k, inverse) == expected
        assert rsi_carry_step(s, x + Q, b + Q, k, inverse) == expected
        count += 1
    for inverse in (2, 20, MAX_INVERSE_ALPHA):
        for k, d in enumerate(DENOMINATORS):
            bound = 4 * inverse * Q * d
            for s in (0, 1, d - 1, d, d + 1, Q*d - 1, Q*d, Q*d + 1,
                      bound - 1, bound):
                for x, b in ((Q, -Q), (-Q, Q), (-Q, -Q), (Q, Q),
                             (1, 0), (0, 1), (-Q, 0), (Q, 0)):
                    one(s, x, b, k, inverse)
    boundary_count = count
    rng = Random(2027010202)
    for _ in range(2048):
        inverse, k = rng.randint(2, MAX_INVERSE_ALPHA), rng.randrange(4)
        one(rng.randrange(4*inverse*Q*DENOMINATORS[k] + 1),
            rng.randint(-Q, Q), rng.randint(-Q, Q), k, inverse)
    return {"boundary_coordinates": boundary_count,
            "random_coordinates": count - boundary_count}


def crossing_and_rejections():
    checks = 0
    for inverse in (2, 20, MAX_INVERSE_ALPHA):
        caps = tuple(4 * inverse * Q * d for d in DENOMINATORS)
        cases = [((0,)*4, False, False), (caps, False, True),
                 ((0,)*4, True, True)]
        for k, bound in enumerate(caps):
            for s, expected in ((bound - 1, False), (bound, True)):
                coords = tuple(s if j == k else 0 for j in range(4))
                cases.append((coords, False, expected))
        for coords, old, expected in cases:
            total = sum(s*w for s, w in zip(coords, WEIGHTS, strict=True))
            assert total <= 1 << 60
            assert crossed(coords, inverse, old) is expected
            assert rsi_carry_crossing(*coords, inverse, int(old)) == int(expected)
            checks += 1
    assert sum(s*w for s, w in zip(caps, WEIGHTS, strict=True)) == 1 << 60
    valid = [Q*DENOMINATORS[0], Q, Q, 0, 20]
    invalid_steps = []
    for index, values in ((0, (-1, 4*20*Q*DENOMINATORS[0]+1, True)),
                          (1, (-1, 2*Q+1, 1.0)),
                          (2, (-1, 2*Q+1)),
                          (3, (-1, 4)), (4, (1, MAX_INVERSE_ALPHA+1, True))):
        for value in values:
            args = valid.copy()
            args[index] = value
            invalid_steps.append(args)
    for args in invalid_steps:
        assert rsi_carry_step(*args) == INVALID
    bad_crossings = [((0,)*4, 1, 0), ((0,)*4, 20, 2),
                     ((-1, 0, 0, 0), 20, 1)]
    for k, d in enumerate(DENOMINATORS):
        bad_crossings.append((tuple(4*20*Q*d+1 if j == k else 0
                                    for j in range(4)), 20, 1))
    for coords, inverse, flag in bad_crossings:
        assert rsi_carry_crossing(*coords, inverse, flag) == INVALID
    return {"crossing_boundaries": checks,
            "native_invalid_rejections": len(invalid_steps)+len(bad_crossings)}


def domination_checks():
    count = 0
    null_rows = []
    for inverse in (2, 20):
        leaves = [0, 0, 0]
        def visit(state, exact, old, exact_hit, old_hit, depth):
            nonlocal count
            if depth == 8:
                for i, hit in enumerate((old_hit, state.crossed, exact_hit)):
                    leaves[i] += int(hit)
                return
            for x in (-Q, Q):
                new = state.advance(x)
                e = exact_step(exact, F(x, Q), F(0))
                r1 = r1_step(old, x, 0, inverse)
                e_hit, r1_hit = exact_hit or sum(e) >= 4*inverse, old_hit or sum(r1) >= 4*inverse*Q
                for k, d in enumerate(DENOMINATORS):
                    assert d*r1[k] <= new.scaled_capitals[k]
                    assert F(new.scaled_capitals[k], Q*d) <= e[k]
                assert not r1_hit or new.crossed
                assert not new.crossed or e_hit
                count += 1
                visit(new, e, r1, e_hit, r1_hit, depth+1)
        visit(CarryMixture.start(inverse, 0), (F(1),)*4, (Q,)*4, False, False, 0)
        assert leaves[0] <= leaves[1] <= leaves[2]
        assert F(leaves[1], 256) <= F(1, inverse)
        null_rows.append({"inverse_alpha": inverse, "horizon": 8,
                          "r1_crossed_leaves": leaves[0],
                          "r2_crossed_leaves": leaves[1],
                          "exact_crossed_leaves": leaves[2], "total_leaves": 256})
    rng = Random(410862)
    random_prefixes = 0
    for threshold in (F(-1), F(-1, 3), F(0), F(1, 3), F(1)):
        b = threshold_upper_q16(threshold)
        state, exact, old = CarryMixture.start(20, b), (F(1),)*4, (Q,)*4
        for _ in range(32):
            score = F(rng.randint(-2*Q, 2*Q), 2*Q)
            x = score_lower_q16(score)
            state, exact, old = state.advance(x), exact_step(exact, score, threshold), r1_step(old, x, b, 20)
            for k, d in enumerate(DENOMINATORS):
                assert d*old[k] <= state.scaled_capitals[k] <= Q*d*exact[k]
            random_prefixes += 1
    return {"exhaustive_prefixes": count, "fractional_prefixes": random_prefixes,
            "finite_fair_null_checks": null_rows}


def interval_checks():
    exact, count = (F(1),)*4, 0
    for length in range(1, 9):
        exact = exact_step(exact, F(1, 4), F(0))
        full = [(str(i), F(1, 4), F(1, 4)) for i in range(length)]
        pending = [(key, F(-1) if key == "2" else lo, hi) for key, lo, hi in full]
        before, after = evaluate_prefix(20, F(0), pending), evaluate_prefix(20, F(0), full)
        assert before["observations"] == after["observations"] == length
        for k, d in enumerate(DENOMINATORS):
            assert before["scaled_capitals"][k] <= after["scaled_capitals"][k] <= Q*d*exact[k]
        assert after["authorizes_adoption"] is False
        count += 1
    for rows in ([("x", F(0), F(0)), ("x", F(0), F(0))],
                 [("x", F(1), F(0))]):
        try:
            evaluate_prefix(20, F(0), rows)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid interval/duplicate original unit accepted")
    return {"recovery_prefixes": count, "invalid_interval_rejections": 2}


def power_witness():
    horizon, inverse = 1 << 18, 2
    assert r1_step((Q,)*4, 1, 0, inverse) == (Q,)*4
    lower_mixture = sum(F(1) + F(Q-1, Q) *
                        (F(horizon, d) + F(horizon*(horizon-1), 2*d*d))
                        for d in DENOMINATORS) / 4
    assert lower_mixture > inverse
    state = CarryMixture.start(inverse, 0)
    for _ in range(horizon):
        previous = state
        state = state.advance(1)
        assert all(new > old for old, new in zip(previous.scaled_capitals,
                                                 state.scaled_capitals, strict=True))
        if state.crossed:
            break
    assert state.crossed and not previous.crossed
    threshold = 4*inverse*Q*(1 << 20)
    before = sum(s*w for s, w in zip(previous.scaled_capitals, WEIGHTS, strict=True))
    after = sum(s*w for s, w in zip(state.scaled_capitals, WEIGHTS, strict=True))
    assert before < threshold <= after
    return {"score_q16": 1, "threshold_q16": 0, "inverse_alpha": inverse,
            "r1_initial_state_is_exact_fixed_point": True,
            "bounded_horizon": horizon, "first_crossing": state.observations,
            "previous_scaled_capitals": previous.scaled_capitals,
            "crossing_scaled_capitals": state.scaled_capitals,
            "aligned_before": before, "aligned_after": after,
            "aligned_threshold": threshold,
            "analytic_horizon_lower_mixture": str(lower_mixture)}


def limitations_and_native_sequence():
    state = CarryMixture.start(20, 0)
    for _ in range(256):
        state = state.advance(-Q)
    assert state.scaled_capitals == (0, 0, 0, 4582)
    assert state.advance(1).scaled_capitals == state.scaled_capitals
    assert not state.crossed
    initial = CarryMixture.start(20, 0)
    assert score_lower_q16(F(1, 2*Q)) == 0
    assert initial.advance(0).scaled_capitals == initial.scaled_capitals
    assert all(c > 1 for c in exact_step((F(1),)*4, F(1, 2*Q), F(0)))
    sequence, current = [], initial
    for x in (1, 1, 1, -1, 3, -Q, Q):
        current = current.advance(x)
        sequence.append({"score_q16": x, "scaled_capitals": current.scaled_capitals,
                         "crossed": current.crossed})
    return {"negative_prefix_steps": 256, "negative_score_q16": -Q,
            "negative_prefix_scaled_capitals": state.scaled_capitals,
            "positive_score_one_remains_fixed": True,
            "subgrid_input_loss_preserved": True, "native_sequence_D20_b0": sequence}


def run():
    return {"schema": "hepta.anytime.carry-r2.reference-checks.v1",
            "coordinates": coordinate_checks(), "domain": crossing_and_rejections(),
            "domination": domination_checks(), "intervals": interval_checks(),
            "fresh_positive_witness": power_witness(),
            "limitations": limitations_and_native_sequence(),
            "source_sha256": {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                              for name in ("reference.py", "test_carry.py", "THEORY_ZH.md")},
            "agent_episodes": 0, "model_updates": 0, "production_adoptions": 0,
            "native_hia_executed_by_this_script": False}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))

