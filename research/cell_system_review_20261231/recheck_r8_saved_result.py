"""Read the fixed R8 result; check saved identities and arithmetic without solving."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct

COMMIT = "93e72da7fca659448a74cb963feb500c9e3229e5"
RESULT_SHA = "e91ef9af57a940bf6dad078c09d6ec3729c198306b12b855fa16c480491d053d"
RESULT_BLOB = "bae5efd62912680574d5bdd0abd446cf99350b4d"
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
BLOBS = {"f64": "a0966ff6f04981704c26f9f7a79e695e171b297c",
         "f32": "898ed4da74506f6df834221118ad1236862ffa66"}


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def read_json(directory, name):
    return json.loads((directory / name).read_text())


def check(directory):
    raw = (directory / "RESULTS.json").read_bytes()
    result = json.loads(raw)
    manifest = read_json(directory, "RAW_ARTIFACT_MANIFEST.json")
    public = read_json(directory, "PUBLIC_RESOURCE_RECEIPT.json")
    wrapper = read_json(directory, "WRAPPER_STATUS.json")
    final = read_json(directory, "FINAL_EXECUTION_RECEIPT.json")
    handshake = read_json(directory, "RESOURCE_HANDSHAKE.json")
    target, h = F(1, 2), F(1, 5)
    checks = {}

    def require(name, condition):
        checks[name] = bool(condition)
        if not condition:
            raise ValueError("saved-result check failed: " + name)

    require("result_identity", len(raw) == 98314 and hashlib.sha256(raw).hexdigest() == RESULT_SHA
            and blob(raw) == RESULT_BLOB)
    require("original_acceptance", result["accepted"] and result["status"] == "completed"
            and len(result["checks"]) == 8 and all(result["checks"].values()))
    require("source_identity_before_after", result["source_sha256_before"] == result["source_sha256_after"]
            and len(result["source_sha256_before"]) == 12)
    require("source_snapshot_manifest", all(manifest["SOURCE_SNAPSHOT/" + path]["sha256"] == sha
            for path, sha in result["source_sha256_before"].items()))
    require("field_identity", result["field_sha256"] == FIELD_SHA == manifest["INPUT_FIELD.json"]["sha256"])
    require("manifest_identity", result["manifest_sha256"] == public["manifest_sha256"]
            == manifest["EXECUTION_MANIFEST.json"]["sha256"] == handshake["manifest_sha256"])
    require("saved_result_manifest_identity", manifest["science/RESULTS.json"]["sha256"] == RESULT_SHA
            and manifest["science/RESULTS.json"]["bytes"] == len(raw))
    require("constant_exact_baseline", len(result["constant_queries"]) == 4 and all(
        F(q["mean"]) == 2 * F(q["x"]) and F(q["derivative_c"]) == 4 * F(q["x"])
        and F(q["derivative_x"]) == 2 and F(q["derivative_xc"]) == 4
        and all(F(q[name]) == 0 for name in ("numerical_mean_error", "numerical_derivative_c_error",
                                           "numerical_derivative_x_error", "numerical_derivative_xc_error"))
        for q in result["constant_queries"]))
    require("invalid_inputs_rejected_before_counts", len(result["invalid_inputs"]) == 12 and all(
        q["rejected"] and q["counts_unchanged"] and q["before_counts"] == q["after_counts"]
        for q in result["invalid_inputs"]))

    roots = result["root_iterations"]
    queries = result["constant_queries"] + [row["query"] for row in roots] + [result["f32_field"]["query"]]
    require("query_coverage", len(roots) == 5 and len(queries) == result["normal_query_attempts"] == 10)
    require("saved_rate_reciprocals", all(F(q["real_rate"]) == 1 / (h + F(q["mean"]))
            and list(map(F, q["ideal_rate_interval"])) == [1 / (h + F(q["ideal_mean_interval"][1])),
                                                         1 / (h + F(q["ideal_mean_interval"][0]))]
            for q in queries))
    require("actual_binary64_return_rounding", all(F(q["rate_return_rounding"]) ==
            abs(F.from_float(q["float_rate"]) - F(q["real_rate"])) for q in queries))
    require("saved_return_error_covers_endpoints", all(F(q["rate_total_return_error"]) >=
            max(abs(F.from_float(q["float_rate"]) - F(endpoint)) for endpoint in q["ideal_rate_interval"])
            for q in queries))
    require("root_parameters_are_actual_binary64", all(F.from_float(float.fromhex(row["binary64_hex"]))
            == F(row["c"]) == F(row["query"]["c"]) for row in roots))
    require("root_brackets_contain_every_proposal", all(F(row["bracket_before"][0]) < F(row["c"])
            < F(row["bracket_before"][1]) for row in roots))
    require("bracket_chain", roots[0]["bracket_before"] == result["initial_bracket"] and all(
        roots[i]["bracket_after"] == roots[i + 1]["bracket_before"] for i in range(len(roots) - 1)))
    signs_ok = True
    for row in roots[:-1]:
        lower, upper = map(F, row["query"]["ideal_mean_interval"])
        if row["interval_sign_action"] == "raise_lower_endpoint":
            signs_ok &= upper < F(9, 5) and row["bracket_after"] == [row["c"], row["bracket_before"][1]]
        elif row["interval_sign_action"] == "lower_upper_endpoint":
            signs_ok &= lower > F(9, 5) and row["bracket_after"] == [row["bracket_before"][0], row["c"]]
        else:
            signs_ok = False
    require("brackets_use_interval_signs", signs_ok)
    require("all_root_target_errors", all(F(row["ideal_rate_target_error"]) ==
            max(abs(F(endpoint) - target) for endpoint in row["query"]["ideal_rate_interval"])
            for row in roots))
    require("first_four_rejections_retained", all(F(row["ideal_rate_target_error"]) > F(1, 10**10)
            for row in roots[:-1]) and F(roots[-1]["ideal_rate_target_error"]) <= F(1, 10**10))

    field_summary = {}
    for kind, fmt, tolerance in (("f64", "d", F(1, 10**10)), ("f32", "f", F(1, 10**7))):
        field = result[kind + "_field"]
        encoded = bytes.fromhex(field["bytes_hex"])
        value = struct.unpack("<" + fmt, encoded)[0]
        interval = field["ideal_rate_interval"] if kind == "f64" else field["query"]["ideal_rate_interval"]
        error = max(abs(F(endpoint) - target) for endpoint in interval)
        require(kind + "_saved_hex_identity", hashlib.sha256(encoded).hexdigest() == field["sha256"]
                == manifest["science/" + field["file"]]["sha256"] and blob(encoded) == BLOBS[kind])
        require(kind + "_exact_stored_parameter", F.from_float(value) == F(field["c"]))
        require(kind + "_target_gate", error == F(field["ideal_target_error"]) <= tolerance)
        field_summary[kind] = {"bytes_hex": encoded.hex(), "c_exact": field["c"],
                               "error_float": float(error), "tolerance": str(tolerance)}
    require("f64_reuses_final_qualified_root", not result["f64_field"]["repeated_solve"]
            and result["f64_field"]["c"] == roots[-1]["c"]
            and result["f64_field"]["ideal_rate_interval"] == roots[-1]["query"]["ideal_rate_interval"])
    require("f32_once_conversion_and_distinct_query", struct.pack("<f", float(F(result["f64_field"]["c"]))).hex()
            == result["f32_field"]["bytes_hex"] and result["f32_field"]["c"]
            == result["f32_field"]["query"]["c"] and result["f32_field"]["qualified"])

    counts, limits = result["budget"]["counts"], result["budget"]["limits"]
    require("counts_within_original_budget", all(0 <= counts[k] <= limits[k] for k in limits))
    require("seven_solve_step_arithmetic", result["normal_solve_attempts"] == counts["solves"] == 7
            and len(result["budget"]["runs"]) == 7 and counts["steps"] == 64 + 6 * 157 == 1006)
    require("coefficient_operation_arithmetic", counts["coefficient_rounds"] == counts["steps"] * 64
            and counts["recurrence_products"] == counts["steps"] * 924
            and counts["residual_products"] == counts["steps"] * 1386
            and counts["field_transform_terms"] == (64 + 157) * 231)
    require("no_new_field_or_stochastic_or_lp_calls", all(result[k] == 0 for k in (
        "new_raw_HX_evaluations", "new_field_jet_calls", "new_stochastic_paths", "new_lp_solves",
        "original_unknown_request_resubmissions")))
    require("single_run_normal_terminal", wrapper["worker_returncode"] == 0 and wrapper["science_gate_writes"] == 1
            and wrapper["scientific_resubmissions"] == 0 and wrapper["owned_worker_reaped"]
            and not wrapper["timed_out"] and wrapper["cleanup"] == []
            and final["science_accepted"] and final["science_gate_writes"] == 1)
    require("time_budget_and_nesting", 0 <= result["scientific_seconds_through_final_checks"]
            <= result["worker_observed_seconds"] <= final["elapsed_including_archive_seconds"]
            and result["scientific_seconds_through_final_checks"] < 180)
    require("cloud_not_executed", public["cloud_scientific_execute_calls"] == 0
            and public["cloud_allocations_for_this_request"] == 0
            and all(p["result"]["error"]["code"] == "INVALID_SOURCE_SIZE" for p in public["formal_cloud_plans"]))
    require("resource_handshake_identity", hashlib.sha256((directory / "RESOURCE_HANDSHAKE.json").read_bytes()).hexdigest()
            == result["resource_handshake_sha256"] == manifest["RESOURCE_HANDSHAKE.json"]["sha256"])
    require("fixed_single_cpu_and_memory", handshake["parent_limit_bytes"] == 256 * 2**20
            and handshake["worker_limit_bytes"] == 768 * 2**20
            and all(cpus == [handshake["logical_cpu"]] for owner in (handshake["parent"], handshake["worker"])
                    for cpus in owner["thread_affinities"].values()))
    return {"schema": "hepta.cell.r8-saved-result-review.v1", "result_commit": COMMIT,
            "result_sha256": RESULT_SHA, "checks": checks, "all_checks": all(checks.values()),
            "fields": field_summary, "counts": counts,
            "original_science_seconds": result["scientific_seconds_through_final_checks"],
            "new_scientific_calls": 0, "raw_archive_opened_by_this_checker": False,
            "scope": "Saved result, manifest, field hex with Git blob identities, resources and exact rational arithmetic. No solver import, independent ODE enclosure proof, native execution or task-benefit claim."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", required=True, type=Path,
                        help="Fixed tools/hcsn/stationary_rate_edit_20261230_r8/run_v1 directory")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = check(args.input_dir)
    raw = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(raw)
    print(raw, end="")


if __name__ == "__main__":
    main()
