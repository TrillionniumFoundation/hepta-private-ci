"""Arithmetic readback of frozen fast-inverse results; no financial or native calls."""
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
MODULE = HERE.parent
SOURCE_COMMIT = "4174ad8c08018d41f873abb4448fe2b29d6d7a56"
RESULT_COMMIT = "0f84437032619f44dec65d643a015510712e04cd"
TOL = Fraction(1, 10**10)
RHO = Fraction(1, 10**5)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exact(value):
    if isinstance(value, Fraction):
        return value
    return Fraction.from_float(value) if isinstance(value, float) else Fraction(Decimal(str(value)))


def display_unit(text):
    value = Decimal(text.strip())
    if value.is_zero():
        return Fraction(0)
    return Fraction(Decimal((0, (1,), value.as_tuple().exponent)))


def interval(text):
    """Expand each printed endpoint by one last displayed decimal unit."""
    left, right = text.strip()[1:-1].split(",")
    return exact(left) - display_unit(left), exact(right) + display_unit(right)


def multiply(a, bounds):
    values = [a * bounds[0], a * bounds[1]]
    return min(values), max(values)


def maximum_absolute(bounds):
    return max(abs(endpoint) for pair in bounds for endpoint in pair)


def intersect(a, b):
    return max(a[0], b[0]) <= min(a[1], b[1])


def upper_float(value):
    return math.nextafter(float(value), math.inf) if value else 0.


def lower_float(value):
    return max(0., math.nextafter(float(value), -math.inf)) if value else 0.


def distance(a, b):
    return max(abs(exact(x) - exact(y)) for x, y in zip(a, b))


def same(a, b):
    return len(a) == len(b) and all(exact(x) == exact(y) for x, y in zip(a, b))


def stored_bound(row):
    return max(interval(row["root_distance_upper"])[1],
               2 * maximum_absolute([interval(v) for v in row["preconditioned_residual_enclosures"]]))


def matrix_interval(matrix, values):
    result = []
    for row in matrix:
        terms = [multiply(a, bounds) for a, bounds in zip(row, values)]
        result.append((sum(x[0] for x in terms), sum(x[1] for x in terms)))
    return result


def canonical(z, design):
    eta = [exact(c) + exact(s) * exact(v) for c, s, v in
           zip(design["center"], design["coordinate_scales"], z)]
    return eta[:6] + [exact(design["fixed_maturity"]), exact(design["fixed_coupon"]), eta[6]]


def proposal_arithmetic(row, matrix):
    """Check recorded float matvec against a conservative gamma_14 roundoff bound."""
    tests, errors = [], []
    for step in row["trace"]:
        difference = [float(y) - value for y, value in
                      zip(row["target"], step["approximate_values"])]
        for index, coefficients in enumerate(matrix):
            terms = [exact(float(a)) * exact(v) for a, v in zip(coefficients, difference)]
            ideal = sum(terms)
            observed = exact(step["numeric_update"][index])
            # Seven products and at most seven additions; gamma_14 <= 28*2^-53.
            allowance = Fraction(28, 2**53) * sum(abs(v) for v in terms)
            errors.append(abs(observed - ideal))
            tests.append(abs(observed - ideal) <= allowance)
        expected = [float(x) + update for x, update in
                    zip(step["input_coordinates"], step["numeric_update"])]
        tests.append(same(expected, step["proposed_coordinates"]))
    tests += [
        len(row["trace"]) == 2,
        same(row["trace"][0]["input_coordinates"], ["0"] * 7),
        same(row["trace"][1]["input_coordinates"], row["trace"][0]["proposed_coordinates"]),
        same(row["candidate"], row["trace"][1]["proposed_coordinates"]),
        all(abs(exact(v)) <= RHO for step in row["trace"] for v in step["proposed_coordinates"]),
    ]
    return {"passes": all(tests), "maximum_float_matvec_error": upper_float(max(errors)),
            "scope": "Stored numbers and fixed-matrix arithmetic only; no observer execution."}


def review():
    result = json.loads((HERE / "RESULTS.json").read_text())
    execution = json.loads((HERE / "EXECUTION.json").read_text())
    design_path = ROOT / "tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json"
    targets_path = ROOT / "tools/hcsn/feature_target_inverse_20261230_r2/TARGETS.json"
    design, targets = json.loads(design_path.read_text()), json.loads(targets_path.read_text())["targets"]
    manifest = json.loads((MODULE / "FROZEN_INPUTS.json").read_text())
    expected_hashes = {row["path"]: row["sha256"] for row in manifest["files"]}
    matrix = [[exact(value) for value in row] for row in design["preconditioner"]]
    positive_names = [t["name"] for t in targets[:5]]
    target_map = {t["name"]: t["target"] for t in targets}
    modes = result["modes"]
    records = modes + [result["negative_control"]]
    critical_paths = [MODULE / "model.py", MODULE / "qualify.py", design_path, targets_path]
    checks = {
        "recorded_success_source_and_tolerance": result["accepted"] is True
            and all(value is True for value in result["checks"].values())
            and result["source_commit"] == SOURCE_COMMIT
            and exact(result["target_root_tolerance"]) == TOL,
        "all_eighteen_recorded_source_identities_match": len(expected_hashes) == 18
            and result["source_sha256"] == expected_hashes,
        "four_critical_source_and_design_files_rehashed": all(sha(path) ==
            expected_hashes[str(path.relative_to(ROOT))] for path in critical_paths),
        "published_target_bytes_and_names": sha(targets_path) == result["target_sha256"]
            and len(targets) == 7
            and all([row["name"] for row in mode["results"]] == [t["name"] for t in targets] for mode in modes),
        "actual_local_provider_and_execution_match": result["provider"] == execution["provider"]
            == "ChatGPT local executor CPU fallback" and result["execution_id"] == execution["execution_id"]
            and execution["source_commit"] == SOURCE_COMMIT and execution["returncode"] == 0,
    }
    accounting = []
    for record in records:
        strict, fast = record["strict_calls"], record["fast_calls"]
        sa, fa = record["strict_attempt_log"], record["fast_attempt_log"]
        name = record.get("mode", "biased_negative_control")
        wall = record["seconds_including_shared_centers"]
        query_seconds = sum(x["seconds"] for x in strict + fast)
        item = {
            "mode": name, "state": record["state"],
            "strict_attempted": len(sa), "strict_completed": len(strict),
            "fast_attempted": len(fa), "fast_completed": len(fast),
            "failed_strict_attempts": sum(x["status"] == "failed" for x in sa),
            "failed_fast_attempts": sum(x["status"] == "failed" for x in fa),
            "reported_wall_seconds": wall, "sum_successful_query_seconds": query_seconds,
            "model_constructions": sum(x["model_constructions"] for x in fast),
            "distinct_asset_evaluations": sum(x["distinct_asset_evaluations"] for x in fast),
            "cdf_calls": sum(x["cdf_calls"] for x in fast),
            "logcdf_calls": sum(x["logcdf_calls"] for x in fast),
        }
        item["passes"] = record["state"] == "completed" and len(sa) == len(strict) == record["strict_completed_calls"]
        item["passes"] &= len(fa) == len(fast) == record["fast_completed_calls"]
        item["passes"] &= all(x["status"] == "completed" for x in sa + fa)
        item["passes"] &= all(same(x["coordinates"], y["coordinates"]) and x["purpose"] == y["purpose"]
                              for x, y in list(zip(sa, strict)) + list(zip(fa, fast)))
        item["passes"] &= query_seconds <= wall + 1e-9
        if fast:
            gaussian = record["gaussian_calls"]
            item["passes"] &= item["cdf_calls"] == gaussian["cdf"] and item["logcdf_calls"] == gaussian["logcdf"]
            item["passes"] &= sum(x["cdf_calls"] for x in fa) == gaussian["cdf"]
            item["passes"] &= sum(x["logcdf_calls"] for x in fa) == gaussian["logcdf"]
        accounting.append(item)
    checks["all_actual_attempts_and_completed_calls_retained"] = all(row["passes"] for row in accounting)
    checks["exact_global_partition_25_strict_15_fast"] = (
        [row["strict_completed"] for row in accounting] == [11, 6, 6, 2]
        and [row["fast_completed"] for row in accounting] == [0, 6, 6, 3]
        and result["strict_attempted_requests"] == result["strict_completed_requests"] == 25
        and result["fast_attempted_requests"] == result["fast_completed_requests"] == 15)
    checks["hia_value_only_native_count"] = modes[2]["gaussian_calls"]["native_calls"] == [720, 0]
    baseline, baseline_bounds = {}, {}
    for item in modes[0]["results"][:5]:
        row = item["result"]
        bound = stored_bound(row["trace"][-1])
        baseline[item["name"]], baseline_bounds[item["name"]] = row, bound
    bound_rows, proposal_rows, log_matches = [], [], []
    for mode in modes[1:]:
        for index, item in enumerate(mode["results"][:5]):
            name, row = item["name"], item["result"]
            raw = [(exact(y) - hi, exact(y) - lo) for y, (lo, hi) in
                   zip(row["target"], map(interval, row["strict_value_enclosures"]))]
            rebuilt = matrix_interval(matrix, raw)
            saved = [interval(v) for v in row["preconditioned_residual_enclosures"]]
            bound = max(2 * maximum_absolute(rebuilt), stored_bound(row))
            ref = baseline[name]
            d = distance(row["candidate"], ref["coordinates"])
            ref_error = baseline_bounds[name]
            record = {
                "mode": mode["mode"], "name": name,
                "recomputed_terminal_upper": upper_float(bound),
                "reported_simple_upper": row["root_distance_simple_upper"],
                "stored_residual_intersections": [intersect(a, b) for a, b in zip(rebuilt, saved)],
                "distance_to_strict_reference": upper_float(d),
                "distance_to_supplied_target_root_lower": lower_float(max(Fraction(0), d - ref_error)),
                "distance_to_supplied_target_root_upper": upper_float(d + ref_error),
                "strict_reference_error_upper": upper_float(ref_error),
            }
            record["passes"] = bound <= TOL and all(record["stored_residual_intersections"])
            record["passes"] &= same(row["target"], target_map[name]) and same(ref["target"], row["target"])
            record["passes"] &= same(row["committed_coordinates"], row["candidate"]) and row["applied"] is True
            record["passes"] &= same(row["canonical_theta"], canonical(row["candidate"], design))
            proposal_rows.append({"mode": mode["mode"], "name": name, **proposal_arithmetic(row, matrix)})
            bound_rows.append(record)
            first, second = row["trace"]
            log_matches += [
                same(first["approximate_values"], mode["fast_calls"][0]["values"]),
                same(second["input_coordinates"], mode["fast_calls"][index+1]["coordinates"]),
                same(second["approximate_values"], mode["fast_calls"][index+1]["values"]),
                same(row["candidate"], mode["strict_calls"][index+1]["coordinates"]),
            ]
    checks["all_five_strict_baseline_bounds_below_shared_tolerance"] = all(x <= TOL for x in baseline_bounds.values())
    checks["all_ten_fast_terminal_bounds_and_same_target_comparisons"] = len(bound_rows) == 10 and all(x["passes"] for x in bound_rows)
    checks["all_actual_two_step_proposal_arithmetic"] = all(x["passes"] for x in proposal_rows)
    checks["proposal_logs_link_exactly_to_observed_inputs"] = all(log_matches)
    controls = []
    for mode in modes:
        for index, item in enumerate(mode["results"]):
            row = item["result"]
            gate = row["admission"]
            upper = interval(gate["center_displacement_upper"])[1]
            lower = interval(gate["center_displacement_lower"])[0]
            expected = "admitted" if index < 5 else "self_map_not_verified" if index == 5 else "proved_no_root_in_box"
            passes = gate["status"] == expected
            passes &= upper <= RHO / 2 if index < 5 else (
                lower <= 3 * RHO / 2 and upper > RHO / 2 if index == 5 else lower > 3 * RHO / 2)
            if index >= 5:
                summary = mode["summary"][index]
                passes &= summary["new_strict_calls"] == summary["new_fast_calls"] == 0
            controls.append({"mode": mode["mode"], "name": item["name"], "status": gate["status"], "passes": passes})
    checks["all_admission_and_independent_no_root_controls"] = all(x["passes"] for x in controls)
    pairs = []
    for index, (left, right) in enumerate(zip(modes[1]["fast_calls"], modes[2]["fast_calls"])):
        dz = distance(left["coordinates"], right["coordinates"])
        dv = distance(left["values"], right["values"])
        pairs.append({
            "name": "shared_center" if index == 0 else positive_names[index-1],
            "purpose": left["purpose"], "exact_same_input": dz == 0,
            "coordinate_distance_upper": upper_float(dz), "observed_value_difference_upper": upper_float(dv),
            "classification": "same-input backend discrepancy" if dz == 0 else
                              "adjacent-input observation difference; not a backend error measurement",
        })
    negative_record, negative = result["negative_control"], result["negative_control"]["result"]
    raw = [(exact(y) - hi, exact(y) - lo) for y, (lo, hi) in
           zip(negative["target"], map(interval, negative["strict_value_enclosures"]))]
    rebuilt = matrix_interval(matrix, raw)
    negative_bound = max(2 * maximum_absolute(rebuilt), stored_bound(negative))
    ref = baseline[negative_record["target_name"]]
    d = distance(negative["candidate"], ref["coordinates"])
    lower = max(Fraction(0), d - baseline_bounds[negative_record["target_name"]])
    upper = d + baseline_bounds[negative_record["target_name"]]
    endpoint = negative_record["fast_calls"][-1]
    delta = [float(y) - v for y, v in zip(negative["target"], endpoint["values"])]
    ideal = [sum(exact(float(a)) * exact(v) for a, v in zip(coefficients, delta)) for coefficients in matrix]
    norm_ideal = max(abs(v) for v in ideal)
    matvec_error = max(Fraction(28, 2**53) * sum(abs(exact(float(a)) * exact(v)) for a, v in zip(coefficients, delta))
                       for coefficients in matrix)
    apparent = exact(negative_record["approximate_preconditioned_endpoint_residual"])
    same_endpoint = same(endpoint["coordinates"], negative["candidate"])
    discrepancy = maximum_absolute([(exact(v)-hi, exact(v)-lo) for v, (lo, hi) in
                                    zip(endpoint["values"], map(interval, negative["strict_value_enclosures"]))])
    negative_review = {
        "target": negative_record["target_name"], "same_target_as_strict_baseline": same(negative["target"], ref["target"]),
        "same_input_fast_endpoint_and_strict_terminal": same_endpoint,
        "apparent_preconditioned_residual": float(apparent),
        "apparent_after_same_factor_two": upper_float(2 * apparent),
        "recomputed_strict_root_upper": upper_float(negative_bound),
        "distance_to_strict_reference": upper_float(d),
        "distance_to_supplied_target_root_lower": lower_float(lower),
        "distance_to_supplied_target_root_upper": upper_float(upper),
        "biased_same_input_observation_discrepancy_upper": upper_float(discrepancy),
        "recorded_apparent_within_float_matvec_bound": abs(apparent - norm_ideal) <= matvec_error,
        "proposal_arithmetic": proposal_arithmetic(negative, matrix),
        "actual_error_exceeds_tolerance": lower > TOL,
        "source_rejected_without_applying": negative["status"] == "rejected_by_strict_residual"
            and negative["applied"] is False and same(negative["committed_coordinates"], ["0"] * 7),
    }
    checks["biased_same_input_control_and_actual_error_lower_bound"] = (
        same_endpoint and negative_review["same_target_as_strict_baseline"]
        and negative_review["recorded_apparent_within_float_matvec_bound"]
        and negative_review["proposal_arithmetic"]["passes"]
        and negative_review["actual_error_exceeds_tolerance"]
        and negative_review["source_rejected_without_applying"]
        and 2 * apparent <= TOL and negative_bound > TOL)
    stdout = [json.loads(line) for line in (HERE / "STDOUT.log").read_text().splitlines() if line]
    checks["stdout_stderr_and_final_counts_agree"] = (
        len([x for x in stdout if "mode" in x]) == 21
        and stdout[-1]["accepted"] is True and stdout[-1]["strict_attempted_requests"] == 25
        and stdout[-1]["fast_attempted_requests"] == 15 and (HERE / "STDERR.log").read_text() == "")
    return {
        "schema": "hepta.hcsn.fast-inverse.result-arithmetic-review.v1",
        "execution_id": str(uuid.uuid4()), "reviewer_role": "Independent source_model result arithmetic",
        "result_commit": RESULT_COMMIT, "scientific_execution_id": result["execution_id"],
        "reviewer_sha256": sha(Path(__file__)), "new_financial_queries": 0, "new_ode_integrations": 0,
        "new_native_calls": 0, "runtime": "Python " + platform.python_version() + "; standard library only",
        "input_sha256": {str(path.relative_to(ROOT)): sha(path) for path in
            [HERE/"RESULTS.json", HERE/"EXECUTION.json", design_path, targets_path, MODULE/"FROZEN_INPUTS.json"]},
        "checks": checks, "accepted": all(checks.values()),
        "call_accounting": accounting, "fast_terminal_arithmetic": bound_rows,
        "proposal_arithmetic": proposal_rows, "admission_arithmetic": controls,
        "same_and_adjacent_input_comparisons": pairs, "negative_control": negative_review,
        "strict_baseline_bounds": {k: upper_float(v) for k, v in baseline_bounds.items()},
        "scientific_seconds": result["runtime_seconds"], "wrapper_seconds": execution["elapsed_seconds"],
        "qualifications": [
            "Only archived values are read; no observer, solver, native library, or scientific module is imported.",
            "Printed mpmath endpoints are expanded by one last displayed decimal unit before exact Fraction arithmetic. This accounts for text formatting, not unproved observer error.",
            "The root-distance conclusions retain the frozen whole-box proof and original interval observer as assumptions.",
            "Adjacent-input output differences are not same-input backend errors. The exact shared center and the biased endpoint are explicitly distinguished.",
            "Distance bounds concern the root of the supplied target, not a noise-free generating truth. TRUTHS is never read.",
            "Both current baselines use tolerance 1e-10; the earlier 1e-18 run is not a timing baseline.",
            "One sequential sample with differing achieved terminal accuracies does not establish statistical or whole-network speed."
        ],
    }


if __name__ == "__main__":
    report = review()
    destination = HERE / "RESULT_REVIEW.json"
    destination.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, allow_nan=False))
    raise SystemExit(0 if report["accepted"] else 1)
