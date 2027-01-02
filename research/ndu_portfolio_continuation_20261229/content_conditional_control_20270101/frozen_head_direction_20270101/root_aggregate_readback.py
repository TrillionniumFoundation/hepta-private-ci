"""Independently check saved exact aggregates; never repeat affine/model work."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import sys


def decoded(value):
    if type(value) is dict and set(value) == {"numerator", "denominator"}:
        if any(type(value[k]) is not str for k in value):
            raise ValueError("decimal integer strings required")
        n, d = int(value["numerator"]), int(value["denominator"])
        if d <= 0:
            raise ValueError("positive rational denominator")
        q = Q(n, d)
        if (q.numerator, q.denominator) != (n, d):
            raise ValueError("canonical reduced rational")
        return q
    if type(value) is dict:
        return {k: decoded(v) for k, v in value.items()}
    if type(value) is list:
        return [decoded(v) for v in value]
    return value


def read(path, digest):
    p = Path(path)
    if not p.is_file() or p.is_symlink() or not 0 < p.stat().st_size <= 4 * 1024**2:
        raise ValueError("bounded regular original")
    raw = p.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("original identity differs")
    return decoded(json.loads(raw)), {"bytes": len(raw), "sha256": digest}


def interval_quotient(x, d):
    if not 0 < d[0] <= d[1]:
        raise ValueError("positive divisor interval")
    values = [u / v for u in x for v in d]
    return min(values), max(values)


def extrema(poly, left, right):
    a, b, c = poly
    points = [left, right]
    if a and left < -b / (2 * a) < right:
        points.append(-b / (2 * a))
    values = [(a * x + b) * x + c for x in points]
    return min(values), max(values)


def main():
    p = argparse.ArgumentParser()
    for key in ("result", "result-sha256", "ray", "ray-sha256", "freeze-sha256", "output"):
        p.add_argument("--" + key, required=True)
    args = p.parse_args()
    sys.set_int_max_str_digits(16384)
    result, result_pin = read(args.result, args.result_sha256)
    saved, ray_pin = read(args.ray, args.ray_sha256)
    checks = []
    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
        if not condition:
            raise AssertionError(name)
    check("result_schema", result["schema"] == "hepta.zerohead-direction-actual.v1")
    check("source_identity", result["source_freeze_sha256"] == args.freeze_sha256)
    check("completed_unchanged", result["functional_completion"] is True and result["inputs_unchanged"] is True)
    check("private_original_identity", result["private_artifacts"]["EXACT_TRAIN_RAY.private.json"] == ray_pin)
    check("same_binding_and_ray", result["input_bindings_identity"] == saved["input_bindings_identity"] and result["ray"] == saved["ray"])
    check("scope_guards", all(result[k] == 0 for k in ("weights_written", "model_calls", "tanh_calls", "fits_or_svd", "ndu_inverse_roots", "sqrt_or_isqrt_calls")) and result["validation_test_numeric_inputs_read"] is False and result["production_adoption_authorized"] is False)
    yy, dd, ray = saved["speech_zero_atoms"], saved["speech_direction_atoms"], saved["ray"]
    lengths = saved["lengths"]
    check("sixty_four_exact_rows", len(yy) == len(dd) == len(lengths) == 64 and all(type(x) is Q for x in yy + dd))
    check("speech_and_mask_support", all(Q(-3, 4) <= y <= Q(-1, 4) for y in yy) and all(type(n) is int and 1 <= n <= 4096 for n in lengths))
    mean = sum(yy, Q(0)) / 64
    variance = sum((y * y for y in yy), Q(0)) / 64 - mean * mean
    A = sum(dd, Q(0)) / 128
    B = sum((y * d for y, d in zip(yy, dd)), Q(0)) / 128
    beta, ah, lam = map(Q.from_float, (0.1, 1.02, 0.005))
    supports = [("original_common_value_guard", Q(-4), Q(0)), ("bounded_sigmoid_MSE_mathematical_contract", Q(-5, 4), Q(-1, 4))]
    check("fixed_primary_support", result["primary_support"] == supports[0][0] and result["support_order"] == [s[0] for s in supports])
    check("two_fixed_reports", len(result["reports"]) == 2)
    Z, Qz = ray["maximum_absolute_valid_logit_exact"], ray["speech_weighted_logit_square_mean"]
    cap = ray["alpha_cap_exact"]
    check("inner_slab_cap", Z >= 0 and cap == (Q(1) if Z == 0 else min(Q(1), 1 / (3 * Z))))
    check("moment_consistency_bounds", 0 <= Qz <= Z * Z / 2 and A * A <= Qz / 2)
    step_summaries = []
    for index, (key, left, right) in enumerate(supports):
        direction = result["reports"][index]["direction"]
        step = result["reports"][index]["mathematical_step_certificate"]
        prefix = "support" + str(index) + "."
        check(prefix + "identity_words", direction["support_key"] == key and direction["image_support"] == [left, right] and direction["beta_word_exact"] == beta and direction["a_H_word_exact"] == ah and direction["lambda_word_exact"] == lam)
        check(prefix + "aggregate_moments", (direction["A"], direction["B"], direction["speech_mean"], direction["speech_variance"]) == (A, B, mean, variance))
        vlow_poly = (Q(1, 4), -mean / 2, variance / 2 + mean * mean / 4)
        vhigh_poly = (Q(-1, 4), (left + right - mean) / 2, variance / 2 + mean * mean / 4 - left * right / 2)
        vlow, vhigh = extrema(vlow_poly, left, right)[0], extrema(vhigh_poly, left, right)[1]
        slo, shi = 1 + vlow / (2 + vlow), 1 + vhigh / 2
        check(prefix + "variance_sqrt_enclosures", direction["variance_interval"] == [vlow, vhigh] and direction["sqrt_interval_rational"] == [slo, shi])
        mu = ((mean + left) / 2, (mean + right) / 2)
        c = [B - A * v for v in mu]
        rat = interval_quotient((min(c), max(c)), (slo, shi))
        lower, upper = A - beta * rat[1], A - beta * rat[0]
        check(prefix + "coarse_enclosure", direction["coarse_F_direction"] == [lower, upper])
        if A:
            rlo, rhi = B / A - mu[1], B / A - mu[0]
            top = 1 + beta * max(Q(0), -rlo)
            bracket_lower = None
            if rhi <= 0:
                bracket_lower = Q(1)
            else:
                intercept = B / A - mean / 2
                poly = (Q(1, 4) - beta * beta / 4, -mean / 2 + beta * beta * intercept, 1 + variance / 2 + mean * mean / 4 - beta * beta * intercept * intercept)
                pmin = extrema(poly, left, min(right, 2 * intercept))[0]
                if pmin > 0:
                    bracket_lower = min(Q(1), pmin / (shi * (shi + beta * rhi)))
            if bracket_lower is not None:
                values = [A * bracket_lower, A * top]
                lower, upper = max(lower, min(values)), min(upper, max(values))
        check(prefix + "refined_direction", direction["F_direction_interval"] == [lower, upper] and lower <= upper)
        if lower > 0:
            expected_sign = "STRICTLY_POSITIVE_FOR_ALL_IMAGE_ATOMS_IN_THIS_SUPPORT"
        elif upper < 0:
            expected_sign = "STRICTLY_NEGATIVE_FOR_ALL_IMAGE_ATOMS_IN_THIS_SUPPORT"
        elif lower == upper == 0:
            expected_sign = "EXACT_ZERO_FOR_ALL_IMAGE_ATOMS_IN_THIS_SUPPORT"
        elif upper == 0:
            expected_sign = "NONPOSITIVE_ZERO_IS_GLOBAL_MAX_ON_DECLARED_RAY_NOT_UNIQUE"
        else:
            expected_sign = "UNDETERMINED_NO_ADOPTION_OR_STEP"
        check(prefix + "direction_sign", direction["decision"] == expected_sign)
        check(prefix + "U_enclosure", direction["U_direction_interval"] == list(interval_quotient((lower, upper), (ah - lam, ah + lam))))
        check(prefix + "zero_global_max_label", direction["zero_is_global_max_on_declared_ray"] == (upper <= 0) and direction["unique_maximum_claimed"] is False)
        L = (Q(4, 3) * (1 + 4 * beta) + 4 * beta) * Qz
        check(prefix + "curvature_gain_inputs", step["L_exact"] == L and step["g0_robust_lower"] == lower and step["A_exact"] == A)
        summary = {"support": key, "status": step["status"]}
        if step["status"] == "REAL_FUNCTION_TRAIN_GAIN_CERTIFICATE_ONLY":
            alpha = step["alpha_exact"]
            ceiling = min(cap, lower / L, 3 * A / (4 * Qz))
            check(prefix + "strict_train_direction", lower > 0 and A > 0 and Qz > 0)
            check(prefix + "binary_step", alpha.numerator == 1 and alpha.denominator & (alpha.denominator - 1) == 0 and alpha.denominator.bit_length() - 1 <= 1074 and ceiling / 2 < alpha <= ceiling)
            check(prefix + "F_gain_bound", step["delta_F_lower"] == alpha * lower / 2 and alpha * lower - L * alpha * alpha / 2 >= step["delta_F_lower"])
            check(prefix + "U_gain_bound", step["delta_U_lower"] == step["delta_F_lower"] / (ah + lam))
            check(prefix + "MSE_gain_bound", step["mean_train_MSE_decrease_lower"] == 2 * A * alpha and 4 * A * alpha - Q(8, 3) * Qz * alpha * alpha >= step["mean_train_MSE_decrease_lower"])
            summary.update(alpha=str(alpha), F_gain_lower=str(step["delta_F_lower"]), U_gain_lower=str(step["delta_U_lower"]), MSE_decrease_lower=str(step["mean_train_MSE_decrease_lower"]))
        else:
            check(prefix + "no_unqualified_step", "alpha_exact" not in step)
        step_summaries.append(summary)
    valid = sum(lengths)
    work = result["work"]
    expected = {"float_words_completed": 270336, "integer_rescalings_completed": 270336, "train_rows_completed": 64, "saved_hidden_logit_coordinates_completed": valid, "exact_dot_terms_completed": 64 * valid, "logit_square_terms_completed": valid, "target_moment_coordinates_completed": valid, "support_reports_completed": 2, "interval_quotients_completed": 16, "step_certificates_completed": 2}
    check("actual_work_matches_masks", all(work.get(k) == v for k, v in expected.items()))
    check("scheduled_dot_work_complete", work["exact_dot_terms_scheduled_upper"] == 64 * valid)
    check("heartbeat_bound", result["heartbeat_count"] == 196 + sum((n + 63) // 64 for n in lengths))
    check("no_uncompleted_scheduled_work", all(v == work[k[:-10] + "_completed"] for k, v in work.items() if k.endswith("_attempted")))
    check("primary_decision", result["direction_status"] == result["reports"][0]["direction"]["decision"])
    receipt = {"schema": "hepta.zerohead-root-aggregate-readback.v1", "passed": True, "checks": checks, "check_count": len(checks), "source_freeze_sha256": args.freeze_sha256, "originals": {"RESULT.json": result_pin, "EXACT_TRAIN_RAY.private.json": ray_pin}, "step_summaries": step_summaries, "independent_reductions_of_saved_rows": 64, "new_logit_dot_terms": 0, "new_model_calls": 0, "new_ndu_roots": 0, "new_train_fit": 0, "validation_or_test_numeric_reads": 0, "scope": "independent exact aggregate/enclosure/Taylor/work reconciliation; does not recompute hidden logits or claim rounded deployment"}
    target = Path(args.output)
    with target.open("x", encoding="utf-8") as f:
        json.dump(receipt, f, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({"passed": True, "checks": len(checks), "output": str(target)}))


if __name__ == "__main__":
    main()
