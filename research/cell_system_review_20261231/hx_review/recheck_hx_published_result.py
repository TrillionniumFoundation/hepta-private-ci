#!/usr/bin/env python3
"""Read stored JSON/source bytes only; never import or execute the financial model."""
from pathlib import Path
from fractions import Fraction
from collections import Counter
import hashlib
import json
import math
import sys

EXPECTED_RESULT_SHA = "199ede83c488c61c2aa275ccb005c03a8b916ff29471d466008618c93e27a492"
SCIENCE_COMMIT = "93bbb130433dc0a2579e82bfa99a7682cee342ec"
SOURCE_PATHS = {
    "tools/hcsn/financial_feedback_field_20261230_r4/interval_core.py",
    "tools/hcsn/financial_feedback_field_20261230_r4/model.py",
    "tools/hcsn/financial_feedback_field_20261230_r4/qualify.py",
    "tools/hcsn/financial_feedback_field_20261230_r4/THEOREM_ZH.md",
    "tools/hcsn/financial_feedback_field_20261230_r4/PROTOCOL_ZH.md",
    "tools/hcsn/feature_identifiability_20261230_r2/model.py",
}


def main():
    inputs = Path(sys.argv[1]).resolve()
    output = Path(sys.argv[2]).resolve()
    result_bytes = (inputs / "RESULTS.json").read_bytes()
    receipt_bytes = (inputs / "PUBLIC_RECEIPT.json").read_bytes()
    result = json.loads(result_bytes)
    receipt = json.loads(receipt_bytes)
    scientific = receipt["scientific_result"]
    checks = []

    def check(name, passed, evidence):
        checks.append({"name": name, "passed": bool(passed), "evidence": evidence})

    result_hash = hashlib.sha256(result_bytes).hexdigest()
    result_blob = hashlib.sha1(
        b"blob " + str(len(result_bytes)).encode() + b"\0" + result_bytes
    ).hexdigest()
    check("published_result_byte_identity",
          result_hash == EXPECTED_RESULT_SHA == receipt["results"]["sha256"]
          and len(result_bytes) == receipt["results"]["bytes"] == 137855
          and result_blob == receipt["results"]["git_blob"],
          {"bytes": len(result_bytes), "sha256": result_hash, "git_blob": result_blob})
    check("fixed_source_identity",
          result["source_commit"] == receipt["science_commit"] == SCIENCE_COMMIT
          and receipt["source_unchanged"] is True
          and set(result["source_sha256"]) == SOURCE_PATHS,
          {"source_commit": result["source_commit"], "source_count": len(result["source_sha256"])})
    source_identity = []
    for relative in sorted(SOURCE_PATHS):
        raw = (inputs / relative).read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        row = {"path": relative, "bytes": len(raw), "sha256": actual,
               "expected_sha256": result["source_sha256"].get(relative)}
        source_identity.append(row)
        check("source_sha256:" + relative, actual == row["expected_sha256"], row)

    original_checks = result["checks"]
    check("twelve_reported_qualification_checks",
          len(original_checks) == len({c["name"] for c in original_checks}) == 12
          and all(c["passed"] is True for c in original_checks)
          and result["status"] == "accepted" and result["accepted"] is True
          and scientific["accepted"] is True
          and scientific["checks_passed"] == scientific["checks_total"] == 12,
          {"names": [c["name"] for c in original_checks], "reported_passed": 12})
    uniform = next(c["details"] for c in original_checks
                   if c["name"] == "complete_continuous_cover_and_uniform_error")
    bound = Fraction(uniform["maximum_error"])
    strict_target = Fraction(1, 5_000_000_000_000)
    check("reported_maximum_error_exact_fraction_comparison",
          0 <= bound < strict_target
          and bound <= Fraction(1, 1_000_000_000_000)
          and bound == Fraction(scientific["uniform_maximum_error_exact"])
          and scientific["uniform_maximum_error_strictly_below_2e_13"] is True,
          {"reported_maximum_error_exact": str(bound), "approximation": float(bound),
           "strict_target_exact": str(strict_target),
           "interpretation": "comparison of the saved summary bound, not a recomputed FIELD maximum"})
    approximate = scientific["uniform_maximum_error_approx"]
    fraction_float = float(bound)
    display_difference = Fraction.from_float(fraction_float) - Fraction.from_float(approximate)
    display_ulps = display_difference / Fraction.from_float(math.ulp(fraction_float))
    display_observation = {
        "severity": "presentation_difference",
        "receipt_approximation": approximate,
        "correctly_rounded_fraction_as_binary64": fraction_float,
        "bitwise_equal": approximate.hex() == fraction_float.hex(),
        "difference_in_binary64_ulps": str(display_ulps),
        "receipt_approximation_below_exact_fraction": Fraction.from_float(approximate) < bound,
        "changes_exact_threshold_result": False,
        "interpretation": "The published field is labelled approximate; use the exact Fraction as the error bound, not this downward decimal display."
    }
    leaves, attempts, failures = (uniform[k] for k in
                                 ("leaves", "attempts", "failed_coarser_attempts"))
    check("reported_binary_split_counts",
          (leaves, attempts, failures) == (157, 313, 156)
          and attempts == 2 * leaves - 1 and failures == leaves - 1
          and attempts == leaves + failures
          and scientific["leaves"] == leaves and scientific["attempts"] == attempts
          and scientific["failed_coarser_attempts_retained"] == failures
          and result["counts"]["cell_attempts"] == attempts,
          {"accepted_leaves": leaves, "attempts": attempts, "failed_coarser_attempts": failures,
           "individual_attempt_records_read": False})

    counts, limits = result["counts"], result["limits"]
    check("counter_budget_and_receipt_agreement",
          set(counts) == set(limits)
          and counts == scientific["counts"] and limits == scientific["limits"]
          and all(type(counts[k]) is int and type(limits[k]) is int
                  and 0 <= counts[k] <= limits[k] for k in counts),
          {"counts": counts, "limits": limits,
           "semantics": result["operation_count_semantics"]})
    check("leaf_and_attempt_protocol_budgets",
          leaves <= 256 and attempts <= 511,
          {"leaf_limit": 256, "attempt_limit": 511})
    events = Counter((e.get("stage"), e.get("status")) for e in result["events"])
    check("saved_boundary_and_jet_event_agreement",
          events == Counter({("boundary", "started"): 1,
                             ("boundary", "completed"): 1,
                             ("field_jet", "completed"): counts["field_jets"]})
          and counts["boundary_calls"] == 1,
          {"event_rows": len(result["events"]),
           "event_counts": [{"stage": a, "status": b, "count": n}
                            for (a, b), n in sorted(events.items())]})
    check("stored_point_and_replay_record_agreement",
          len(result["gaussian_points"]) == len(result["gaussian_reference"]) == 11
          and len(result["field_points"]) == len(result["field_reference"])
          == len(result["stored_replay"]) == 13
          and counts["reference_calls"] == 24
          and all(x["passed"] is True for x in result["gaussian_reference"])
          and all(x["passed"] is True for x in result["field_reference"])
          and [x["observed"] for x in result["field_reference"]] == result["stored_replay"],
          {"gaussian_points": 11, "field_points": 13, "reference_calls": 24,
           "point_values_recomputed": False})
    check("saved_negative_control_flags",
          len(result["invalid_inputs"]) == 8
          and all(x["rejected"] is True for x in result["invalid_inputs"])
          and len(result["artifact_negative_controls"]) == 3
          and all(x["rejected"] is True for x in result["artifact_negative_controls"])
          and all(result["representation_ownership"][k] is True for k in
                  ("native_immutable_runtime", "runtime_assignment_rejected",
                   "financial_and_interval_counts_unchanged")),
          {"invalid_inputs": 8, "artifact_negative_controls": 3,
           "controls_rerun": False})
    elapsed = result["elapsed_seconds"]
    wrapper = scientific["wrapper_before_archive_elapsed_seconds"]
    check("reported_time_budget_agreement",
          elapsed == scientific["elapsed_seconds"] and 0 <= elapsed < 300
          and result["seconds_limit"] == 300 and elapsed <= wrapper <= 360,
          {"science_seconds": elapsed, "wrapper_before_archive_seconds": wrapper,
           "science_limit_seconds": result["seconds_limit"],
           "orchestration_cpu_time_measured": False})

    provider_events = receipt["provider_events"]
    event_names = [e["event"] for e in provider_events]
    check("original_execution_collection_and_release_metadata",
          result["execution_id"] == receipt["request_id"]
          and result["execution_provider"] == receipt["provider"] == "HeptaRuntime Colab CPU"
          and receipt["scientific_executions"] == 1
          and receipt["cloud_submit_attempts"] == receipt["runtime_submit_attempts"]
          == receipt["kernel_submit_attempts"] == 1
          and receipt["collection_state"] == "COLLECTED"
          and receipt["release"]["phase"] == "released"
          and receipt["release"]["submit_attempts"] == 1
          and event_names.count("artifacts_verified_and_retained") == 1
          and event_names[-1] == "complete_and_resources_reconciled"
          and any(e["event"] == "effect_response_received"
                  and e.get("stage") == "release" for e in provider_events),
          {"provider": receipt["provider"], "scientific_executions_reported": 1,
           "collection_state": receipt["collection_state"],
           "release_phase": receipt["release"]["phase"],
           "live_provider_status_queried": False})
    resources = receipt["actual_scientific_process_resources"]
    check("reported_resource_limits_internal_agreement",
          sum((resources["parent_rlimit_as"][0], resources["worker_rlimit_as"][0]))
          == resources["total_address_limit_bytes"] == 1073741824
          and resources["parent_rlimit_as"][0] == resources["parent_rlimit_as"][1]
          and resources["worker_rlimit_as"][0] == resources["worker_rlimit_as"][1]
          and all(cpus == [resources["logical_cpu"]]
                  for field in ("parent_thread_affinities", "worker_thread_affinities")
                  for cpus in resources[field].values()),
          {"logical_cpu_id": resources["logical_cpu"],
           "address_space_limit_sum_bytes": resources["total_address_limit_bytes"],
           "resource_usage_remeasured": False})

    report = {
        "schema": "hepta.hx_published_result_recheck.v1",
        "scope": "stored-result identity, exact-rational scalar comparison, and metadata consistency",
        "all_review_checks_passed": all(c["passed"] for c in checks),
        "review_check_count": len(checks),
        "review_checks_passed": sum(c["passed"] for c in checks),
        "source_commit": SCIENCE_COMMIT,
        "original_results_sha256": result_hash,
        "public_receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
        "public_receipt_bytes": len(receipt_bytes),
        "sources": source_identity,
        "checks": checks,
        "observations": [display_observation],
        "initial_review_note": "The initial reviewer additionally required bitwise equality of the approximate display. That presentation difference is preserved in HX_PUBLISHED_RESULT_RECHECK_INITIAL.json; it is separated here from the exact mathematical threshold and original scientific protocol.",
        "review_execution_scope": {
            "scientific_executions": 0, "financial_model_imports": 0,
            "field_json_opened": False, "raw_archive_opened": False,
            "individual_attempts_ndjson_opened": False,
            "uniform_field_independently_reproved": False,
            "live_provider_status_queried": False,
            "read_allowlist": ["RESULTS.json", "PUBLIC_RECEIPT.json", *sorted(SOURCE_PATHS)]
        },
        "unopened_reported_artifacts": {
            "field": receipt["field"],
            "archive": receipt["artifacts"]["IDEAL_HX_FIELD_R4_V1.zip"],
            "identity_status": "metadata copied from the published receipt; bytes not read by this reviewer"
        },
        "limitations": [
            "The twelve passing scientific checks are published original-run observations, not twelve rerun checks.",
            "Fraction verifies the saved maximum_error number against the threshold, not its derivation from every leaf.",
            "157/313/156 consistency does not independently verify full coverage or retention of each failed attempt.",
            "Collection/release are consistent in the published receipt; this review did not query the provider.",
            "Fixed exact binary64 BASE and fixed saturation only; no parameter-gradient, Green, HIA, Agentd or training qualification."
        ]
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "checks": len(checks),
                      "passed": report["review_checks_passed"],
                      "all_passed": report["all_review_checks_passed"]}))
    return 0 if report["all_review_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
