"""One separate continuation process; reuse the reviewed exact-PID executor."""
import argparse
import json
from pathlib import Path
import sys
import time

REPOSITORY = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY))
from research.cell_federation.memory_router_adapter.model_continuation_binding import (
    CONTINUATION_SHA256, bind_prior, load_plan)
from research.cell_federation.memory_router_adapter.run_model_controls import (
    CLEANUP_SECONDS, QUALIFICATION_SECONDS, execute, failure, frozen_inputs, read, sha, write)


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "sources", "sources-sha256", "compiled-build"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    out, build_path = Path(args.out), Path(args.compiled_build)
    assert out.is_absolute() and build_path.is_absolute()
    out.mkdir()
    began, cpu = time.monotonic_ns(), time.process_time_ns()
    before = prior_before = manifest = None
    try:
        manifest_raw = read(Path(args.sources))
        assert sha(manifest_raw) == args.sources_sha256
        manifest = json.loads(manifest_raw)
        assert manifest["schema"] == "hepta.memory-router.model-control-source.v1"
        assert not manifest["dynamic_loads_for_review"] and 51 < len(manifest["sources"]) <= 128
        before = frozen_inputs(REPOSITORY, manifest, build_path)
        plan = load_plan(Path(__file__).resolve().parent)
        prior_before = bind_prior(REPOSITORY, manifest, plan)
    except BaseException as error:
        write(out/"PRECHECK_FAILURE.json", dict(error=failure(error, "continuation_preflight"),
            original_suite_status="failed", qualification_spawned=False, actual_rust_children=0,
            new_model_calls=0, new_cell_calls=0, automatic_retry=False,
            wall_ns=time.monotonic_ns()-began, parent_cpu_ns=time.process_time_ns()-cpu))
        print(json.dumps(dict(status="failed_before_qualification", out=str(out))), flush=True)
        return 1
    command = [sys.executable, "-m",
        "research.cell_federation.memory_router_adapter.verify_model_continuation",
        "--out", str(out/"cases"), "--sources", args.sources,
        "--sources-sha256", args.sources_sha256, "--compiled-build", str(build_path)]
    write(out/"START.json", dict(command=command, python=sys.version,
        source_manifest_sha256=args.sources_sha256, source_commit=manifest["source_commit"],
        source_before=before, prior_before=prior_before, continuation_protocol_sha256=CONTINUATION_SHA256,
        original_suite_status="failed", qualification_processes=1,
        registered_rust_children=55, registered_public_method_requests=244,
        registered_actual_predictions=42, registered_host_pair_evaluations=42,
        hia_native_cell_scalar_calls=0, deadline_seconds=QUALIFICATION_SECONDS,
        graceful_cleanup_seconds=CLEANUP_SECONDS,
        preflight_wall_ns=time.monotonic_ns()-began, preflight_parent_cpu_ns=time.process_time_ns()-cpu))
    process_cost = execute(command, REPOSITORY, out)
    errors, after, prior_after, result, result_raw = [], None, None, None, None
    try:
        after = frozen_inputs(REPOSITORY, manifest, build_path)
    except BaseException as error:
        errors.append(failure(error, "source_after"))
    try:
        prior_after = bind_prior(REPOSITORY, manifest, plan)
    except BaseException as error:
        errors.append(failure(error, "original_evidence_after"))
    try:
        result_raw = read(out/"cases/RESULT.json")
        result = json.loads(result_raw)
        assert result["schema"] == "hepta.memory-router.actual-controls.continuation-result.v1"
        assert result["source_manifest_sha256"] == args.sources_sha256
        assert result["continuation_protocol_sha256"] == CONTINUATION_SHA256
        assert result["original_suite_status"] == "failed"
        assert result["original_result_sha256"] == prior_before["result_sha256"]
        assert result["completed_cases_rerun"] == []
    except BaseException as error:
        errors.append(failure(error, "continuation_result_readback"))
    passed = (not errors and not process_cost["errors"] and process_cost["exit_code"] == 0
        and result is not None and result["status"] == "passed" and before == after
        and prior_after is not None
        and len(result["cases"]) == 13 and not result["not_attempted"]
        and [row["case"] for row in result["cases"]] == ["M"+str(i).zfill(2) for i in range(4, 17)]
        and all(row["passed"] for row in result["cases"]))
    receipt = dict(schema="hepta.memory-router.actual-controls.continuation-process.v1",
        status="passed" if passed else "failed", original_suite_status="failed",
        qualification=process_cost, errors=errors, source_before=before, source_after=after,
        prior_before=prior_before, prior_after=prior_after,
        continuation_protocol_sha256=CONTINUATION_SHA256,
        result_sha256=None if result_raw is None else sha(result_raw),
        actual_accounting=None if result is None else result["accounting"],
        cumulative_actual_accounting=None if result is None else result["cumulative_actual_accounting"],
        full_outer_wall_ns=time.monotonic_ns()-began, parent_cpu_ns=time.process_time_ns()-cpu,
        cost_scope="includes preflight, one qualification interval, and final readbacks; excludes final receipt publication",
        hia_native_cell_scalar_calls=0, ordinary_execute_receipts=0, old_trajectory_replays=0,
        completed_cases_rerun=[], automatic_retry=False,
        all_nested_rust_exits_confirmed=bool(passed),
        any_unmatched_or_unread_prefix_remains_unknown=not passed,
        passed_controls_do_not_clear_retained_owner_unresolved_state=True)
    write(out/"FINISH.json", receipt)
    print(json.dumps(dict(status=receipt["status"], original_suite_status="failed",
        qualification_pid=process_cost["pid"], qualification_exit_code=process_cost["exit_code"],
        result_sha256=receipt["result_sha256"], source_before_equals_after=before == after,
        out=str(out)), sort_keys=True), flush=True)
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
