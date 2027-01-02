"""Read-only exact aggregate audit; no candidate imports or coordinate dot products."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import sys
import time

PINS = {
    "result": (96878, "9f4130b61baa597bf116cd07c17b19e87fb551a298a933816b9360531d4f7adc"),
    "ray": (161767, "25273e2a3e8260b88b4e0545d5dc2bc99c388e8a02b5fb42ba93f90b97f75e41"),
}
FREEZE = "fc18bc5c0bbdb16d2872fce212cb53996cd66a68699ac81439ee18b1125ec4d6"
BETA = Q(3602879701896397, 1 << 55)
AH = Q(2296835809958953, 1 << 51)
LAM = Q(5764607523034235, 1 << 60)
SIGN = "STRICTLY_NEGATIVE_FOR_ALL_IMAGE_ATOMS_IN_THIS_SUPPORT"


def pairs(items):
    obj = {}
    for key, value in items:
        if key in obj:
            raise ValueError("duplicate JSON field")
        obj[key] = value
    return obj


def decoded(x):
    if type(x) is dict and set(x) == {"numerator", "denominator"}:
        if any(type(v) is not str or len(v) > 16384 for v in x.values()):
            raise ValueError("bounded rational strings")
        n, d = int(x["numerator"]), int(x["denominator"])
        q = Q(n, d)
        if d <= 0 or (q.numerator, q.denominator) != (n, d):
            raise ValueError("positive canonical rational")
        return q
    if type(x) is dict:
        return {k: decoded(v) for k, v in x.items()}
    if type(x) is list:
        return [decoded(v) for v in x]
    return x


def encode(x):
    if type(x) is Q:
        return {"numerator": str(x.numerator), "denominator": str(x.denominator)}
    if type(x) is dict:
        return {k: encode(v) for k, v in x.items()}
    if type(x) in (list, tuple):
        return [encode(v) for v in x]
    return x


def read(path, key):
    p = Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_size != PINS[key][0]:
        raise ValueError("pinned regular original")
    before = p.stat()
    raw = p.read_bytes()
    after = p.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if tuple(getattr(before, k) for k in fields) != tuple(getattr(after, k) for k in fields):
        raise ValueError("original changed during read")
    if (len(raw), hashlib.sha256(raw).hexdigest()) != PINS[key]:
        raise ValueError("original bytes differ")
    obj = json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda _: (
        _ for _ in ()).throw(ValueError("finite JSON")))
    return decoded(obj)


def extrema(poly, left, right):
    a, b, c = poly
    if left > right:
        raise ValueError("empty extremum interval")
    points = [left, right]
    if a and left < -b / (2 * a) < right:
        points.append(-b / (2 * a))
    values = [(a * x + b) * x + c for x in points]
    return min(values), max(values), len(points)


def quotient(xs, ds):
    if not 0 < ds[0] <= ds[1]:
        raise ValueError("positive denominator interval")
    values = [x / d for x in xs for d in ds]
    return min(values), max(values)


def main():
    began = time.perf_counter()
    ap = argparse.ArgumentParser()
    for key in ("result", "ray", "output"):
        ap.add_argument("--" + key, required=True)
    args = ap.parse_args()
    sys.set_int_max_str_digits(16384)
    result, saved = read(args.result, "result"), read(args.ray, "ray")
    checks = []
    def check(name, ok):
        if time.perf_counter() - began > 30:
            raise TimeoutError("readback deadline")
        checks.append({"name": name, "passed": bool(ok)})
        if not ok:
            raise AssertionError(name)
    check("source_and_schema", result["source_freeze_sha256"] == FREEZE and
          result["schema"] == "hepta.oof-output-direction-actual.v1")
    check("completed_original", result["functional_completion"] is True and
          result["inputs_unchanged"] is True and result["error"] is None)
    pin = {"bytes": PINS["ray"][0], "sha256": PINS["ray"][1]}
    check("private_original_pin", result["private_artifacts"]["EXACT_OOF_RAYS.private.json"] == pin)
    check("same_binding_summary", result["input_bindings_identity"] == saved["input_bindings_identity"] and
          result["output_polynomial_summary"] == saved["polynomial_summary"])
    check("ridge_order", result["ridge_order"] == saved["ridge_order"] == [1e-6, .001, 1., 1000.])
    zero = ("model_calls", "tanh_calls", "fits_or_svd", "ndu_inverse_roots",
            "sqrt_or_isqrt_calls", "weights_written")
    false = ("torch_imported", "numpy_imported", "image_atoms_read_or_reconstructed",
             "validation_test_numeric_inputs_read", "production_adoption_authorized",
             "finite_step_selected", "finite_weight_edit_performed",
             "head_scaling_equivalence_claimed", "global_simplex_optimality_claimed",
             "old_OOF_summaries_used_for_new_numeric_decision")
    check("actual_scope", all(result[k] == 0 for k in zero) and all(result[k] is False for k in false))
    check("three_profile_word_comparisons", result["parameter_word_exact_comparisons"] == 3)
    check("no_selected_step_or_ridge", result["alpha_selected"] is None and result["lambda_selected"] is None)
    lengths, rays = saved["lengths"], saved["rays"]
    check("fixed_shapes", len(lengths) == 64 and len(rays) == len(result["reports"]) == 4 and
          all(type(n) is int and 1 <= n <= 4096 for n in lengths))
    check("fixed_support_and_profile", result["primary_support"] == "original_common_value_guard" and
          BETA >= 0 and BETA * 4 <= 1 and AH > LAM >= 0)
    summaries, points = [], 0
    common_c = rays[0]["mse_C"]
    for k, ray in enumerate(rays):
        pre = "ray" + str(k) + "."
        c, aa, qq, yy, dd = (ray[n] for n in
                            ("mse_C", "mse_A", "mse_Q", "speech_y_zero", "speech_dy_zero"))
        check(pre+"shape", ray["index"] == k and all(len(v) == 64 for v in (c, aa, qq, yy, dd)) and
              all(type(x) is Q for row in (c, aa, qq, yy, dd) for x in row))
        check(pre+"C_A_Q_bounds", c == common_c and all(0 <= x <= 1 for x in c+qq) and
              all(a*a <= ci*qi for a, ci, qi in zip(aa, c, qq)))
        check(pre+"exact_atom_identities", dd == aa and yy == [-Q(1,4)-ci/2 for ci in c])
        mean, second = sum(yy, Q(0))/64, sum((x*x for x in yy), Q(0))/64
        variance = second - mean*mean
        A = sum(dd, Q(0))/128
        B = sum((y*d for y,d in zip(yy, dd)), Q(0))/128
        qbar = sum(qq, Q(0))/128
        check(pre+"aggregate_bounds", variance >= 0 and 0 <= qbar <= Q(1,2) and A*A <= qbar/2)
        report, left, right = result["reports"][k], Q(-4), Q(0)
        d = report["direction"]
        check(pre+"report_identity", report["index"] == k and report["ridge"] == result["ridge_order"][k])
        check(pre+"profile", (d["beta_word_exact"], d["a_H_word_exact"], d["lambda_word_exact"]) ==
              (BETA, AH, LAM) and d["image_support"] == [left,right] and
              d["support_key"] == "original_common_value_guard" and d["image_mass"] == Q(1,2) and
              d["uniform_atoms"] == 128)
        check(pre+"aggregate_equalities", (d["A"], d["B"], d["speech_mean"], d["speech_variance"]) ==
              (A, B, mean, variance))
        vlpoly = (Q(1,4), -mean/2, variance/2+mean*mean/4)
        vhpoly = (Q(-1,4), (left+right-mean)/2, variance/2+mean*mean/4-left*right/2)
        lowex, highex = extrema(vlpoly,left,right), extrema(vhpoly,left,right)
        points += lowex[2]+highex[2]
        vlo, vhi = lowex[0], highex[1]
        slo, shi = 1+vlo/(2+vlo), 1+vhi/2
        check(pre+"variance_and_sqrt", 0 <= vlo <= vhi and
              d["variance_interval"] == [vlo,vhi] and d["sqrt_interval_rational"] == [slo,shi] and
              slo*slo <= 1+vlo and shi*shi >= 1+vhi)
        mu = ((mean+left)/2, (mean+right)/2)
        cross = [B-A*x for x in mu]
        rat = quotient((min(cross),max(cross)),(slo,shi))
        lower, upper = A-BETA*rat[1], A-BETA*rat[0]
        check(pre+"mean_and_coarse", d["mu_interval"] == list(mu) and
              d["coarse_F_direction"] == [lower,upper])

        if A:
            rlo, rhi = B/A-mu[1], B/A-mu[0]
            top = 1+BETA*max(Q(0),-rlo)
            bracket = None
            if rhi <= 0:
                bracket = Q(1)
            else:
                intercept = B/A-mean/2
                poly = (Q(1,4)-BETA*BETA/4,
                        -mean/2+BETA*BETA*intercept,
                        1+variance/2+mean*mean/4-BETA*BETA*intercept*intercept)
                domain = (left,min(right,2*intercept))
                ex = extrema(poly,*domain)
                points += ex[2]
                pr = d["polynomial_refinement"]
                x = pr["argmin"]
                check(pre+"P_polynomial", pr["polynomial"] == list(poly) and
                      pr["positive_ratio_domain"] == list(domain) and
                      pr["ratio_range"] == [rlo,rhi] and pr["minimum"] == ex[0])
                check(pre+"P_minimum_witness", domain[0] <= x <= domain[1] and
                      (poly[0]*x+poly[1])*x+poly[2] == ex[0])
                if ex[0] > 0:
                    bracket = min(Q(1),ex[0]/(shi*(shi+BETA*rhi)))
                    check(pre+"positive_bracket", pr["positive_bracket_lower"] == bracket)
            if bracket is not None:
                values = [A*bracket,A*top]
                lower,upper = max(lower,min(values)),min(upper,max(values))
        check(pre+"refined_enclosure", lower <= upper and d["F_direction_interval"] == [lower,upper])
        check(pre+"strict_negative_direction", upper < 0 and d["decision"] == SIGN)
        check(pre+"U_enclosure", d["U_direction_interval"] == list(quotient((lower,upper),(AH-LAM,AH+LAM))))
        check(pre+"claimed_scope", d["OOF_derivative_computed"] is True and
              d["output_path"] == "alpha_times_stored_post_tanh_output" and
              d["unique_maximum_claimed"] is False and
              d["global_simplex_optimality_claimed"] is False and d["finite_step_selected"] is False)
        summaries.append({"index":k,"ridge":report["ridge"],"speech_mean":mean,
            "speech_second_moment":second,"speech_variance":variance,"A":A,"B":B,
            "speech_weighted_output_square":qbar,"F_direction_interval":[lower,upper]})
    valid, work = sum(lengths), result["work"]
    expected = {"target_rows":64,"target_square_terms":valid,"output_rays":4,
                "output_rows":256,"output_words":4*valid,"target_products":4*valid,
                "output_square_terms":4*valid,"support_reports":4,
                "interval_quotients":32,"quadratic_points":points}
    check("all_original_work_reconciled", set(work) == {k+s for k in expected for s in ("_attempted","_completed")} and
          all(type(work[k+s]) is int and work[k+s] == value
              for k,value in expected.items() for s in ("_attempted","_completed")))
    check("work_below_original_caps", set(result["work_caps"]) == set(work) and
          all(work[k] <= result["work_caps"][k] for k in work))
    io = result["input_io"]
    check("input_word_and_mask_counts", io["binary64_words_validated"] == 4*262144 and
          io["pcm_int16_decoded"] == 262144 and io["length_words_decoded"] == 64 and
          io["metadata_rows_checked"] == 64 and io["pcm_padding_values_checked"] == 262144-valid)
    check("heartbeat_and_summary", result["heartbeat_count"] == 320 and
          saved["polynomial_summary"]["valid_coordinates_per_ray"] == valid and
          saved["polynomial_summary"]["rays"] == 4 and
          saved["polynomial_summary"]["rows_per_ray"] == 64 and
          saved["polynomial_summary"]["scale_denominator_exponent"] == 1074)
    summary = saved["polynomial_summary"]
    check("reported_local_integer_caps",
          summary["peak_output_scaled_integer_bits"] <= 1075 and
          summary["peak_row_dot_integer_bits"] <= 1102 and
          summary["peak_row_square_integer_bits"] <= 2161)
    check("all_four_reported_signs", result["direction_status"] == [SIGN]*4)
    check("originals_unchanged", read(args.result,"result") == result and read(args.ray,"ray") == saved)
    receipt = {"schema":"hepta.oof-output-independent-readback.v3","passed":True,
        "reader_version":3,"prior_failed_reader_executions":2,
        "prior_failed_reader_saved_row_aggregate_reductions":64,
        "current_reader_saved_row_aggregate_reductions":256,
        "cumulative_numeric_reader_saved_row_aggregate_reductions":320,
        "prior_failures":["v1: profile word count expected 0 instead of 3",
                          "v2: inherited tanh metadata field absent in OOF schema"],
        "cumulative_work_scope":"numeric readers only; excludes separate metadata/schema inspection I/O",
        "actual_source_freeze_sha256":FREEZE,
        "originals":{key:{"bytes":pin[0],"sha256":pin[1]} for key,pin in PINS.items()},
        "checks":checks,"check_count":len(checks),"ray_summaries":summaries,
        "theorem_blob":"3738585691d84ec36c4125c10189bed3b888d1da",
        "zero_unique_on_original_nonnegative_simplex_for_each_admissible_fixed_image_law":True,
        "signed_portfolio_or_finite_step_selected":False,
        "new_saved_row_aggregate_reductions":256,"new_coordinate_dot_products":0,
        "new_model_calls":0,"new_inverse_roots":0,"new_fits":0,
        "new_sqrt_or_isqrt_calls":0,"new_validation_test_numeric_reads":0,
        "independent_original_bytes_read":2*sum(pin[0] for pin in PINS.values()),
        "original_count_reconciliation":expected,
        "scope":"saved exact rows, moments, rational bounds and reported work; not raw-coordinate replay or OS-work attestation",
        "seconds":time.perf_counter()-began}
    target = Path(args.output)
    with target.open("x",encoding="utf-8") as f:
        json.dump(encode(receipt),f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")
    print(json.dumps({"passed":True,"checks":len(checks),"output":str(target)}))


if __name__ == "__main__":
    main()
