#!/usr/bin/env python3
"""Exact finite checks for harmonic NDU error bounds, not neural efficacy."""

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import random
import time


SEED = 2026120804


def harmonic(probabilities, values):
    if len(probabilities) != len(values) or not values:
        raise ValueError("a nonempty common support is required")
    if sum(probabilities) != 1 or min(probabilities) < 0 or min(values) <= 0:
        raise ValueError("normalized probabilities and positive values required")
    return 1 / sum(p / v for p, v in zip(probabilities, values, strict=True))


def sharp_lipschitz(lower, upper):
    if not 0 < lower <= upper:
        raise ValueError("a bounded positive operating interval is required")
    return (upper + lower) ** 2 / (4 * lower * upper)


def sharp_tv_bound(lower, upper, total_variation):
    if not 0 <= total_variation <= 1:
        raise ValueError("total variation must be between zero and one")
    return (
        upper
        * (upper - lower)
        * total_variation
        / (lower + (upper - lower) * total_variation)
    )


def probabilities(rng, count):
    weights = [rng.randrange(1, 31) for _ in range(count)]
    return [Fraction(weight, sum(weights)) for weight in weights]


def extremizers():
    records = []
    for lower, upper in [
        (Fraction(1), Fraction(1)),
        (Fraction(1), Fraction(3)),
        (Fraction(1), Fraction(9)),
        (Fraction(1, 100), Fraction(1)),
        (Fraction(3, 8), Fraction(17, 4)),
    ]:
        p = [lower / (lower + upper), upper / (lower + upper)]
        v = [lower, upper]
        value = harmonic(p, v)
        derivative_sum = value**2 * sum(
            weight / point**2 for weight, point in zip(p, v, strict=True)
        )
        bound = sharp_lipschitz(lower, upper)
        assert derivative_sum == bound
        for numerator in range(21):
            delta = Fraction(numerator, 20)
            p_tv = [Fraction(0), Fraction(1)]
            q_tv = [delta, 1 - delta]
            observed = harmonic(p_tv, v) - harmonic(q_tv, v)
            assert observed == sharp_tv_bound(lower, upper, delta)
        records.append(
            {
                "lower": lower,
                "upper": upper,
                "probabilities_at_lipschitz_extremizer": p,
                "exact_derivative_sum": derivative_sum,
                "sharp_lipschitz_constant": bound,
                "previous_valid_crude_constant": (upper / lower) ** 2,
                "tv_equalities_checked": 21,
            }
        )
    return records


def rational_domain_checks(rng, count=2048):
    for _ in range(count):
        size = rng.randrange(2, 9)
        lower = Fraction(rng.randrange(1, 10), rng.randrange(1, 20))
        upper = lower + Fraction(rng.randrange(1, 80), rng.randrange(1, 20))
        p = probabilities(rng, size)
        q = probabilities(rng, size)
        v = [lower + (upper - lower) * Fraction(rng.randrange(102), 101) for _ in p]
        w = [lower + (upper - lower) * Fraction(rng.randrange(102), 101) for _ in p]
        hpv = harmonic(p, v)
        hpw = harmonic(p, w)
        hqv = harmonic(q, v)
        lipschitz = sharp_lipschitz(lower, upper)
        derivative_sum = hpv**2 * sum(
            weight / point**2 for weight, point in zip(p, v, strict=True)
        )
        assert derivative_sum <= lipschitz
        absolute_error = max(abs(a - b) for a, b in zip(v, w, strict=True))
        assert abs(hpv - hpw) <= lipschitz * absolute_error
        delta = sum(abs(a - b) for a, b in zip(p, q, strict=True)) / 2
        assert abs(hpv - hqv) <= sharp_tv_bound(lower, upper, delta)
        ratios = [a / b for a, b in zip(v, w, strict=True)]
        assert min(ratios) <= hpv / hpw <= max(ratios)
        instant = Fraction(rng.randrange(11), 10)
        discount = Fraction(rng.randrange(1, 11), 10)
        rp = instant + discount * hpv
        rw = instant + discount * hpw
        assert min(Fraction(1), min(ratios)) <= rp / rw
        assert rp / rw <= max(Fraction(1), max(ratios))
        log_derivative_sum = sum(
            discount * hpv**2 * weight / (point * rp)
            for weight, point in zip(p, v, strict=True)
        )
        assert log_derivative_sum == discount * hpv / rp
        assert log_derivative_sum <= 1
        if instant > 0:
            assert log_derivative_sum <= discount * upper / (instant + discount * upper)
    return {"cases": count, "arithmetic": "fractions.Fraction", "status": "passed"}


def explicit_counterexamples():
    p = [Fraction(1, 2), Fraction(1, 2)]
    v = [Fraction(1), Fraction(9)]
    true_harmonic = harmonic(p, v)
    inverse_exp_mean_log_reciprocal = math.exp(
        -sum(float(weight) * math.log(1 / float(point)) for weight, point in zip(p, v))
    )
    assert true_harmonic == Fraction(9, 5)
    assert abs(inverse_exp_mean_log_reciprocal - 3) < 1e-14
    discount = Fraction(1, 2)
    original = [Fraction(1), Fraction(2)]
    perturbed = [2 * value for value in original]
    ratio_with_discount_only = (
        discount * harmonic(p, perturbed) / (discount * harmonic(p, original))
    )
    assert ratio_with_discount_only == 2
    negative_instant = Fraction(-9, 10)
    base = negative_instant + harmonic([Fraction(1)], [Fraction(1)])
    shifted = negative_instant + harmonic([Fraction(1)], [Fraction(11, 10)])
    assert shifted / base == 2
    return {
        "correct_reciprocal_mean_target": true_harmonic,
        "wrong_log_target_induces_geometric_value": inverse_exp_mean_log_reciprocal,
        "discount_less_than_one_does_not_contract_log_errors": {
            "discount": discount,
            "input_ratio": 2,
            "output_ratio": ratio_with_discount_only,
        },
        "negative_instant_can_expand_relative_error": {
            "instant": negative_instant,
            "input_ratio": Fraction(11, 10),
            "output_ratio": shifted / base,
        },
    }


def propagation_example():
    lower, upper = Fraction(1), Fraction(9)
    instant, discount = Fraction(1, 5), Fraction(4, 5)
    kappa = discount * upper / (instant + discount * upper)
    horizon = 20
    log_q_error = Fraction(1, 1000)
    log_regret_bound = 2 * log_q_error * sum(kappa**j for j in range(horizon))
    assert kappa == Fraction(36, 37)
    return {
        "scope": "conditional bound under a true uniform log-Q error premise",
        "lower": lower,
        "upper": upper,
        "instant_lower_bound": instant,
        "discount": discount,
        "log_operator_constant": kappa,
        "absolute_operator_constant": discount * sharp_lipschitz(lower, upper),
        "horizon": horizon,
        "assumed_uniform_log_Q_error": log_q_error,
        "log_policy_value_ratio_bound": float(log_regret_bound),
        "absolute_policy_regret_bound": float(upper)
        * -math.expm1(-float(log_regret_bound)),
        "calibration_or_neural_uniform_error_established": False,
    }


def encode(value):
    if isinstance(value, Fraction):
        return {
            "numerator": value.numerator,
            "denominator": value.denominator,
            "float": float(value),
        }
    raise TypeError(type(value).__name__)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).with_name("harmonic_stability_results.json"),
    )
    args = parser.parse_args()
    started = time.perf_counter()
    result = {
        "schema": "hepta.research.harmonic-stability.v1",
        "scope": "mathematical_reference_only",
        "neural_network_calls": 0,
        "training_updates": 0,
        "media_files": 0,
        "seed": SEED,
        "python_version": platform.python_version(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "exact_extremizers": extremizers(),
        "rational_checks": rational_domain_checks(random.Random(SEED)),
        "counterexamples": explicit_counterexamples(),
        "conditional_propagation_example": propagation_example(),
        "status": "passed",
    }
    result["elapsed_seconds"] = time.perf_counter() - started
    args.output.write_text(
        json.dumps(result, default=encode, indent=2, allow_nan=False) + "\n"
    )
    print(
        json.dumps(
            {
                "status": result["status"],
                "exact_cases": result["rational_checks"]["cases"],
                "extremizer_domains": len(result["exact_extremizers"]),
                "script_sha256": result["script_sha256"],
                "elapsed_seconds": result["elapsed_seconds"],
            }
        )
    )


if __name__ == "__main__":
    main()
