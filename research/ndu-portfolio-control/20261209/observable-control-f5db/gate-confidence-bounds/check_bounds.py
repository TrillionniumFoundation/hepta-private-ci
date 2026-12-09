"""Exact finite-world checks for readback inversion; no neural computation."""

from fractions import Fraction as F
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from bounds import first_cross, joint_effect_bounds, prefixes, upper_bound


HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parents[1] / "joint-gate-qualification-f5db" / "frozen_math"
PIN = "cd3d2b0b4db3d3814e72887763179c052326532c7c6d8f569189e619b8137fac"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_original():
    path = ORIGINAL / "joint_gate.py"
    require(hashlib.sha256(path.read_bytes()).hexdigest() == PIN, "Original capital source changed")
    sys.path.insert(0, str(ORIGINAL))
    spec = importlib.util.spec_from_file_location("frozen_joint_gate", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main():
    original = load_original()
    fractions = tuple(F(1, 1 << j) for j in range(13))
    weights = (F(1, 13),) * 13
    parity_cases = 0
    for bits in (4, 16, 64):
        for query in (F(-1, 3), F(0), F(1, 5), F(3, 4)):
            for path in itertools.product((F(-1, 4), F(1, 3), F(1)), repeat=4):
                capital = original.Capital(F(1) - query, fractions, weights, bits)
                for (_, ours), value in zip(prefixes(path, query, 1, capital_bits=bits), path, strict=True):
                    capital.advance(value - query)
                    require(tuple(capital.values) == ours, "Original Q-capital parity")
                    parity_cases += 1
    monotone_cases = 0
    for path in itertools.product((F(0), F(1, 2), F(1)), repeat=4):
        last = None
        for query in (F(-1), F(0), F(1, 4), F(1, 2), F(3, 4), F(7, 8)):
            current = list(prefixes(path, query, 1))
            if last is not None:
                require(all(all(a <= b for a, b in zip(left[1], right[1], strict=True))
                            for left, right in zip(last, current, strict=True)), "Query monotonicity")
                monotone_cases += 1
            last = current

    alpha = F(1, 4)
    finite_worlds = []
    paths = tuple(itertools.product((F(0), F(1)), repeat=8))
    for bits in (4, 16, 64):
        for numerator in range(8):
            mean = F(numerator, 8)
            error_probability = F(0)
            for path in paths:
                ones = sum(path)
                weight = mean**int(ones) * (1 - mean)**(len(path) - int(ones))
                if weight and first_cross(path, mean, 1, alpha, capital_bits=bits) is not None:
                    error_probability += weight
            require(error_probability <= alpha, "Exact anytime crossing probability exceeded its budget")
            finite_worlds.append({"capital_bits": bits, "mean": str(mean),
                                  "any_prefix_error_probability": str(error_probability)})

    # Directly exercise the adaptive finite-query endpoint, including upper-support mean.
    endpoint_cases = 0
    for mean in (F(0), F(1, 4), F(1, 2), F(3, 4), F(1)):
        error_probability = F(0)
        for path in itertools.product((F(0), F(1)), repeat=5):
            ones = sum(path)
            weight = mean**int(ones) * (1 - mean)**(len(path) - int(ones))
            bound = upper_bound(path, 0, 1, alpha, query_steps=10)
            right = F(bound["upper_confidence_endpoint"])
            left = F(bound["last_not_rejected_query"])
            require(first_cross(path, left, 1, alpha) is None, "Left bisection endpoint was rejected")
            require(right == 1 or first_cross(path, right, 1, alpha) is not None,
                    "Nontrivial upper endpoint lacks an actual crossing")
            if right < mean:
                error_probability += weight
            endpoint_cases += 1
        require(error_probability <= alpha, "Endpoint coverage exceeded the same one-sided allocation")

    outward_path = (F(-1, 3), F(-1, 5), F(1, 7), F(3, 5)) * 24
    raw_bound = upper_bound(outward_path, -1, 1, alpha, query_steps=20)
    rounded_bound = upper_bound(outward_path, -1, 1, alpha, query_steps=20, observation_bits=4)
    require(F(rounded_bound["upper_confidence_endpoint"]) >= F(raw_bound["upper_confidence_endpoint"]),
            "Outward coarsening made the reported endpoint less conservative")
    rounded = tuple(min(F(1), F(-((-x.numerator * 16) // x.denominator), 16)) for x in outward_path)
    require(all(x <= y <= x + F(1, 16) for x, y in zip(outward_path, rounded, strict=True)),
            "Negative-value upward rounding")
    for query in (F(-1, 4), F(0), F(1, 4)):
        raw = prefixes(outward_path, query, 1)
        coarse = prefixes(rounded, query, 1)
        require(all(all(a >= b for a, b in zip(left[1], right[1], strict=True))
                    for left, right in zip(raw, coarse, strict=True)), "Dominance by original process")

    positive = joint_effect_bounds([F(-1, 5)] * 128, [F(1, 4)] * 128,
                                   alpha_ndu=F(1, 80), alpha_risk=F(1, 80),
                                   cap_bias=original.CAP_BIAS, root_upper=original.ROOT_UPPER,
                                   query_steps=20)
    inverse_upper = F(positive["true_inverse_difference_upper"])
    require(inverse_upper < 0 and F(positive["positive_global_harmonic_utility_gain_lower"])
            == -inverse_upper / original.ROOT_UPPER**2, "Harmonic utility conversion")
    unresolved = joint_effect_bounds([F(0)] * 4, [F(1)] * 4,
                                     alpha_ndu=F(1, 80), alpha_risk=F(1, 80),
                                     cap_bias=original.CAP_BIAS, root_upper=original.ROOT_UPPER,
                                     query_steps=10)
    require(unresolved["positive_global_harmonic_utility_gain_lower"] is None,
            "Absence of a positive improvement was incorrectly reported as a zero lower bound")
    # Endpoint μ=u is handled by the support bound, never by dividing by u-μ.
    upper_case = upper_bound([F(1)] * 16, 0, 1, alpha, query_steps=20)
    require(upper_case["trivial_support_bound"] and upper_case["upper_confidence_endpoint"] == "1",
            "Upper-support mean boundary")
    return {"schema": "hepta.fixed-capital-inversion.exact-checks.v1", "passed": True,
            "original_capital_source_sha256": PIN, "original_capital_prefix_comparisons": parity_cases,
            "componentwise_query_monotonicity_comparisons": monotone_cases,
            "finite_Bernoulli_worlds": finite_worlds, "ordered_paths_per_world": len(paths),
            "maximum_any_prefix_error_probability": str(max(F(r["any_prefix_error_probability"]) for r in finite_worlds)),
            "declared_alpha": str(alpha), "direct_adaptive_endpoint_checks": endpoint_cases,
            "outward_rounding_and_original_process_dominance": True, "upper_support_boundary": True,
            "synthetic_positive_effect_example": positive,
            "new_neural_forwards": 0, "new_scientific_draws": 0, "alpha_newly_reserved": False,
            "all_finite_examples_are_arithmetic_checks_not_model_results": True}


if __name__ == "__main__":
    result = main()
    output = HERE / "RESULT.json"
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"passed": result["passed"], "result": str(output),
                      "capital_prefix_comparisons": result["original_capital_prefix_comparisons"],
                      "exact_worlds": len(result["finite_Bernoulli_worlds"]),
                      "endpoint_cases": result["direct_adaptive_endpoint_checks"]}, sort_keys=True))
