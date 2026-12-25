"""Read the first fixed result using independent closed expressions only."""

from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def dec(value):
    value = F(value)
    return Decimal(value.numerator) / Decimal(value.denominator)


def main():
    root = Path(__file__).resolve().parent
    raw = (root / "results.first.json").read_bytes()
    result = json.loads(raw)
    manifest_raw = (root / "SOURCE_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_raw)
    checks = {}
    checks["all_six_source_identities"] = all(
        len((root / name).read_bytes()) == item["bytes"]
        and hashlib.sha256((root / name).read_bytes()).hexdigest() == item["sha256"]
        for name, item in manifest["files"].items())
    checks["source_manifest_bound"] = result["source_manifest_sha256"] == hashlib.sha256(manifest_raw).hexdigest()
    checks["reported_source_hashes_exact"] = result["source_sha256"] == \
        {name: value["sha256"] for name, value in manifest["files"].items()}
    cases = result["cases"]
    checks["five_case_success"] = result["passed"] is True and result["failure"] is None \
        and result["case_count"] == len(cases) == 5
    checks["all_33_reported_case_predicates"] = sum(len(c["checks"]) for c in cases) == 33 \
        and all(all(c["checks"].values()) for c in cases)
    checks["three_probability_lemma_predicates"] = len(result["probability_lemma"]["checks"]) == 3 \
        and all(result["probability_lemma"]["checks"].values())
    c = cases[0]
    checks["constant_exact_endpoints"] = [F(c[k]) for k in [
        "reference_terminal_p1", "normalizer", "optimal_terminal_p1", "candidate_terminal_p1", "endpoint_tv"]] \
        == [F(15, 32), F(47, 64), F(30, 47), F(31, 40), F(257, 1880)]
    checks["both_exact_occupations"] = list(map(F, c["occupied0_polynomial_in_log2"])) == [F(31, 100), F(2, 5)] \
        and list(map(F, c["optimal_occupied0_polynomial_in_log2"])) == [F(15, 94), F(1)]
    checks["constant_exact_objective_coefficients"] = list(map(F, c["objective_polynomial_before_beta_logz"])) \
        == [F(-93, 200), F(7, 5)]
    with localcontext() as context:
        context.prec = 100
        ell, logz, tolerance = Decimal(2).ln(), dec(F(47, 64)).ln(), Decimal("1e-60")
        forward = dec(F(7, 5)) * ell - dec(F(93, 200)) + logz
        reverse = -ell / 2 + dec(F(45, 188)) - logz
        bound = 9 * ell * ell / 8
        checks["independent_forward_reverse_gap"] = \
            abs(Decimal(c["kl_forward"]) - forward) <= tolerance \
            and abs(Decimal(c["kl_reverse"]) - reverse) <= tolerance \
            and abs(Decimal(c["objective_gap"]) - forward) <= tolerance
        checks["independent_kl_upper"] = abs(Decimal(c["kl_upper"]) - bound) <= tolerance \
            and 0 < forward < bound and 0 < reverse < bound
        omega = 3 * ell
        tv_upper = ((omega / 2).exp() - 1) / ((omega / 2).exp() + 1)
        checks["independent_path_tv_upper"] = abs(Decimal(c["path_tv_upper"]) - tv_upper) <= tolerance \
            and dec(F(257, 1880)) < tv_upper and c["full_path_tv_evaluated"] is False
        gauge = cases[1]
        checks["pure_gauge_exact_zero"] = all(F(gauge[key]) == 0 for key in [
            "omega", "path_kl", "path_tv", "objective_gap"]) and F(gauge["terminal_scalar"]) == 65536 \
            and abs(Decimal(gauge["terminal_log_error"]) - 16 * ell) <= tolerance \
            and abs(Decimal(gauge["absolute_residual_integral"]) - 16 * ell) <= tolerance
        bump = cases[2]
        checks["bump_exact_polynomial_and_area"] = list(map(F, bump["b_coefficients"])) \
            == list(map(F, [0, 0, 210, -1260, 2730, -2520, 840])) \
            and list(map(F, bump["primitive_coefficients"])) == list(map(F, [0, 0, 0, 70, -315, 546, -420, 120])) \
            and F(bump["integrated_hazard_error"]) == 1 \
            and list(map(F, bump["uniform_h_range_from_factor_proof"])) == [F(1), F(53, 18)]
        tv_lower = Decimal(-1).exp() - Decimal(-2).exp()
        checks["bump_actual_no_jump_probabilities"] = abs(Decimal(bump["reference_no_jump_probability"]) - Decimal(-1).exp()) <= tolerance \
            and abs(Decimal(bump["candidate_no_jump_probability"]) - Decimal(-2).exp()) <= tolerance \
            and abs(Decimal(bump["path_tv_lower"]) - tv_lower) <= tolerance and tv_lower > dec(F(23, 100))
        checks["both_bump_path_checks_retained"] = len(bump["one_jump_path_checks"]) == 2 \
            and [F(v["absorption_time"]) for v in bump["one_jump_path_checks"]] == [F(1, 4), F(3, 4)] \
            and all(abs(Decimal(v["direct_log_ratio"]) + Decimal(v["residual_integral"])) <= tolerance
                    for v in bump["one_jump_path_checks"])
        refresh = cases[3]
        checks["refresh_exact_missing_factor"] = F(refresh["no_jump_log_ratio_exact"]) == F(-1, 4) \
            and list(map(F, refresh["incorrect_no_jump_log_polynomial"])) == [F(-1, 4), F(1)] \
            and list(map(F, refresh["refresh_log_jumps_in_log2"])) == [F(1), F(-1)]
        a = (1 - Decimal(-1).exp()) / 2
        b = 2 * Decimal(-1).exp() * (1 - (-dec(F(1, 4))).exp())
        refresh_kl = a * (2 * ell - 1) + b * (dec(F(1, 2)) - ell / 2)
        checks["refresh_complete_path_kl_closed_form"] = \
            abs(Decimal(refresh["path_kl"]) - refresh_kl) <= tolerance \
            and abs(Decimal(refresh["path_kl_from_density"]) - refresh_kl) <= tolerance \
            and abs(Decimal(refresh["omega_with_refresh"]) - (3 * ell + dec(F(3, 4)))) <= tolerance
        initial = cases[4]
        checks["fixed_random_initial_condition"] = list(map(F, initial["fixed_initial"])) \
            == list(map(F, initial["conditional_optimal_initial"])) == [F(1, 2), F(1, 2)] \
            and list(map(F, initial["invalid_global_tilt_initial"])) == [F(1, 3), F(2, 3)] \
            and F(initial["initial_tv_violation"]) == F(1, 6)
        lemma = result["probability_lemma"]
        checks["sharp_probability_tv_constant"] = list(map(F, lemma["density_ratios"])) == [F(1, 4), F(4)] \
            and F(lemma["tv"]) == F(3, 5) \
            and abs(Decimal(lemma["tanh_upper"]) - dec(F(3, 5))) <= tolerance
    checks["declared_scope_retained"] = result["strict_machine_bound_claimed"] is False \
        and result["old_finite_qualification_rerun"] is False \
        and result["owner_adoption"] is False and result["actual_distributed_control"] is False
    review = {"schema": "hepta.approximate-doob.first-readback.v1", "passed": all(checks.values()),
              "checks": checks, "check_count": len(checks), "scientific_qualifier_reexecuted": False,
              "scientific_module_imported": False, "new_ctmc_solver_used": False,
              "result_bytes": len(raw), "result_sha256": hashlib.sha256(raw).hexdigest(),
              "source_manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
              "execution_observed": result["execution"],
              "limits": "Independent closed-form readback; Decimal 100 digits uses the original 1e-60 diagnostic threshold and is not an outward machine error enclosure."}
    with (root / "LOCAL_READBACK.first.json").open("x") as handle:
        json.dump(review, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({"passed": review["passed"], "check_count": len(checks),
                      "failed": [k for k, v in checks.items() if not v]}))
    if not review["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
