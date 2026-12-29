"""One new query qualification PID using the frozen exact-PID executor."""
import argparse
import json
from pathlib import Path
import sys
import time

REPOSITORY = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPOSITORY))
from research.cell_federation.memory_router_adapter.epoch_control_binding import (
    PROTOCOL_SHA256, frozen, load_manifest, load_plan)
from research.cell_federation.memory_router_adapter.run_model_controls import (
    CLEANUP_SECONDS, QUALIFICATION_SECONDS, execute, failure, read, sha, write)


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "sources", "sources-sha256", "compiled-build", "risk-source"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    out, build_path = Path(args.out), Path(args.compiled_build)
    if not out.is_absolute() or not build_path.is_absolute():
        raise ValueError("query_absolute_outer_paths")
    out.mkdir()
    began, cpu = time.monotonic_ns(), time.process_time_ns()
    before = manifest = plan = None
    try:
        manifest = load_manifest(args.sources, args.sources_sha256)
        before = frozen(REPOSITORY, manifest, build_path, args.risk_source)
        plan = load_plan(Path(__file__).resolve().parent)
    except BaseException as error:
        write(out/"PRECHECK_FAILURE.json", dict(error=failure(error, "query_outer_preflight"),
            qualification_spawned=False, actual_rust_children=0, new_model_or_cell_calls=0,
            automatic_retry=False, original_first_suite_status="failed",
            wall_ns=time.monotonic_ns()-began, parent_cpu_ns=time.process_time_ns()-cpu))
        print(json.dumps(dict(status="failed_before_qualification", out=str(out))), flush=True)
        return 1
    command = [sys.executable, "-m",
        "research.cell_federation.memory_router_adapter.verify_query_epochs",
        "--out", str(out/"cases"), "--sources", args.sources,
        "--sources-sha256", args.sources_sha256, "--compiled-build", str(build_path),
        "--risk-source", args.risk_source]
    write(out/"START.json", dict(command=command, python=sys.version, optimize=sys.flags.optimize,
        source_manifest_sha256=args.sources_sha256, source_commit=manifest["source_commit"],
        source_before=before, protocol_sha256=PROTOCOL_SHA256,
        registered_maximums=plan["aggregate_maximums"], qualification_processes=1,
        deadline_seconds=QUALIFICATION_SECONDS, graceful_cleanup_seconds=CLEANUP_SECONDS,
        exact_rust_children=11, exact_top_level_methods=33, exact_raw_predictions=11,
        maximum_host_integer_pair_calls=627, maximum_state_publications=469,
        hia_native_cell_scalar_calls=0, risk_import_added_only_after_source_check=True,
        original_first_suite_status="failed", old_case_or_model_replay=False,
        preflight_wall_ns=time.monotonic_ns()-began, preflight_cpu_ns=time.process_time_ns()-cpu))
    process_cost = execute(command, REPOSITORY, out)
    errors, after, result, result_raw = [], None, None, None
    try:
        after = frozen(REPOSITORY, manifest, build_path, args.risk_source)
    except BaseException as error:
        errors.append(failure(error, "query_full_source_after"))
    try:
        result_raw = read(out/"cases/RESULT.json")
        result = json.loads(result_raw)
        assert result["schema"] == "hepta.memory-router.query-epochs.result.v1"
        assert result["source_manifest_sha256"] == args.sources_sha256
        assert result["protocol_sha256"] == PROTOCOL_SHA256
        assert result["original_first_suite_status"] == "failed"
        assert result["old_case_or_model_replays"] == 0
        assert result["hia_native_cell_scalar_calls"] == result["ordinary_execute_calls"] == 0
    except BaseException as error:
        errors.append(failure(error, "query_qualification_result_readback"))
    passed = (not errors and not process_cost["errors"] and process_cost["exit_code"] == 0
        and result is not None and result["status"] == "passed" and before == after
        and len(result["cases"]) == 9 and not result["not_attempted"]
        and [row["case"] for row in result["cases"]] == ["Q0"+str(i) for i in range(1, 10)]
        and all(row["passed"] for row in result["cases"]))
    receipt = dict(schema="hepta.memory-router.query-epochs.process.v1",
        status="passed" if passed else "failed", qualification=process_cost, errors=errors,
        source_before=before, source_after=after, protocol_sha256=PROTOCOL_SHA256,
        source_manifest_sha256=args.sources_sha256,
        result_sha256=None if result_raw is None else sha(result_raw),
        actual_accounting=None if result is None else result["accounting"],
        full_outer_wall_ns=time.monotonic_ns()-began, parent_cpu_ns=time.process_time_ns()-cpu,
        cost_scope="source checks, complete qualification, shutdown and readbacks; excludes final receipt write",
        wait4_scope="exact qualification PID OS usage; do not sum nested Rust rusage",
        original_first_suite_status="failed", old_case_or_model_replays=0,
        hia_native_cell_scalar_calls=0, ordinary_execute_calls=0,
        all_nested_rust_exits_and_host_returns_checked=bool(passed),
        any_unmatched_or_unread_prefix_remains_unknown=not passed,
        passed_controls_do_not_reset_unknown_owner_or_registry=True,
        semantic_training=False, new_statistical_units=0, automatic_retry=False)
    write(out/"FINISH.json", receipt)
    print(json.dumps(dict(status=receipt["status"], qualification_pid=process_cost["pid"],
        qualification_exit_code=process_cost["exit_code"], result_sha256=receipt["result_sha256"],
        source_before_equals_after=before == after, out=str(out)), sort_keys=True), flush=True)
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
