"""Execute the frozen mathematical panel only after publication and authorization."""

import argparse
import json
from pathlib import Path
import re
import time

from ..physical_target_v3.persistence import CaseStore
from ..support import Ledger, atomic_json
from .qualification import build_case, check_case
from .runtime import loaded_dependency_files, sha256, stage_and_identify, verify_sources
from .step import run_case


def inventory(directory):
    return [{"path": str(path.relative_to(directory)), "bytes": path.stat().st_size,
             "sha256": sha256(path)}
            for path in sorted(directory.rglob("*")) if path.is_file()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--clarabel-wheel", type=Path, required=True)
    arguments = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", arguments.source_commit):
        parser.error("--source-commit must be the published freeze commit SHA")
    if not re.fullmatch(r"[0-9a-f]{64}", arguments.manifest_sha256):
        parser.error("--manifest-sha256 must identify the published frozen manifest")
    package = Path(__file__).resolve().parent
    output = arguments.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    ledger = Ledger()
    source = None
    protocol = None
    results = []
    initial = {"schema": "hcsn.exact-latent-socp.execution.v1",
               "declared_source_commit": arguments.source_commit,
               "declared_manifest_sha256": arguments.manifest_sha256,
               "empirical_training_executed": False, "heldout_loaded": False,
               "scientific_V3_replay_executed": False}
    atomic_json(output / "started.json", {**initial, "status": "preflight_started"})
    try:
        with ledger.measure("source_validation"):
            source = verify_sources(package, arguments.manifest_sha256)
            protocol = json.loads((package / "protocol_v1.json").read_text())
            dependencies = json.loads((package / "DEPENDENCIES.json").read_text())
            (output / "protocol_v1.json").write_bytes((package / "protocol_v1.json").read_bytes())
        with ledger.measure("dependency_staging_and_identity"):
            dependency_record = stage_and_identify(arguments.clarabel_wheel.resolve(), output, dependencies)
        with ledger.measure("artifact_io"):
            atomic_json(output / "dependencies_runtime.json", dependency_record)
    except Exception as error:
        value = {**initial, "status": "preflight_failed", "qualification_passed": False,
                 "source_identity": source, "exception_type": type(error).__name__, "reason": str(error),
                 "solver_calls": 0, "executed_cases": 0,
                 "unexecuted_case_ids": [case["id"] for case in protocol["cases"]] if protocol else None,
                 "ledger_before_failure_manifest": ledger.snapshot()}
        with ledger.measure("artifact_io"):
            atomic_json(output / "summary.json", value)
        print(json.dumps({**value, "ledger_after_manifest": ledger.snapshot(),
                          "wall_seconds_after_manifest": time.perf_counter() - started}, allow_nan=False))
        return 2
    check_directory = output / "qualification_checks"
    check_directory.mkdir()
    checks_store = CaseStore(check_directory, ledger)
    for specification in protocol["cases"]:
        case_directory = output / specification["id"]
        case_directory.mkdir()
        try:
            case, chart = build_case(specification, protocol, ledger)
            with ledger.measure("case_wall"):
                result = run_case(case, chart, protocol, case_directory)
            checked, arrays = check_case(case, chart, protocol, result, case_directory, ledger)
            checked["case_result_status"] = result["status"]
            checked["case_ledger"] = result.get("ledger_after_manifest")
        except Exception as error:
            checked = {"case_id": specification["id"], "status": "failed", "passed": False,
                       "checks": {"case_completed_without_unhandled_error": False},
                       "exception_type": type(error).__name__, "reason": str(error)}
            arrays = {}
        checks_store.write(specification["id"].lower(), checked, arrays)
        results.append(checked)
    checks_store.finish({"status": "finished", "case_count": len(results),
                         "passed_cases": sum(result["passed"] for result in results)})
    recheck_error = None
    try:
        with ledger.measure("source_and_dependency_recheck"):
            source_after = verify_sources(package, arguments.manifest_sha256)
            dependencies_after = loaded_dependency_files(output / "vendor")
            before_files = dependency_record["loaded_module_files"]
            after_files = dependencies_after["loaded_module_files"]
            dependency_unchanged = all(after_files.get(path) == entry for path, entry in before_files.items())
    except Exception as error:
        source_after = None
        dependencies_after = {}
        dependency_unchanged = False
        recheck_error = {"exception_type": type(error).__name__, "reason": str(error)}
    with ledger.measure("artifact_io"):
        atomic_json(output / "dependencies_after.json", dependencies_after)
    passed = (len(results) == protocol["qualification"]["expected_cases"]
              and all(result["passed"] for result in results)
              and source_after == source and dependency_unchanged)
    with ledger.measure("artifact_inventory"):
        files = inventory(output)
    value = {**initial, "status": "completed", "qualification_passed": bool(passed),
             "source_identity": source, "sources_unchanged": source_after == source,
             "loaded_dependencies_unchanged": dependency_unchanged, "recheck_error": recheck_error,
             "executed_cases": len(results), "passed_cases": sum(result["passed"] for result in results),
             "case_results": results, "files_before_final_summary": files,
             "cost_accounting": "Global case_wall contains each entire case; per-case phase ledgers are nested detail, not additive. Terminal stdout includes final summary persistence.",
             "ledger_before_final_summary": ledger.snapshot()}
    with ledger.measure("artifact_io"):
        atomic_json(output / "summary.json", value)
    print(json.dumps({"qualification_passed": bool(passed), "passed_cases": value["passed_cases"],
                      "source_manifest_sha256": source["manifest_sha256"],
                      "ledger_after_final_summary": ledger.snapshot(),
                      "wall_seconds_after_final_summary": time.perf_counter() - started}, allow_nan=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
