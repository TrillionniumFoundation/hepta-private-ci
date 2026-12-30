"""Independent rational speed-bound arithmetic; no simulated stochastic path."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh moving-boundary review required")
    table_path = ROOT/"reference/liquidity_field_table_v1.json"
    protocol_path = ROOT/"theory/moving_boundary_bounds_protocol_v1.json"
    result_path = ROOT/"theory/moving_boundary_bounds_v1.json"
    table, protocol, result = [json.loads(path.read_text()) for path in (table_path, protocol_path, result_path)]
    coefficients = [Fraction.from_float(row[0]) for row in table["chebyshev_coefficients"]]
    half = Fraction.from_float(table["liquidity_half"])
    low, high = [Fraction.from_float(value) for value in table["margin_bounds"]]
    emax, etamax = [Fraction.from_float(protocol[key]) for key in ("maximum_amplitude_binary64", "maximum_eta_binary64")]
    efixed, etafixed = [Fraction.from_float(value) for value in protocol["fixed_encoder_amplitude_eta_binary64"]]
    derivative = sum((index**2*abs(value) for index, value in enumerate(coefficients)), Fraction(0))/half
    own = {"beta_liquidity_derivative_abs": derivative,
           "boundary_z_abs_whole_box": emax*derivative,
           "z_speed_abs_whole_box": etamax*(2*high-2*low),
           "boundary_speed_abs_whole_box": emax*derivative*etamax*(2*high-2*low),
           "boundary_speed_abs_fixed_encoder": efixed*derivative*etafixed*(2*high-2*low)}
    matches, values = {}, {}
    for name, value in own.items():
        expected = result["bounds"][name]
        matches[name] = value == Fraction(int(expected["numerator"]), int(expected["denominator"]))
        values[name] = {"numerator": str(value.numerator), "denominator": str(value.denominator),
                       "display_only": float(value)}
    checks = {"source_identity": all(sha(ROOT/name) == expected for name, expected in protocol["source_sha256"].items()),
              "protocol_identity": result["protocol_sha256"] == sha(protocol_path),
              "original_exact_checks": result["exact_arithmetic_checks_pass"] and all(result["checks"].values()),
              "independent_fraction_values": all(matches.values()),
              "z_domain_is_twice_margin_domain": 2*low == Fraction(-2) and 2*high == Fraction.from_float(.6),
              "zero_simulated_trajectories": result["simulated_trajectories"] == 0,
              "zero_new_training": result["new_training_runs"] == 0,
              "debt_loss_not_identified_as_probability": result["current_debt_loss_R_identified_with_first_passage"] is False,
              "no_stochastic_domain_claim": result["stochastic_state_box_invariance_proven"] is False}
    review = {"schema": "hcsn-moving-boundary-independent-arithmetic-review-v1",
              "review_source_sha256": sha(__file__), "protocol_sha256": sha(protocol_path),
              "result_sha256": sha(result_path), "table_sha256": sha(table_path),
              "exact_value_matches": matches, "independent_values": values, "checks": checks,
              "pass": all(checks.values()), "simulated_trajectories": 0,
              "gaussian_endpoints_recomputed": False,
              "scope": "Independent exact rational arithmetic for fixed-along-path amplitude and the stated deterministic z/x domain. Pathwise comparison and stopped-Ito signs are independently reviewed in MOVING_BOUNDARY_REVIEW_ZH.md. Floating Gaussian illustrations are not converted into interval endpoint enclosures."}
    with args.output.open("x") as stream:
        json.dump(review, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"output": str(args.output), "pass": review["pass"], "checks": checks}, indent=2))
    if not review["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
