"""Exact finite witnesses for the confidence interface, not a neural experiment.

The probability theorem is proved in the accompanying document. Enumerations
here check estimator meanings and concrete failure cases, not concentration.
"""

import argparse
from decimal import Decimal, localcontext, ROUND_CEILING
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DOCUMENT = ROOT / "research/portfolio_control_v5/UNIFORM_CONDITIONAL_CALIBRATION_CONFIDENCE.zh-CN.md"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def match(p, q):
    return p * q + (1 - p) * (1 - q)


def event_probability(bits, probabilities):
    mass = F(1)
    for bit, probability in zip(bits, probabilities, strict=True):
        mass *= probability if bit else 1 - probability
    return mass


def coefficients(bits):
    z = (bits[:2], bits[2:4])
    y = bits[4:6]
    out = {}
    for j in range(2):
        for k in range(j, 2):
            out[f"A:{j}:{k}"] = F(int(z[j][0] == z[k][1]) + int(z[j][1] == z[k][0]), 2)
        out[f"b:{j}"] = F(int(z[j][0] == y[1]) + int(z[j][1] == y[0]), 2)
        out[f"m:{j}"] = sum((F(1, 2) if z[j][r] == y[r] else F(1)) for r in range(2)) / 2
        out[f"C:0:{j}"] = F(z[j][0] + z[j][1], 2)
    out["c"] = F(int(y[0] == y[1]))
    return out


def verify_complete_conditional_mechanism():
    contexts = (
        {"mass": F(3, 5), "q": F(1, 4), "p": (F(1, 5), F(4, 5))},
        {"mass": F(2, 5), "q": F(3, 4), "p": (F(2, 3), F(1, 3))},
    )
    total = {}
    rows = []
    event_count = 0
    assert sum(c["mass"] for c in contexts) == 1
    for x, context in enumerate(contexts):
        p, q = context["p"], context["q"]
        probabilities = (p[0], p[0], p[1], p[1], q, q)
        observed, probability_sum = {}, F(0)
        for bits in itertools.product((0, 1), repeat=6):
            mass = event_probability(bits, probabilities)
            probability_sum += mass
            sample = coefficients(bits)
            for key, value in sample.items():
                if key.startswith("m:"):
                    assert F(1, 2) <= value <= 1
                else:
                    assert 0 <= value <= 1
                observed[key] = observed.get(key, F(0)) + mass * value
            event_count += 1
        assert probability_sum == 1
        expected = {"c": match(q, q)}
        for j in range(2):
            for k in range(j, 2):
                expected[f"A:{j}:{k}"] = match(p[j], p[k])
            expected[f"b:{j}"] = match(p[j], q)
            expected[f"m:{j}"] = 1 - match(p[j], q) / 2
            expected[f"C:0:{j}"] = p[j]
        assert observed == expected
        for key, value in observed.items():
            total[key] = total.get(key, F(0)) + context["mass"] * value
        a, off, d = (observed[k] for k in ("A:0:0", "A:0:1", "A:1:1"))
        assert a >= 0 and d >= 0 and a * d - off * off >= 0
        rows.append({"context": x, "mass": str(context["mass"]), "q": str(q), "p": list(map(str, p)), "exact_coefficients": {k: str(v) for k, v in observed.items()}})
    a, off, d = (total[k] for k in ("A:0:0", "A:0:1", "A:1:1"))
    assert a * d - off * off >= 0
    # Three concrete weight identities supplement the analytic all-w proof.
    checks = []
    for weight in (F(0), F(2, 7), F(1)):
        w = (1 - weight, weight)
        quadratic = a * w[0] ** 2 + 2 * off * w[0] * w[1] + d * w[1] ** 2
        quadratic -= 2 * (total["b:0"] * w[0] + total["b:1"] * w[1])
        quadratic += total["c"]
        conditional = sum(c["mass"] * 2 * ((1 - weight) * c["p"][0] + weight * c["p"][1] - c["q"]) ** 2 for c in contexts)
        assert quadratic == conditional
        checks.append({"second_policy_weight": str(weight), "conditional_MMD_squared": str(conditional)})
    return {"contexts": rows, "independent_binary_events_enumerated": event_count, "population_coefficients": {k: str(v) for k, v in total.items()}, "concrete_weight_identity_checks": checks, "all_simplex_claim_proved_in_document_not_by_grid": True}


def verify_non_psd_and_repair():
    sample = coefficients((0, 1, 1, 0, 0, 1))
    a, b, d = (sample[k] for k in ("A:0:0", "A:0:1", "A:1:1"))
    assert (a, b, d) == (0, 1, 0)
    direction_quadratic = a - 2 * b + d
    assert direction_quadratic == -2
    assert a * d - b * b == -1
    # For L(w)=w'Ahat w at w=(1/2,1/2), the invalid convex
    # tangent lower bound is 1/2, although either vertex has L=0.
    midpoint_value = (a + 2 * b + d) / 4
    gradient = (a + b, b + d)
    rho = sum(gradient, F(0)) / 2 - min(gradient)
    invalid_lower_bound = midpoint_value - rho
    assert invalid_lower_bound == F(1, 2) and min(a, d) == 0
    eta = max(F(0), abs(b) - a, abs(b) - d)
    repaired = ((a + eta, b), (b, d + eta))
    assert eta == 1 and repaired == ((1, 1), (1, 1))
    assert repaired[0][0] * repaired[1][1] - b * b == 0
    assert max(abs(repaired[j][k] - ((a, b), (b, d))[j][k]) for j in range(2) for k in range(2)) == eta
    # Delta-kernel self pairing would return one, not the desired 1/2.
    assert match(F(1, 2), F(1, 2)) == F(1, 2)
    return {"sample_A": [["0", "1"], ["1", "0"]], "true_A_for_fair_policies": [["1/2", "1/2"], ["1/2", "1/2"]], "negative_simplex_direction_quadratic": str(direction_quadratic), "invalid_unrepaired_tangent_lower_bound": str(invalid_lower_bound), "actual_vertex_minimum": "0", "certified_diagonal_shift": str(eta), "observed_max_entry_repair": str(eta), "repaired_A": [[str(v) for v in row] for row in repaired]}


def verify_single_target_and_conditional_counterexamples():
    q = F(3, 4)
    true_c = match(q, q)
    assert true_c == F(5, 8)
    self_paired_c = F(1)
    assert self_paired_c - true_c == F(3, 8)
    # X uniform binary, Y=X, Z=1-X: marginals match, conditionals oppose.
    marginal_q = marginal_p = (F(1, 2), F(1, 2))
    marginal_mmd = sum((u - v) ** 2 for u, v in zip(marginal_p, marginal_q, strict=True))
    conditional_mmd = sum(F(1, 2) * ((1 - 0) ** 2 + (0 - 1) ** 2) for _ in range(2))
    target_same_context_c = F(1)
    target_wrong_context_pair_c = match(F(1, 2), F(1, 2))
    assert marginal_mmd == 0 and conditional_mmd == 2
    assert target_same_context_c == 1 and target_wrong_context_pair_c == F(1, 2)
    return {"single_target_self_pair_true_c": str(true_c), "incorrect_self_pair_c": str(self_paired_c), "bias": str(self_paired_c - true_c), "marginal_output_MMD_squared": str(marginal_mmd), "mean_conditional_MMD_squared": str(conditional_mmd), "deterministic_target_same_context_c": str(target_same_context_c), "wrong_independent_context_target_pair_c": str(target_wrong_context_pair_c)}


def verify_stratified_weight_identity():
    masses, counts = (F(3, 5), F(2, 5)), (12, 8)
    weights = [mass / count for mass, count in zip(masses, counts, strict=True) for _ in range(count)]
    sum_squares = sum(w * w for w in weights)
    formula = sum(mass * mass / count for mass, count in zip(masses, counts, strict=True))
    assert sum(weights) == 1 and sum_squares == formula == F(1, 20)
    return {"stratum_probabilities": list(map(str, masses)), "independent_clusters_per_stratum": list(counts), "sum_individual_weight_squares": str(sum_squares), "effective_independent_clusters": str(1 / formula), "bootstrap_or_media_files_do_not_create_new_independent_clusters": True}


def calculate_scale_table():
    with localcontext() as context:
        context.prec = 60
        j, number_costs = 4, 1
        count = j * (j + 1) // 2 + j + 1 + j + number_costs * j
        assert count == 23
        alpha = Decimal("0.05")
        logarithm = (Decimal(2 * count) / alpha).ln()
        rows = []
        for n in (16, 256, 10000):
            radius = (logarithm / Decimal(2 * n)).sqrt()
            rows.append({"independent_clusters": n, "coordinate_radius_decimal60": str(radius), "unrepaired_h_radius_decimal60": str(4 * radius), "complete_policy_paths": 2 * j * n})
        n = int((8 * logarithm / Decimal("0.01") ** 2).to_integral_value(rounding=ROUND_CEILING))
        assert n == 545950
        assert 4 * (logarithm / Decimal(2 * n)).sqrt() <= Decimal("0.01")
        assert 4 * (logarithm / Decimal(2 * (n - 1))).sqrt() > Decimal("0.01")
        return {"policies": j, "cost_constraints": number_costs, "simultaneous_coordinate_count": count, "failure_probability": str(alpha), "log_2M_over_alpha_decimal60": str(logarithm), "rows": rows, "sufficient_n_for_sampling_h_error_0_01_without_repair_or_numerics": n, "is_necessary_sample_complexity_lower_bound": False, "scientific_run_authorized_by_this_table": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "audit/UNIFORM_CONDITIONAL_CALIBRATION_EXACT_CHECK_V1.json")
    args = parser.parse_args()
    receipt = {
        "schema": "hepta.conditional-calibration.finite-contract-exact-check.v1",
        "document_sha256": sha(DOCUMENT.read_bytes()),
        "checker_sha256": sha(Path(__file__).read_bytes()),
        "complete_conditional_mechanism": verify_complete_conditional_mechanism(),
        "non_PSD_estimator_and_certified_repair": verify_non_psd_and_repair(),
        "single_target_and_conditional_counterexamples": verify_single_target_and_conditional_counterexamples(),
        "stratified_independent_unit_identity": verify_stratified_weight_identity(),
        "worst_case_sample_scale": calculate_scale_table(),
        "scope": {"new_neural_executions": 0, "Torch_imports": 0, "autograd_calls": 0, "optimizer_steps": 0, "provider_calls": 0, "empirical_coverage_experiment": False, "actual_Hepta_population_certificate": False, "probability_theorem_is_analytic_not_proved_by_finite_examples": True},
    }
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"output": str(args.output), "sha256": sha(args.output.read_bytes()), "exact_binary_events": 128, "n_for_sampling_h_error_0_01": 545950}))


if __name__ == "__main__":
    main()
