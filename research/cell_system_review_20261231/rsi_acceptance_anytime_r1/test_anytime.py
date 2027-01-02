"""Exact optional-stopping enumeration and conservative-arithmetic checks."""
from fractions import Fraction
from math import comb
import json
import random
import time

from reference import (
    BET_SHIFTS, MAX_INVERSE_ALPHA, Q, ExactMixture, FixedMixture,
    evaluate_prefix, inverse_error_budget, score_lower_q16, step_q16,
    threshold_upper_q16,
)


def null_crossing_probability(horizon, inverse_alpha, repeated_fixed_n=False):
    """Exact fair +/-1 null, grouping paths by surviving prefix counts.

    The comparator repeatedly applies a valid one-sided exact binomial test
    at its unadjusted fixed-sample level; its multiple-look use is invalid.
    """
    plus = [[((1 << (k + 1)) + 1) ** i for i in range(horizon + 1)]
            for k in BET_SHIFTS]
    minus = [[((1 << (k + 1)) - 1) ** i for i in range(horizon + 1)]
             for k in BET_SHIFTS]
    surviving = {0: 1}
    absorbed = 0
    visited = 0
    for n in range(1, horizon + 1):
        next_counts = {}
        absorbed *= 2
        tails = [0] * (n + 2)
        if repeated_fixed_n:
            for p in range(n, -1, -1):
                tails[p] = tails[p + 1] + comb(n, p)
        for positives, count in surviving.items():
            for p in (positives, positives + 1):
                visited += 1
                if repeated_fixed_n:
                    crossing = tails[p] * inverse_alpha <= (1 << n)
                else:
                    evidence_num = sum(
                        (plus[k][p] * minus[k][n - p]) << ((3 - k) * n)
                        for k in BET_SHIFTS
                    )
                    crossing = evidence_num >= (4 * inverse_alpha) << (4 * n)
                if crossing:
                    absorbed += count
                else:
                    next_counts[p] = next_counts.get(p, 0) + count
        surviving = next_counts
        assert absorbed + sum(surviving.values()) == (1 << n)
    return Fraction(absorbed, 1 << horizon), visited


def check_exhaustive_prefixes(horizon=12):
    """Visit every +/-1 prefix, checking rounding against exact products."""
    count = 0
    for inverse_alpha in (2, 20):
        stack = [(FixedMixture.start(inverse_alpha, 0),
                  ExactMixture.start(inverse_alpha, Fraction(0)))]
        while stack:
            fixed, exact = stack.pop()
            assert all(Fraction(c, Q) <= e for c, e in
                       zip(fixed.capitals, exact.capitals, strict=True))
            assert not fixed.crossed or exact.crossed
            count += 1
            if fixed.observations < horizon:
                for sign in (-1, 1):
                    stack.append((fixed.advance(sign * Q),
                                  exact.advance(Fraction(sign))))
    return count


def check_boundaries_and_intervals():
    checks = 0
    rng = random.Random(470102)
    for inverse_alpha in (2, 40, MAX_INVERSE_ALPHA):
        cap = 4 * inverse_alpha * Q
        for _ in range(300):
            score = rng.randint(-Q, Q)
            threshold = rng.randint(-Q, Q)
            capitals = tuple(rng.randint(0, cap) for _ in BET_SHIFTS)
            actual = step_q16(capitals, score, threshold, inverse_alpha)
            for k, (capital, result) in enumerate(zip(capitals, actual, strict=True)):
                denominator = 1 << (17 + k)
                product = capital * (denominator + score - threshold)
                assert 0 <= product < (1 << 59)
                expected = min(Fraction(cap), Fraction(product, denominator))
                assert result == expected.numerator // expected.denominator
                checks += 1
    for score in (-Q, 0, Q):
        for threshold in (-Q, 0, Q):
            for inverse_alpha in (2, MAX_INVERSE_ALPHA):
                cap = 4 * inverse_alpha * Q
                for capitals in ((0,) * 4, (Q,) * 4, (cap,) * 4):
                    values = step_q16(capitals, score, threshold, inverse_alpha)
                    assert all(0 <= c <= cap for c in values)
                    assert sum(values) <= (1 << 40)
                    checks += 1
    low, high = Fraction(-1, 3), Fraction(1, 3)
    assert Fraction(score_lower_q16(low), Q) <= low
    assert Fraction(threshold_upper_q16(high), Q) >= high
    rows = [(f"unit-{i}", Fraction(1), Fraction(1)) for i in range(60)]
    good = evaluate_prefix(20, Fraction(0), rows)
    assert good["numerical_crossing"]
    unresolved = [(r[0], Fraction(-1), Fraction(1)) for r in rows]
    bad = evaluate_prefix(20, Fraction(0), unresolved)
    assert not bad["numerical_crossing"]
    assert good["observations"] == bad["observations"] == 60
    assert not good["authorizes_adoption"]
    complete = ExactMixture.start(20, Fraction(0))
    lower = FixedMixture.start(20, 0)
    for i in range(60):
        value = Fraction(1 if i % 5 else -1)
        observed_lower = value if i % 7 else Fraction(-1)
        complete = complete.advance(value)
        lower = lower.advance(score_lower_q16(observed_lower))
        assert all(Fraction(c, Q) <= e for c, e in
                   zip(lower.capitals, complete.capitals, strict=True))
        assert not lower.crossed or complete.crossed
        checks += 1
    assert checks == 3714
    return {
        "random_coordinate_cases": 3600,
        "boundary_state_cases": 54,
        "interval_recovery_prefix_cases": 60,
        "quantization_and_interval_examples": 6,
    }


def check_rejections_and_budget():
    invalid = [
        lambda: step_q16((Q,) * 4, Q + 1, 0, 20),
        lambda: step_q16((Q,) * 4, 0, -Q - 1, 20),
        lambda: step_q16((Q,) * 4, 0, 0, 1),
        lambda: step_q16((Q,) * 4, 0, 0, MAX_INVERSE_ALPHA + 1),
        lambda: step_q16((Q,) * 3, 0, 0, 20),
        lambda: step_q16((4 * 20 * Q + 1,) * 4, 0, 0, 20),
        lambda: step_q16((-1,) * 4, 0, 0, 20),
        lambda: step_q16((Q,) * 4, True, 0, 20),
        lambda: score_lower_q16(0.5),
        lambda: threshold_upper_q16(Fraction(2)),
        lambda: inverse_error_budget(20, 0, 1),
        lambda: inverse_error_budget(20, 1, 65),
        lambda: inverse_error_budget(20, 1000, 1),
        lambda: evaluate_prefix(20, Fraction(0), [
            ("same", Fraction(0), Fraction(1)),
            ("same", Fraction(0), Fraction(1)),
        ]),
        lambda: evaluate_prefix(20, Fraction(0), [("x", Fraction(1), Fraction(0))]),
    ]
    for attempt in invalid:
        try:
            attempt()
        except ValueError:
            continue
        raise AssertionError("invalid input accepted")
    total = sum(Fraction(1, inverse_error_budget(20, t, 2)) * 2
                for t in range(1, 101))
    assert total == Fraction(1, 20) * (1 - Fraction(1, 101))
    return len(invalid), str(total)


def run_checks():
    started = time.monotonic()
    prefix_count = check_exhaustive_prefixes()
    arithmetic_checks = check_boundaries_and_intervals()
    rejection_count, budget = check_rejections_and_budget()
    probabilities = []
    for horizon in (32, 64, 128, 256):
        evidence, states = null_crossing_probability(horizon, 20)
        repeated, repeated_states = null_crossing_probability(horizon, 20, True)
        assert evidence <= Fraction(1, 20)
        if horizon >= 64:
            assert repeated > Fraction(1, 20)
        probabilities.append({
            "horizon": horizon, "one_sided_alpha": "1/20",
            "anytime_exact_probability": str(evidence),
            "anytime_probability_display": float(evidence),
            "repeated_fixed_n_exact_probability": str(repeated),
            "repeated_fixed_n_probability_display": float(repeated),
            "anytime_prefix_transitions": states,
            "repeated_fixed_n_prefix_transitions": repeated_states,
        })
    return {
        "passed": True,
        "all_binary_prefixes_checked": prefix_count,
        "arithmetic_and_interval_cases": arithmetic_checks,
        "invalid_inputs_rejected": rejection_count,
        "first_100_rounds_spent_global_alpha": budget,
        "fair_null_optional_stopping": probabilities,
        "elapsed_seconds": time.monotonic() - started,
        "actual_agent_episodes": 0,
        "native_hia_calls": 0,
        "production_adoptions": 0,
    }


if __name__ == "__main__":
    print(json.dumps(run_checks(), indent=2, sort_keys=True))
