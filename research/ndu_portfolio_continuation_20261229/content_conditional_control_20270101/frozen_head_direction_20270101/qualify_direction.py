"""Synthetic rational controls. No natural inputs, models, or inverse roots."""
import hashlib
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
NAMES = ("robust_direction_math.py", "exact_train_ray.py", "qualify_direction.py")


def source_identity():
    return {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            for name in NAMES for raw in [(HERE / name).read_bytes()]}


def main():
    began = time.monotonic()
    out = Path(sys.argv[1])
    out.mkdir(parents=False, exist_ok=False)
    before = source_identity()
    sys.path.insert(0, str(HERE))
    sys.dont_write_bytecode = True
    from fractions import Fraction as Q
    from robust_direction_math import (
        BETA, A_H, LAMBDA, ContractError, encoded, bound_direction,
        quadratic_range, sign_of, bounded_step_certificate)
    from exact_train_ray import construct_train_ray
    work, ray_work, checks, reports = {}, {}, [], {}

    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
        if not condition:
            raise AssertionError(name)

    def heartbeat():
        if time.monotonic() - began > 45:
            raise TimeoutError("fixed synthetic arithmetic deadline")

    try:
        y = (Q(-3, 8),) * 32 + (Q(-3, 4),) * 32
        cases = [
            ("A_zero_B_positive", y, (Q(1),)*32 + (Q(-1),)*32,
             "STRICTLY_NEGATIVE", Q(0), Q(3, 32)),
            ("A_zero_B_negative", y, (Q(-1),)*32 + (Q(1),)*32,
             "STRICTLY_POSITIVE", Q(0), Q(-3, 32)),
            ("A_positive", (Q(-3, 8),)*64, (Q(1),)*64,
             "STRICTLY_POSITIVE", Q(1, 2), Q(-3, 16)),
            ("A_negative", (Q(-3, 8),)*64, (Q(-1),)*64,
             "STRICTLY_NEGATIVE", Q(-1, 2), Q(3, 16)),
            ("ratio_nonpositive", y, (Q(-5),)*32 + (Q(6),)*32,
             "STRICTLY_POSITIVE", Q(1, 4), Q(-21, 32)),
            ("unseparated", y, (Q(28),)*32 + (Q(-27),)*32,
             "UNDETERMINED", Q(1, 4), Q(39, 16)),
            ("exact_zero", (Q(-3, 8),)*64, (Q(0),)*64,
             "EXACT_ZERO", Q(0), Q(0)),
        ]
        for name, yy, dd, decision, A, B in cases:
            heartbeat()
            row = bound_direction(yy, dd, "original_common_value_guard", work)
            reports[name] = row
            check(name + ".closed_A_B", row["A"] == A and row["B"] == B)
            check(name + ".decision", row["decision"].startswith(decision))
        narrow = bound_direction(y, cases[5][2],
                                 "bounded_sigmoid_MSE_mathematical_contract", work)
        reports["unseparated_narrow"] = narrow
        check("narrow_unseparated", narrow["decision"].startswith("UNDETERMINED"))
        # Two finite image-support witnesses; strict signs follow by squaring.
        check("unknown_negative_witness",
              Q(521, 512) - BETA**2 * Q(165, 16)**2 < 0)
        check("unknown_positive_witness",
              Q(1163, 1024) - BETA**2 * Q(341, 32)**2 > 0)
        check("R_nonpositive_branch", reports["ratio_nonpositive"][
            "polynomial_refinement"]["status"] ==
            "C_OVER_A_NONPOSITIVE_ON_ALL_SUPPORT")
        check("A_zero_never_divides", reports["A_zero_B_positive"][
            "polynomial_refinement"]["status"] == "A_ZERO_EXACT_DIRECT_BRANCH")
        check("nonpositive_not_unique_label", sign_of((Q(-1), Q(0))) ==
              "NONPOSITIVE_ZERO_IS_GLOBAL_MAX_ON_DECLARED_RAY_NOT_UNIQUE")
        polynomials = [
            ((1, -2, 3), (0, 3), (2, 6, 1, 3)),
            ((-1, 2, 0), (0, 3), (-3, 1, 3, 1)),
            ((1, -8, 1), (0, 3), (-14, 1, 3, 0)),
            ((0, 2, -1), (-1, 2), (-3, 3, -1, 2)),
            ((0, 0, 3), (1, 1), (3, 3, 1, 1)),
            ((1, 0, 0), (0, 1), (0, 1, 0, 1)),
        ]
        for i, (coeff, domain, expected) in enumerate(polynomials):
            got = quadratic_range(tuple(map(Q, coeff)), Q(domain[0]), Q(domain[1]), work)
            check("quadratic_closed_" + str(i), got == tuple(map(Q, expected)))
        ray = {"speech_weighted_logit_square_mean": Q(1), "alpha_cap_exact": Q(1, 8)}
        direction = {"F_direction_interval": (Q(1, 8), Q(1, 4)), "A": Q(1, 4)}
        step = bounded_step_certificate(direction, ray, work)
        check("step_exact_alpha", step["alpha_exact"] == Q(1, 32))
        check("step_exact_F_MSE", step["delta_F_lower"] == Q(1, 512)
              and step["mean_train_MSE_decrease_lower"] == Q(1, 64))
        check("step_exact_U", step["delta_U_lower"] == Q(1, 512)/(A_H+LAMBDA))
        zero = bounded_step_certificate(
            {"F_direction_interval": (Q(0), Q(0)), "A": Q(0)},
            {"speech_weighted_logit_square_mean": Q(0), "alpha_cap_exact": Q(1)}, work)
        check("zero_Q_zero_gain", zero["status"] == "ZERO_LOGITS_NO_TRAINING_CHANGE")
        blocked = bounded_step_certificate(
            {"F_direction_interval": (Q(1, 8), Q(1, 4)), "A": Q(-1)}, ray, work)
        check("NDU_does_not_imply_MSE", blocked["status"] ==
              "NO_SIMULTANEOUS_TRAIN_MSE_GAIN_CERTIFICATE")
        too_small = bounded_step_certificate(direction, {
            "speech_weighted_logit_square_mean": Q(1),
            "alpha_cap_exact": Q(1, 1 << 1075)}, work)
        check("no_binary64_step", too_small["status"] ==
              "NO_POSITIVE_BINARY64_STEP_BELOW_CERTIFIED_CEILING")
        denied = False
        try:
            bounded_step_certificate(direction, {
                "speech_weighted_logit_square_mean": Q(0), "alpha_cap_exact": Q(1)}, work)
        except ContractError:
            denied = True
        check("inconsistent_zero_Q_denied", denied)
        # One exact stored-word affine case: z=3/4, t=1/2, length=1 for all rows.
        hidden = [0.0] * (64 * 64)
        for row in range(64):
            hidden[row * 64] = 1.0
        weight = [0.0] * (4096 * 64)
        weight[0] = 0.5
        bias = [0.0] * 4096
        bias[0] = 0.25
        pcm = [0] * (64 * 4096)
        for row in range(64):
            pcm[row * 4096] = 16384
        yy, dd, actual_ray = construct_train_ray(
            tuple(hidden), tuple(weight), tuple(bias), tuple(pcm),
            (1,) * 64, ray_work, heartbeat)
        check("exact_ray_y_dy", yy == (Q(-3, 8),)*64 and dd == (Q(3, 8),)*64)
        check("exact_ray_cap", actual_ray["alpha_cap_exact"] == Q(4, 9))
        check("exact_ray_Q", actual_ray["speech_weighted_logit_square_mean"] == Q(9, 32))
        expected = {
            "float_words_attempted": 270336, "float_words_completed": 270336,
            "integer_rescalings_attempted": 270336, "integer_rescalings_completed": 270336,
            "train_rows_attempted": 64, "train_rows_completed": 64,
            "saved_hidden_logit_coordinates_attempted": 64,
            "saved_hidden_logit_coordinates_completed": 64,
            "exact_dot_terms_scheduled_upper": 4096, "exact_dot_terms_completed": 4096,
            "logit_square_terms_attempted": 64, "logit_square_terms_completed": 64,
            "target_moment_coordinates_attempted": 64, "target_moment_coordinates_completed": 64}
        check("exact_ray_work", ray_work == expected)
        check("exact_proof_work", work == {
            "support_reports_attempted": 8, "support_reports_completed": 8,
            "quadratic_points_attempted": 71, "quadratic_points_completed": 71,
            "interval_quotients_attempted": 64, "interval_quotients_completed": 64,
            "step_certificates_attempted": 5, "step_certificates_completed": 4})
        after = source_identity()
        check("source_unchanged", before == after)
        result = dict(
            schema="hepta.frozen-head-direction-synthetic-controls.v1",
            passed=True, checks=checks, reports=reports, step=step,
            exact_ray=actual_ray, work=work, ray_work=ray_work,
            expected_denials=1, source_before=before, source_after=after,
            elapsed_seconds=time.monotonic()-began,
            natural_input_reads=0, natural_model_calls=0,
            new_inverse_roots=0, sqrt_or_isqrt_calls=0, optimizer_calls=0)
        with (out / "RESULT.json").open("x", encoding="utf-8") as stream:
            json.dump(encoded(result), stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
        print(json.dumps({"passed": True, "checks": len(checks)}))

    except BaseException as error:
        failure = dict(schema="hepta.frozen-head-direction-synthetic-controls.v1",
                       passed=False, error_type=type(error).__name__,
                       error_message=str(error)[:1024], checks=checks,
                       work=work, ray_work=ray_work, source_before=before,
                       elapsed_seconds=time.monotonic()-began,
                       new_inverse_roots=0, natural_input_reads=0,
                       natural_model_calls=0, automatic_retry=False)
        with (out / "FAILURE.json").open("x", encoding="utf-8") as stream:
            json.dump(encoded(failure), stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
        raise


if __name__ == "__main__":
    main()
