"""Translate the coefficient error to the complete physical Q61 state domain."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from limb_reference import LIMIT, MASS, aggregate, load_weights

ROOT = Path(__file__).resolve().parent


def quantize(exact, bits):
    mass = 1 << bits
    total = sum(exact)
    shares = [mass * weight / total for weight in exact]
    result = [share.numerator // share.denominator for share in shares]
    order = sorted(range(151), key=lambda i: (-(shares[i] - result[i]), i))
    for i in order[:mass - sum(result)]:
        result[i] += 1
    assert min(result) > 0 and sum(result) == mass
    return result


def main():
    weights, _ = load_weights()
    source = ROOT.parent / "analytic_target_20261229/RESULTS.portable_v2.json"
    raw = source.read_bytes()
    exact = [Fraction.from_float(x) for x in json.loads(raw)["weights"]["final_positive"]]
    assert weights == quantize(exact, 48)
    errors = [Fraction(q, MASS) - w for q, w in zip(weights, exact)]
    states = [LIMIT * ((error > 0) - (error < 0)) for error in errors]
    actual, accumulator = aggregate(weights, states)
    original = sum(w * x / (1 << 61) for w, x in zip(exact, states))
    difference = Fraction(actual, 1 << 61) - original
    distance = sum(abs(error) for error in errors)
    assert accumulator % MASS == 0
    assert difference == 8 * distance > Fraction(1, 10**12)
    rows = []
    for bits in [48, 49, 50, 51]:
        quantized = quantize(exact, bits)
        l1 = sum(abs(Fraction(q, 1 << bits) - w) for q, w in zip(quantized, exact))
        exact_bound = 8 * l1 + Fraction(1, 1 << 62)
        prior_bound = 8 * (Fraction(151, 1 << bits) + abs(sum(exact) - 1)) + Fraction(1, 1 << 62)
        rows.append({"bits": bits, "exact_coefficient_l1": str(l1),
                     "uniform_output_bound": str(exact_bound), "uniform_output_bound_float": float(exact_bound),
                     "conservative_output_bound_float": float(prior_bound),
                     "uniform_1e_minus_12_from_exact_weights": exact_bound < Fraction(1, 10**12),
                     "uniform_1e_minus_12_from_prior_bound": prior_bound < Fraction(1, 10**12),
                     "accumulator_absolute_bound": 1 << (bits + 64)})
    result = {
        "schema": "hepta.hcsn.q48-output-metric-boundary.v1",
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "source_weight_semantics": "exact rational values of the frozen F64 weights",
        "state_raw_bound": LIMIT, "physical_q61_state_bound": 8,
        "q48_coefficient_l1": str(distance), "q48_uniform_endpoint_error": str(difference),
        "q48_uniform_endpoint_error_float": float(difference),
        "witness_states": states, "witness_accumulator": accumulator, "witness_raw_output": actual,
        "final_rounding_error_for_witness": 0,
        "precision_diagnostics": rows, "deployed_weights_changed": False,
        "native_execution_performed_by_this_script": False,
        "interpretation": "The original Q48 gate bounds coefficient L1; an additional uniform physical-output 1e-12 gate is a different requirement.",
    }
    (ROOT / "RESULTS.precision_boundary.v1.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "witness_states"}, sort_keys=True))


if __name__ == "__main__":
    main()
