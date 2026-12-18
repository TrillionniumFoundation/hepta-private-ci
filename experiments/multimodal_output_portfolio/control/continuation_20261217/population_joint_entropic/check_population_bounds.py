"""Unexecuted deterministic arithmetic checks for the population-bound note.
No samples, fitted model, Rust, RNG, network, or previous experiment is used.
Decimal numbers are diagnostics, not rigorous interval endpoints.
"""
import argparse
import json
from decimal import Decimal, ROUND_CEILING, localcontext
from fractions import Fraction
from pathlib import Path


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def exact_checks():
    n, states = 1024, 16384
    gap_lower = Fraction(14, 15)
    false_radius_upper = Fraction(1, 8)
    assert n <= 1024 and states == 16384
    assert Fraction(n, states) == Fraction(1, 16)
    assert gap_lower > false_radius_upper
    # log(40)<4, hence t^2<4/(2n)<1/16^2; e-1<2.
    assert Fraction(4, 2 * n) < Fraction(1, 16) ** 2
    assert Fraction(8, 3) ** 4 > 40  # e>1+1+1/2+1/6.
    rare_n, p = 16384, Fraction(1, 2 ** 16 - 1)
    all_good_lower = 1 - rare_n * p
    assert all_good_lower == Fraction(49151, 65535) > Fraction(1, 2)
    assert 1 + p * (2 ** 16 - 1) == 2
    lower_powers = []
    for support in (1024, 16384):
        for dimension in (16, 32):
            power = Fraction(1, 4 ** dimension * 2 * support)
            assert power > Fraction(1, 8) ** dimension
            lower_powers.append({
                "support": support, "dimension": dimension,
                "wasserstein_lower_to_dimension": rational(power),
                "greater_than_one_eighth": True,
            })
    # At m=4,d=8,N=16384, log2>1/2 makes t_K^2>1.
    assert Fraction(4 ** 8, 4 * 16384) == 1
    return {
        "lookup_post_selection_gap_lower": rational(gap_lower),
        "invalid_fixed_target_radius_upper": rational(false_radius_upper),
        "rare_bad_all_good_probability_lower": rational(all_good_lower),
        "rare_bad_ce_gap_over_reward_range": rational(Fraction(1, 16)),
        "wasserstein_power_checks": lower_powers,
        "grid_d8_m4_radius_caps_at_diameter": True,
    }


def diagnostic(eta_text, precision):
    with localcontext() as ctx:
        ctx.prec = precision
        eta, delta = Decimal(eta_text), Decimal(1) / 20
        n, width, epsilon = Decimal(16384), Decimal(1), Decimal(1) / 100
        log_term = (Decimal(2) / delta).ln()
        exp_range = (eta * width).exp() - 1

        def radius(sample_count):
            t = (log_term / (2 * sample_count)).sqrt()
            return min(width, (1 + exp_range * t).ln() / eta)

        sufficient = log_term / 2 * (
            exp_range / ((eta * epsilon).exp() - 1)
        ) ** 2
        n_required = sufficient.to_integral_value(rounding=ROUND_CEILING)
        return {
            "eta": eta_text, "precision": precision,
            "n": "16384", "delta": "1/20", "targets": "1", "range": "1",
            "ce_radius_point": str(radius(n)),
            "sufficient_n_for_epsilon_0_01_point": str(sufficient),
            "ceiling_n_point": str(n_required),
            "radius_at_ceiling_n_point": str(radius(n_required)),
        }


def run():
    pairs = []
    for eta in ("0.1", "1", "5"):
        low, high = diagnostic(eta, 100), diagnostic(eta, 160)
        with localcontext() as ctx:
            ctx.prec = 170
            difference = abs(Decimal(low["ce_radius_point"]) - Decimal(high["ce_radius_point"]))
            assert difference < Decimal("1e-70")
            assert low["ceiling_n_point"] == high["ceiling_n_point"]
            assert Decimal(high["radius_at_ceiling_n_point"]) <= Decimal("0.01")
        pairs.append({"precision_100": low, "precision_160": high,
                      "radius_precision_difference_point": str(difference)})
    return {
        "schema": "population-joint-entropic-arithmetic-check-v1",
        "exact_checks": exact_checks(), "decimal_diagnostics": pairs,
        "new_samples": 0, "model_calls": 0, "training_calls": 0,
        "rust_calls": 0, "previous_gate_reruns": 0,
        "sampling_assumptions_verified": False,
        "numerical_interval_proved": False,
        "population_guarantee_established": False,
        "candidate_accepted": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = run()
    raw = (json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if len(raw) > 64 * 1024:
        raise ValueError("bounded arithmetic report")
    with args.output.open("xb") as stream:
        stream.write(raw)
    print("deterministic arithmetic checks completed; no population or policy acceptance")
