#!/usr/bin/env python3
"""Run the independent algebra controls once and retain original process output."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
UPSTREAM = ROOT / "upstream"
DOCS = UPSTREAM / "research/cell_system_review_20261231"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(relative):
    return json.loads((DOCS / relative).read_text())


def put(name, value):
    with (ROOT / name).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    if (ROOT / "EXECUTION.json").exists() or (ROOT / "RESULTS.json").exists():
        raise FileExistsError("one retained run only")
    identities = json.loads((ROOT / "SOURCE_IDENTITIES.json").read_text())
    upstream_before = {e["path"]: digest(UPSTREAM / e["path"]) for e in identities["entries"]}
    for item in identities["entries"]:
        if upstream_before[item["path"]] != item["sha256"]:
            raise RuntimeError("source changed before control run")

    phase4 = read("PHASE4_SOURCE_INDEX.json")
    old = {item["path"]: item["git_blob"] for item in phase4["files"]}
    phase_checks = [{"path": item["path"], "same_blob": item["git_blob"] == old[item["path"]]}
                    for item in identities["entries"] if item["path"] in old]
    native = read("rust_readback_validation/FINAL_INTEGRATION_TEST.json")
    published = read("PUBLISHED_SOURCE_READBACK.json")
    pub_by_path = {item["path"]: item for item in published["files"]}
    direct = [{"path": item["path"],
               "current_blob_matches_published": item["git_blob"] == pub_by_path[item["path"]]["git_blob"],
               "current_bytes_match_tested": item["sha256"] == pub_by_path[item["path"]]["sha256"]}
              for item in identities["entries"] if item["path"] in pub_by_path]
    all_recorded_hashes_match = all(
        native["tested_source_sha256"][item["path"]] == item["sha256"] ==
        native["post_test_source_sha256"][item["path"]]
        for item in published["files"])
    cloud_receipt = read("cloud_morphology/PUBLIC_RECEIPT.json")
    cloud_result = read("cloud_morphology/RESULT.json")
    cloud_output = next(item for item in cloud_receipt["outputs"] if item["file"] == "RESULT.json")
    cloud_path = DOCS / "cloud_morphology/RESULT.json"
    hia = read("HIA_RADIUS_SWITCH_INDEPENDENT_REVIEW.json")
    limit = 2 ** 40 - 1
    expected_bounds = {
        "maximum_gain_history_product": 2 ** 20 * limit,
        "maximum_guarded_quotient_product": (2 ** 44 - 1) * 2 ** 16,
        "maximum_valid_quotient": 16 * limit,
        "maximum_incoming_and_answer": 17 * limit
    }
    summary = {
        "audit_commit": identities["commit"],
        "new_execution_of_upstream_panels": False,
        "phase4_earlier_commit": phase4["base_commit"],
        "phase4_selected_source_checks": phase_checks,
        "typed_readback": {
            "reported_test_commit": native["git_head"],
            "equivalent_upstream_three_crates": native["equivalent_upstream_three_crates"],
            "published_implementation_commit": published["commit"],
            "tests": native["tests"], "passed": native["passed"],
            "skipped": native["skipped"], "exit_code": native["exit_code"],
            "nextest_seconds": native["nextest_seconds"], "scope": native["scope"],
            "all_13_recorded_publication_hashes_match_test_records": all_recorded_hashes_match,
            "directly_refetched_implementation_or_test_files": direct
        },
        "morphology_cloud_original": {
            "tests": cloud_result["tests"], "failures": cloud_result["failures"],
            "errors": cloud_result["errors"], "exit_code": cloud_result["exit_code"],
            "agentd_qualified": cloud_result["agentd_qualified"],
            "original_result_bytes": cloud_path.stat().st_size,
            "original_result_sha256": digest(cloud_path),
            "matches_public_receipt": (digest(cloud_path) == cloud_output["sha256"]
                                       and cloud_path.stat().st_size == cloud_output["bytes"]),
            "elapsed_seconds": cloud_result["elapsed_seconds"],
            "total_elapsed_seconds": cloud_result["total_elapsed_seconds"],
            "release": cloud_receipt["release"],
            "cloud_execution_stopped": cloud_receipt["cloud_execution_stopped"]
        },
        "radius_switch_existing_local_review": {
            "unique_cases": hia["independent_unique_cases"],
            "case_counts": hia["case_counts"], "mismatches": hia["mismatch_count"],
            "frozen_workload_cases": hia["frozen_workload_cases"],
            "composition_cases": hia["composition"]["cases"],
            "native_admitted": hia["native_admitted"], "native_executed": hia["native_executed"],
            "agentd_qualified": hia["agentd_qualified"],
            "universal_equivalence_proved": hia["universal_equivalence_proved"],
            "integer_maxima_recomputed": expected_bounds,
            "integer_maxima_equal_record": expected_bounds == hia["bounds"]
        }
    }
    if not (all(check["same_blob"] for check in phase_checks)
            and all_recorded_hashes_match
            and all(check["current_blob_matches_published"] and check["current_bytes_match_tested"]
                    for check in direct)
            and summary["morphology_cloud_original"]["matches_public_receipt"]
            and expected_bounds == hia["bounds"]):
        raise RuntimeError("fixed-source or receipt identity mismatch")
    put("UPSTREAM_EVIDENCE_SUMMARY.json", summary)

    script = ROOT / "independent_controls.py"
    script_before = digest(script)
    argv = [sys.executable, "-B", str(script), "--output", str(ROOT / "RESULTS.json")]
    env = dict(os.environ)
    env.update({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    env.pop("PYTHONOPTIMIZE", None)
    start_utc = datetime.now(timezone.utc).isoformat()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter()
    completed = subprocess.run(argv, cwd=ROOT, env=env, capture_output=True, timeout=30)
    wall = time.perf_counter() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    for name, data in [("stdout.log", completed.stdout), ("stderr.log", completed.stderr)]:
        with (ROOT / name).open("xb") as stream:
            stream.write(data)
    upstream_after = {e["path"]: digest(UPSTREAM / e["path"]) for e in identities["entries"]}
    receipt = {
        "argv": argv, "cwd": str(ROOT), "started_utc": start_utc,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "exit_code": completed.returncode, "child_wall_seconds": wall,
        "child_user_cpu_seconds": after.ru_utime - before.ru_utime,
        "child_system_cpu_seconds": after.ru_stime - before.ru_stime,
        "child_peak_rss_kib_linux": after.ru_maxrss,
        "rusage_scope": "the one owned independent-controls child; whole child process",
        "script_sha256_before": script_before, "script_sha256_after": digest(script),
        "upstream_files_unchanged": upstream_before == upstream_after,
        "upstream_source_file_count": len(upstream_before),
        "results_sha256": digest(ROOT / "RESULTS.json") if (ROOT / "RESULTS.json").exists() else None,
        "stdout_sha256": digest(ROOT / "stdout.log"), "stderr_sha256": digest(ROOT / "stderr.log"),
        "upstream_panels_rerun": 0, "new_model_training": 0,
        "git_push": False, "main_report_modified": False
    }
    put("EXECUTION.json", receipt)
    print(json.dumps({"exit_code": completed.returncode, "child_wall_seconds": wall,
                      "result": str(ROOT / "RESULTS.json"),
                      "results_sha256": receipt["results_sha256"],
                      "upstream_files_unchanged": receipt["upstream_files_unchanged"]}))
    if completed.returncode != 0:
        raise SystemExit(completed.returncode)


if __name__ == "__main__":
    main()
