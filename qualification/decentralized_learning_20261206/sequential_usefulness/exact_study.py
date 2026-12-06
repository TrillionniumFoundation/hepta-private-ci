"""Exact finite-law checks for a conditional useful-improvement certificate.

No model fits, draws, private trajectories, or chain credit are produced.
Probabilities and threshold comparisons use rational arithmetic throughout.
"""

import argparse
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path
import resource
import time


CASES = (
    ("zero_margin_null", Fraction(0), Fraction(1, 2), "null"),
    ("quarter_margin_null", Fraction(1, 4), Fraction(5, 8), "null"),
    ("zero_margin_small_gain", Fraction(0), Fraction(3, 5), "alternative"),
    ("zero_margin_large_gain", Fraction(0), Fraction(4, 5), "alternative"),
    ("quarter_margin_large_gain", Fraction(1, 4), Fraction(4, 5), "alternative"),
)
STRATEGIES = {
    "fixed_half": (Fraction(1, 2),),
    "equal_mixture": (Fraction(1, 8), Fraction(1, 4), Fraction(1, 2)),
}
ALPHA = Fraction(1, 20)
HORIZON = 120


def rational(value):
    return {
        "numerator": str(value.numerator),
        "denominator": str(value.denominator),
        "display_decimal": float(value),
    }


def wealth(n, successes, margin, bets):
    terms = []
    for bet in bets:
        positive = 1 + bet * (1 - margin) / (1 + margin)
        negative = 1 - bet
        terms.append(positive**successes * negative**(n - successes))
    return sum(terms, Fraction(0)) / len(terms)


def first_crossing(margin, probability_positive, bets, horizon, alpha):
    """Aggregate unabsorbed paths by (time, successes), retaining exact mass.

    For p=a/b the integer mass at time n has common denominator b**n.
    Absorbed mass is carried forward by multiplication by b, not counted again.
    The fixed mixture wealth depends only on n and successes, so aggregation
    does not merge distinct future wealth states or forget earlier crossings.
    """
    a, b = probability_positive.numerator, probability_positive.denominator
    alive = {0: 1}
    absorbed = 0
    first = []
    threshold = 1 / alpha
    counts = 0
    for n in range(1, horizon + 1):
        arrived = {}
        for successes, count in alive.items():
            arrived[successes] = arrived.get(successes, 0) + count * (b - a)
            arrived[successes + 1] = arrived.get(successes + 1, 0) + count * a
        alive = {}
        fresh_hit = 0
        for successes, count in arrived.items():
            counts += 1
            if wealth(n, successes, margin, bets) >= threshold:
                fresh_hit += count
            else:
                alive[successes] = count
        absorbed = absorbed * b + fresh_hit
        assert absorbed + sum(alive.values()) == b**n
        first.append({"n": n, "first_crossing_mass": rational(Fraction(fresh_hit, b**n))})
    hit = Fraction(absorbed, b**horizon)
    assert sum(
        (Fraction(int(row["first_crossing_mass"]["numerator"]), int(row["first_crossing_mass"]["denominator"]))
         for row in first), Fraction(0)
    ) == hit
    return hit, first, counts


def exhaustive_prefix(margin, probability_positive, bets, horizon, alpha):
    """A separate path enumerator checks the aggregated recurrence at n=12."""
    total = Fraction(0)
    a = probability_positive
    for path in range(1 << horizon):
        capital = [Fraction(1) for _ in bets]
        mass = Fraction(1)
        hit = False
        for t in range(horizon):
            positive = (path >> t) & 1
            difference = Fraction(1 if positive else -1)
            mass *= a if positive else 1 - a
            for j, bet in enumerate(bets):
                capital[j] *= 1 + bet * (difference - margin) / (1 + margin)
            hit |= sum(capital, Fraction(0)) / len(capital) >= 1 / alpha
        if hit:
            total += mass
    return total


def execute(output):
    output.mkdir(parents=True, exist_ok=False)
    started = time.time()
    monotonic = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_SELF)
    source = Path(__file__).read_bytes()
    protocol = Path(__file__).with_name("PROTOCOL.json").read_bytes()
    intent = {
        "schema": "hepta.sequential-usefulness.exact-intent.v1",
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "protocol_sha256": hashlib.sha256(protocol).hexdigest(),
        "started_unix_seconds": started,
        "random_draws": 0,
        "model_forwards": 0,
        "model_fits": 0,
        "provider_calls": 0,
        "actual_reward_issued": False,
    }
    (output / "INTENT.json").write_text(json.dumps(intent, indent=2) + "\n")
    rows = []
    prefix_checks = []
    original_null_hit = None
    for name, margin, probability_positive, role in CASES:
        for strategy, bets in STRATEGIES.items():
            hit, first, states = first_crossing(margin, probability_positive, bets, HORIZON, ALPHA)
            expected_one_step = [
                probability_positive * (1 + bet * (1 - margin) / (1 + margin))
                + (1 - probability_positive) * (1 - bet)
                for bet in bets
            ]
            if role == "null":
                assert all(value == 1 for value in expected_one_step)
                assert hit <= ALPHA
            if name == "zero_margin_null" and strategy == "fixed_half":
                original_null_hit = hit
            row = {
                "case": name, "role": role, "strategy": strategy,
                "delta": rational(margin), "p_positive": rational(probability_positive),
                "true_mean_difference": rational(2 * probability_positive - 1),
                "alpha": rational(ALPHA), "horizon": HORIZON,
                "bet_fractions": [rational(x) for x in bets],
                "component_factor_expectations": [rational(x) for x in expected_one_step],
                "crossing_probability": rational(hit),
                "first_crossing": first, "aggregated_states_evaluated": states,
            }
            rows.append(row)
            # Validate both margins and both strategies with an independent
            # complete enumeration. Alternatives add no new transition logic.
            if role == "null":
                dp_hit, _, _ = first_crossing(margin, probability_positive, bets, 12, ALPHA)
                brute_hit = exhaustive_prefix(margin, probability_positive, bets, 12, ALPHA)
                assert dp_hit == brute_hit
                prefix_checks.append({"case": name, "strategy": strategy,
                                      "horizon": 12, "enumerated_paths": 4096,
                                      "exact_probability": rational(dp_hit), "equal": True})
    peeking_n = 20
    # Invalid rule: after seeing D, bet 1 for +1 and 0 for -1. Capital = 2**successes.
    peeking_hit = Fraction(sum(math.comb(peeking_n, k) for k in range(5, peeking_n + 1)), 2**peeking_n)
    assert peeking_hit > Fraction(99, 100)
    # Independent whole streams form a specific counterexample to resetting alpha.
    reset_streams = 20
    reset_hit = 1 - (1 - original_null_hit)**reset_streams
    bank_sum = sum((ALPHA / (j * (j + 1)) for j in range(1, reset_streams + 1)), Fraction(0))
    assert bank_sum == ALPHA * reset_streams / (reset_streams + 1)
    assert bank_sum < ALPHA
    assert reset_hit > ALPHA
    result = {
        "schema": "hepta.sequential-usefulness.exact-results.v1",
        "intent": intent, "valid_rows": rows,
        "independent_prefix_checks": prefix_checks,
        "invalid_peeking_control": {
            "rule": "lambda_t = 1 if current D_t is +1, else 0 (not predictable)",
            "null_p_positive": rational(Fraction(1, 2)), "horizon": peeking_n,
            "nominal_alpha": rational(ALPHA), "factor_expectation_under_null": rational(Fraction(3, 2)),
            "crossing_probability": rational(peeking_hit),
        },
        "invalid_reset_control": {
            "independent_streams": reset_streams, "within_stream_horizon": HORIZON,
            "same_alpha_each_stream": rational(ALPHA),
            "single_stream_crossing_probability": rational(original_null_hit),
            "at_least_one_false_certificate_probability": rational(reset_hit),
        },
        "conditional_lifetime_bank": {
            "allocation": "alpha_j = alpha_total / (j*(j+1)), j starts at 1",
            "first_20_allocations_sum": rational(bank_sum),
            "infinite_sum": rational(ALPHA),
            "claim": "conditional union bound; not a simulation or host/chain implementation",
        },
    }
    (output / "RESULTS.json").write_text(json.dumps(result, indent=2) + "\n")
    after = resource.getrusage(resource.RUSAGE_SELF)
    execution = {
        "completed": True, "wall_seconds": time.perf_counter() - monotonic,
        "cpu_user_seconds": after.ru_utime - before.ru_utime,
        "cpu_system_seconds": after.ru_stime - before.ru_stime,
        "max_rss_platform_units": after.ru_maxrss,
        "candidate_rows": len(rows), "prefix_full_paths": 4 * 4096,
        "random_draws": 0, "model_forwards": 0, "model_fits": 0,
    }
    (output / "EXECUTION.json").write_text(json.dumps(execution, indent=2) + "\n")
    print(json.dumps({"execution": execution, "rows": [
        {k: row[k] for k in ("case", "strategy", "crossing_probability")}
        for row in rows
    ], "peeking": rational(peeking_hit), "reset": rational(reset_hit)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    execute(parser.parse_args().output)
