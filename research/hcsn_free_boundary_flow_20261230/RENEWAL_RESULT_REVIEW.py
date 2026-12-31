"""Read-only saved-output audit; stdlib only, no model/reference evaluation."""
import argparse
import ast
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

OUTPUTS = ("expected_count", "event_rate", "first_spike_probability")
COORDINATES = ("x", "mu", "sigma", "r", "T")
PROTOCOL_SHA = "eb28426d6ac200a8a7067f388aed39d352cf986a551e3dd17da894a907d8f803"
PUBLICATION = "4f3ffc2cadbdf1bd1a89c76308dbbc1c4539c48d"
SOURCE_DIR = Path("tools/hcsn/renewal_boundary_20261230")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    def reject(value):
        raise ValueError("nonstandard JSON number: "+value)
    return json.loads(path.read_text(), parse_constant=reject)


def scaled(a, b):
    return abs(a-b)/max(1., abs(a), abs(b))


def literal(n):
    """Only declared literal arithmetic; never executes imported module code."""
    if isinstance(n, ast.Constant):
        return n.value
    if isinstance(n, (ast.Tuple, ast.List)):
        return [literal(x) for x in n.elts]
    if isinstance(n, ast.Dict):
        return {literal(k): literal(v) for k, v in zip(n.keys, n.values)}
    if isinstance(n, ast.UnaryOp):
        if isinstance(n.op, ast.USub):
            return -literal(n.operand)
        if isinstance(n.op, ast.UAdd):
            return literal(n.operand)
    if isinstance(n, ast.BinOp):
        a, b = literal(n.left), literal(n.right)
        if isinstance(n.op, ast.Add):
            return a+b
        if isinstance(n.op, ast.Sub):
            return a-b
        if isinstance(n.op, ast.Mult):
            return a*b
        if isinstance(n.op, ast.Div):
            return a/b
        if isinstance(n.op, ast.Pow):
            return a**b
    raise ValueError("nonliteral input declaration")


def declarations(path):
    return {n.targets[0].id: literal(n.value) for n in ast.parse(path.read_bytes()).body
            if isinstance(n, ast.Assign)}


def expected_structure():
    groups = {
        1: ("frozen_source_identity", "predeclared_protocol_frozen", "predeclared_case_names",
            "predeclared_high_precision_names", "predeclared_inverse_names",
            "predeclared_boundary_case_names", "predeclared_boundary_rejection_names",
            "predeclared_rejection_names", "total_forward_attempts", "total_forward_completions",
            "normal_tail_entry_attempts", "normal_tail_entry_completions", "source_bytes_unchanged",
            "predeclared_check_count"),
        20: ("finite_forward", "finite_BP", "expected_count_range", "tail_probabilities_nonincreasing",
             "nonnegative_probability_and_flux_terms", "inactive_terms_zero", "last_term_identically_zero",
             "count_time_derivative_is_flux", "count_drift_derivative_nonpositive",
             "count_refractory_derivative_nonpositive", "first_spike_has_no_refractory_derivative",
             "count_is_sum_of_tail_probabilities"),
        60: ("independent_forward", "independent_BP"),
        3: ("boundary_original_tensor_graph", "boundary_finite_forward", "boundary_finite_BP"),
        9: ("boundary_independent_forward", "boundary_common_scale_null_direction"),
        4: ("boundary_reject_invalid_input", "inverse_known_drift", "inverse_stored_count",
            "inverse_independent_count", "inverse_forward_budget", "inverse_actual_forward_accounting",
            "inverse_no_backward", "inverse_template_unchanged"),
    }
    out = Counter({name: number for number, names in groups.items() for name in names})
    out.update(boundary_independent_gradient_coordinate=54, boundary_actual_entry_count=12,
               high_precision_forward=18, high_precision_two_level_stability=6,
               reject_invalid_input=29, actual_predeclared_entry_count=16)
    return out


def inverse_review(row, iterations, check):
    name, res = row["name"], row["result"]
    records, target = res["evaluations"], res["target"]
    check(name+":forward_count", len(records) == res["forward_evaluations"] <= iterations+3)
    check(name+":target", target == row["independent_target"])
    check(name+":endpoints", records[0]["mu"] == -2. and records[1]["mu"] == 2.)
    upper, lower = records[0]["expected_count"], records[1]["expected_count"]
    check(name+":range", lower <= target <= upper)
    lo, hi, selected, status = -2., 2., None, "iteration_budget_reached"
    trials = records[2:-1]
    if target == upper or target == lower:
        selected, status = (lo if target == upper else hi), "stored_endpoint_match"
        check(name+":no_midpoints", not trials)
    else:
        for index, item in enumerate(trials):
            middle = (lo+hi)/2
            check(name+":midpoint:"+str(index), item["mu"] == middle and lo < middle < hi)
            if item["expected_count"] == target:
                selected, status = middle, "stored_output_match"
                check(name+":stop_at_match", index == len(trials)-1)
                break
            if item["expected_count"] > target:
                lo = middle
            else:
                hi = middle
        if selected is None:
            if len(trials) < iterations:
                status = "stored_bracket_precision_exhausted"
                check(name+":precision_exhaustion", (lo+hi)/2 in (lo, hi))
            selected = (lo+hi)/2
    check(name+":trace_result", res["mu"] == selected and res["status"] == status and res["bracket"] == [lo, hi])
    check(name+":last_evaluation", records[-1]["mu"] == selected and records[-1]["expected_count"] == res["achieved_count"])
    check(name+":residual", res["stored_residual"] == res["achieved_count"]-target)
    check(name+":no_backward_optimizer", row["actual_backward_delta"] == res["backward_calls"] == res["optimizer_updates"] == 0)
    return {"name": name, "known_mu": row["known_mu"], "selected_mu": selected,
            "mu_absolute_error": abs(selected-row["known_mu"]), "target": target,
            "stored_count_scaled_error": scaled(res["achieved_count"], target),
            "independent_count_scaled_error": scaled(row["independent_selected_count"], target),
            "forward_evaluations": len(records), "middle_evaluations": len(trials),
            "status": status, "stored_bracket": res["bracket"],
            "known_mu_in_stored_bracket": lo <= row["known_mu"] <= hi,
            "scope": "replay of stored decisions; no new evaluation or root enclosure"}


def run(args, report, check):
    root, raw = args.repo_root.resolve(), args.raw.resolve()
    folder, source = raw.parent, root/SOURCE_DIR
    original = raw.read_bytes()
    check("pinned_raw", digest(original) == args.expected_raw_sha256)
    data, protocol = read_json(raw), read_json(source/"PROTOCOL.json")
    report["input"] = {"name": raw.name, "bytes": len(original), "sha256": digest(original),
                       "publication_commit": PUBLICATION, "protocol_sha256": PROTOCOL_SHA}
    check("pinned_protocol", digest((source/"PROTOCOL.json").read_bytes()) == PROTOCOL_SHA)
    check("embedded_protocol", data["protocol"] == protocol and protocol["frozen"] is True)
    declared, bc = declarations(source/"cases.py"), declarations(source/"boundary_controls.py")
    identities = {}
    for name, sha in data["source_sha256"].items():
        if Path(name).name != name or name not in tuple(protocol["source_sha256"])+("PROTOCOL.json",):
            check("unexpected_source_name:"+name, False)
            continue
        content = (source/name).read_bytes()
        identities[name] = {"bytes": len(content), "sha256": digest(content)}
        check("source:"+name, digest(content) == sha == protocol["source_sha256"].get(name, PROTOCOL_SHA))
    check("source_count", len(identities) == 9)
    report["source_identities"] = identities
    records = data["check_records"]
    check("568_records", data["checks"] == len(records) == protocol["expected_total_checks"] == 568)
    check("unique_records", len(set((r["name"], json.dumps(r["detail"], sort_keys=True)) for r in records)) == len(records))
    check("check_structure", Counter(r["name"] for r in records) == expected_structure())
    check("failure_consistency", data["failures"] == [r for r in records if not r["passed"]])
    check("qualification_all_passed", data["all_passed"] is True and not data["failures"]
          and all(r["passed"] is True for r in records))
    report["qualification"] = {"checks": data["checks"], "failures": data["failures"],
                               "structure": dict(Counter(r["name"] for r in records))}
    check("case_names", [r["name"] for r in data["cases"]] == protocol["case_names"])
    case_inputs, main_rows, coordinates = dict(declared["CASES"]), [], []
    for row in data["cases"]:
        name, parameters = row["name"], row["parameters"]
        check(name+":input", parameters == case_inputs[name])
        values, gradients = row["values"], row["BP_gradients"]
        errors, derivative_errors, full_errors = {}, {}, {}
        for key in OUTPUTS:
            errors[key] = scaled(values[key], row["reference_values"][key])
            check(name+":"+key+":gradient_length", len(gradients[key]) == len(row["reference_gradients"][key]) == 5)
            full_errors[key] = []
            for coordinate, a, b in zip(COORDINATES, gradients[key], row["reference_gradients"][key]):
                error = scaled(a, b)
                full_errors[key].append(error)
                coordinates.append({"case": name, "output": key, "coordinate": coordinate,
                                    "BP": a, "reference": b, "absolute_error": abs(a-b),
                                    "scale": max(1., abs(a), abs(b)), "scaled_error": error,
                                    "relative_to_reference": abs(a-b)/abs(b) if b else None})
            derivative_errors[key] = max(full_errors[key])
            check(name+":"+key+":saved_errors", errors[key] == row["value_scaled_errors"][key]
                  and derivative_errors[key] == row["derivative_scaled_errors"][key])
            check(name+":"+key+":frozen_thresholds", errors[key] <= protocol["value_scaled_tolerance"]
                  and derivative_errors[key] <= protocol["derivative_scaled_tolerance"])
        probabilities, densities, elapsed = (row[k] for k in
            ("tail_count_probabilities", "arrival_densities", "residual_times"))
        check(name+":term_arrays", len(probabilities) == len(densities) == len(elapsed) == 65)
        cap = math.ceil(Fraction(parameters[4])/Fraction(parameters[3]))
        active = sum(Fraction(parameters[4])-n*Fraction(parameters[3]) > 0 for n in range(65))
        check(name+":clocks", row["count_upper_bound"] == cap
              and row["active_terms"] == sum(t > 0 for t in elapsed) and row["reference_active_terms"] == active)
        check(name+":inactive_terms", all(t > 0 or (p == 0 and f == 0)
              for t, p, f in zip(elapsed, probabilities, densities)) and probabilities[-1] == densities[-1] == 0.)
        tol = protocol["value_scaled_tolerance"]
        check(name+":probability_range", min(probabilities+densities) >= -tol and max(probabilities) <= 1+tol
              and -tol <= values["expected_count"] <= cap+tol and all(a+tol >= b for a, b in zip(probabilities, probabilities[1:])))
        count_error, flux_error = (scaled(values[k], math.fsum(v)) for k, v in
                                  (("expected_count", probabilities), ("event_rate", densities)))
        time_error = scaled(gradients["expected_count"][4], values["event_rate"])
        check(name+":count_flux_identities", max(count_error, flux_error, time_error)
              <= protocol["derivative_scaled_tolerance"] and values["first_spike_probability"] == probabilities[0])
        check(name+":signs_and_first_r", gradients["expected_count"][1] <= protocol["derivative_scaled_tolerance"]
              and gradients["expected_count"][3] <= protocol["derivative_scaled_tolerance"]
              and gradients["first_spike_probability"][3] == 0.)
        main_rows.append({"name": name, "values": values, "value_scaled_errors": errors,
                          "derivative_scaled_errors": derivative_errors, "derivative_errors_by_coordinate": full_errors,
                          "M_T_vs_j_scaled_error": time_error, "count_sum_scaled_error": count_error,
                          "flux_sum_scaled_error": flux_error, "torch_active_terms": row["active_terms"],
                          "exact_clock_active_terms": active,
                          "zero_readouts": [k for k in OUTPUTS if values[k] == 0.],
                          "M_mu": gradients["expected_count"][1], "M_r": gradients["expected_count"][3]})
    report["main_cases"] = main_rows
    report["largest_gradient_coordinate_errors"] = sorted(coordinates, key=lambda x: x["scaled_error"], reverse=True)[:10]
    boundary, boundary_rows = data["boundary_controls"], []
    check("boundary_names", [r["name"] for r in boundary["records"]] == protocol["boundary_case_names"])
    check("boundary_99", boundary["expected_success_check_count"] == protocol["boundary_expected_checks"] == 99)
    for row, declaration in zip(boundary["records"], bc["CASES"]):
        name, (B, V, *_) = row["name"], row["parameters6"]
        check(name+":input", row["parameters6"] == declaration[1])
        details = {}
        for key in OUTPUTS:
            saved, observed = row["readouts"][key], row["BP_gradients"][key]
            expected = saved["reference_gradients6"]
            chain = [-saved["reference_x_derivative"]/B, saved["reference_x_derivative"]/V]
            check(name+":"+key+":boundary_chain", expected[:2] == chain and len(expected) == len(observed) == 6)
            errors = [scaled(a, b) for a, b in zip(observed, expected)]
            value_error = scaled(row["values"][key], saved["reference_value"])
            left, right = B*observed[0], V*observed[1]
            residual = left+right
            gauge_error = abs(residual)/max(1., abs(left), abs(right))
            check(name+":"+key+":saved_statistics", errors == saved["gradient_scaled_errors6"]
                  and value_error == saved["value_scaled_error"] and residual == saved["common_scale_residual"]
                  and [left, right] == saved["common_scale_products"] and gauge_error == saved["common_scale_scaled_error"])
            check(name+":"+key+":frozen_thresholds", max(errors+[gauge_error]) <= protocol["derivative_scaled_tolerance"]
                  and value_error <= protocol["value_scaled_tolerance"])
            details[key] = {"gradient_scaled_errors6": errors, "value_scaled_error": value_error,
                            "gauge_residual": residual, "gauge_scaled_error": gauge_error}
        boundary_rows.append({"name": name, "readouts": details,
                              "wrapper_log_distance": row["wrapper_log_distance"],
                              "reference_log_distance": row["reference_log_distance"]})
    check("boundary_counts", boundary["entry_count_deltas"] == boundary["expected_entry_count_deltas"] == bc["EXPECTED_COUNT_DELTAS"])
    report["boundary_cases"] = boundary_rows
    check("precision_names", [r["name"] for r in data["high_precision"]] == protocol["high_precision_cases"])
    precision_rows, by_name = [], {r["name"]: r for r in data["cases"]}
    for row in data["high_precision"]:
        name, (low, high) = row["name"], row["levels"]
        check(name+":precision_levels", [low["digits"], high["digits"]] == protocol["high_precision_digits"])
        errors = {k: scaled(by_name[name]["values"][k], high[k]) for k in OUTPUTS}
        with localcontext() as context:
            context.prec = 120
            stability = max(abs(Decimal(low["decimal_values"][k])-Decimal(high["decimal_values"][k]))
                            /max(Decimal(1), abs(Decimal(high["decimal_values"][k]))) for k in OUTPUTS)
        check(name+":precision_statistics", errors == row["value_scaled_errors"] and stability == Decimal(row["stability_scaled"]))
        check(name+":precision_thresholds", max(errors.values()) <= protocol["value_scaled_tolerance"]
              and stability <= Decimal(protocol["high_precision_stability_tolerance"]))
        precision_rows.append({"name": name, "value_scaled_errors": errors, "stability_scaled": str(stability)})
    report["saved_high_precision_comparisons"] = precision_rows
    check("inverse_names", [r["name"] for r in data["inverse_controls"]] == protocol["inverse_names"])
    inverses = []
    for row, declaration in zip(data["inverse_controls"], declared["INVERSE_CASES"]):
        check(row["name"]+":input", row["template"] == declaration[1] and row["known_mu"] == declaration[2])
        summary = inverse_review(row, protocol["inverse_iterations"], check)
        check(row["name"]+":frozen_thresholds", summary["mu_absolute_error"] <= protocol["inverse_drift_tolerance"]
              and max(summary["stored_count_scaled_error"], summary["independent_count_scaled_error"])
              <= protocol["value_scaled_tolerance"])
        inverses.append(summary)
    report["inverse_saved_value_replays"] = inverses
    check("main_rejections", [r["name"] for r in data["rejections"]] == protocol["rejection_names"])
    check("boundary_rejections", [r["name"] for r in boundary["rejections"]] == protocol["boundary_rejection_names"]
          and all(r["rejected"] for r in boundary["rejections"]))
    check("33_rejections", len(data["rejections"])+len(boundary["rejections"]) == 33)
    counts = data["execution_counts"]
    for key, expected in protocol["expected_execution_counts"].items():
        check("actual_entry:"+key, counts[key] == expected)
    inverse_total = sum(r["forward_evaluations"] for r in inverses)
    check("forward_cost", counts["torch_renewal_calls"] == 50+inverse_total
          and counts["torch_renewal_completed"] == 27+inverse_total)
    check("normal_tail_cost", counts["torch_log_ndtr_calls"] == counts["torch_log_ndtr_completed"] == counts["torch_renewal_completed"])
    report["execution_counts"], report["inverse_total_forward_evaluations"] = counts, inverse_total
    report["environment"], report["cost"] = data["environment"], data["cost"]
    environment, receipt, summary = (read_json(folder/name) for name in
                                      ("environment.json", "RECEIPT.json", "result_summary.json"))
    check("preflight_actual_versions", data["environment"]["python"] == environment["python"]
          and all(data["environment"][k] == v for k, v in environment["installed_distribution_versions"].items()))
    check("cpu_float64_one_thread", data["environment"]["device"] == "cpu"
          and data["environment"]["dtype"] == "float64" and data["environment"]["torch_threads"] == 1)
    artifact_ids = []
    for item in receipt["outputs"]:
        name = item["name"]
        if Path(name).name != name:
            check("artifact_name_path", False)
            continue
        content = (folder/name).read_bytes()
        identity = {"name": name, "bytes": len(content), "sha256": digest(content)}
        artifact_ids.append(identity)
        check("artifact:"+name, identity == item)
    check("six_outputs", len(artifact_ids) == 6)
    manifest = read_json(folder/"source_manifest.json")
    check("cloud_source_set", set(manifest) == {str(SOURCE_DIR/name) for name in identities})
    for name, identity in identities.items():
        check("cloud_source:"+name, manifest[str(SOURCE_DIR/name)] == identity)
    check("single_submission", receipt["actual_submissions"] == 1 and receipt["protocol_publication_commit"] == PUBLICATION
          and receipt["outcome"]["compute_succeeded"] and summary["returncode"] == 0 and summary["timed_out"] is False)
    check("resource_release", receipt["state"] == "COLLECTED" and receipt["release"]["phase"] == "released")
    check("nested_wall_ranges", 0 < data["cost"]["wall_seconds_before_result_write"]
          <= summary["qualification_elapsed_seconds"] <= summary["driver_elapsed_seconds_before_summary_write"])
    stdout = read_json(folder/"qualification.stdout.txt")
    check("stdout_result_match", stdout == {"all_passed": data["all_passed"], "checks": data["checks"],
                                           "failure_count": len(data["failures"]), "execution_counts": counts})
    check("summary_stream_hashes", summary["stdout_sha256"] == digest((folder/"qualification.stdout.txt").read_bytes())
          and summary["stderr_sha256"] == digest((folder/"qualification.stderr.txt").read_bytes()))
    report["cloud"] = {"artifact_identities": artifact_ids, "result_summary": summary,
                       "receipt_sha256": digest((folder/"RECEIPT.json").read_bytes()),
                       "actual_submissions": receipt["actual_submissions"], "release": receipt["release"]}
    check("raw_unchanged", raw.read_bytes() == original)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", required=True, type=Path)
    parser.add_argument("--expected-raw-sha256", required=True)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, default=Path(__file__).with_suffix(".json"))
    args = parser.parse_args()
    if args.output.exists() or args.output.resolve() == args.raw.resolve():
        parser.error("exclusive new audit output required")
    checks, failures = [], []
    report = {"schema": "hepta.hcsn.renewal.saved-output-review.v1",
              "script_sha256": digest(Path(__file__).read_bytes()),
              "scope": "Read-only saved-number aggregation and identity review; no model import, "
                       "new scientific evaluation/sample/qualification, interval proof or training."}
    def check(label, passed):
        item = {"name": label, "passed": bool(passed)}
        checks.append(item)
        if not passed:
            failures.append(item)
    try:
        run(args, report, check)
    except Exception as error:
        check("review_exception", False)
        report["review_exception"] = {"type": type(error).__name__, "message": str(error)}
    report.update(all_review_assertions_passed=not failures, review_assertions=len(checks),
                  review_failures=failures, review_records=checks)
    payload = (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode()
    with args.output.open("xb") as handle:
        handle.write(payload)
    print(json.dumps({"all_review_assertions_passed": not failures, "review_assertions": len(checks),
                      "review_failure_count": len(failures), "output": str(args.output),
                      "bytes": len(payload), "sha256": digest(payload)}))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
