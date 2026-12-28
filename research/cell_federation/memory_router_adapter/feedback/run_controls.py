"""One prospective feedback qualification PID with the original exact-PID executor."""
import argparse
import json
from pathlib import Path
import sys
import time

REPOSITORY = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPOSITORY))
from research.cell_federation.memory_router_adapter.feedback.binding import (
    frozen, load_manifest, loaded_sources)
from research.cell_federation.memory_router_adapter.feedback.fixtures import (
    CASE_NAMES, PROTOCOL_SHA256, protocol)
from research.cell_federation.memory_router_adapter.records import require
from research.cell_federation.memory_router_adapter.run_model_controls import (
    CLEANUP_SECONDS, QUALIFICATION_SECONDS, execute, failure, read, sha, write)


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "sources", "sources-sha256", "compiled-build"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    out, build_path = Path(args.out), Path(args.compiled_build)
    require(out.is_absolute() and build_path.is_absolute(), "feedback_absolute_outer_paths")
    require(sys.flags.optimize == 0, "feedback_assertion_guards_must_be_enabled")
    out.mkdir(mode=0o700)
    began, cpu = time.monotonic_ns(), time.process_time_ns()
    before = manifest = plan = loaded_before = None
    try:
        manifest = load_manifest(args.sources, args.sources_sha256)
        plan = protocol()
        before = frozen(REPOSITORY, manifest, build_path)
        loaded_before = loaded_sources(REPOSITORY, manifest)
    except BaseException as error:
        write(out/"PRECHECK_FAILURE.json", dict(error=failure(error, "feedback_outer_preflight"),
            qualification_spawned=False, actual_rust_children=0, new_model_or_cell_calls=0,
            automatic_retry=False, original_first_suite_status="failed",
            full_outer_wall_ns=time.monotonic_ns()-began, parent_cpu_ns=time.process_time_ns()-cpu))
        print(json.dumps(dict(status="failed_before_qualification", out=str(out))), flush=True)
        return 1
    command = [sys.executable, "-m",
        "research.cell_federation.memory_router_adapter.feedback.qualify",
        "--out", str(out/"cases"), "--sources", args.sources,
        "--sources-sha256", args.sources_sha256, "--compiled-build", str(build_path)]
    write(out/"START.json", dict(command=command, python=sys.version, optimize=sys.flags.optimize,
        source_manifest_sha256=args.sources_sha256, source_commit=manifest["source_commit"],
        source_before=before, loaded_before=loaded_before, protocol_sha256=PROTOCOL_SHA256,
        registered_maximums=plan["maximum_actual_work"], qualification_processes=1,
        deadline_seconds=QUALIFICATION_SECONDS, graceful_cleanup_seconds=CLEANUP_SECONDS,
        exact_rust_children=8, exact_top_level_methods=24, exact_raw_predictions=8,
        host_cell_pair_calls=0, hia_native_calls=0, original_query_replay=False,
        original_first_suite_status="failed", live_feedback_owner_present=False,
        preflight_wall_ns=time.monotonic_ns()-began, preflight_cpu_ns=time.process_time_ns()-cpu))
    process_cost = execute(command, REPOSITORY, out)
    errors, after, result, result_raw, loaded_after = [], None, None, None, None
    try:
        after = frozen(REPOSITORY, manifest, build_path)
        loaded_after = loaded_sources(REPOSITORY, manifest)
    except BaseException as error:
        errors.append(failure(error, "feedback_full_source_after"))
    try:
        result_raw = read(out/"cases/RESULT.json")
        result = json.loads(result_raw)
        require(result["schema"] == "hepta.memory-feedback.qualification-result.v1"
                and result["source_manifest_sha256"] == args.sources_sha256
                and result["protocol_sha256"] == PROTOCOL_SHA256,
                "feedback_qualification_result_identity")
        require(result["original_first_suite_status"] == "failed"
                and result["original_query_replay"] is False
                and result["live_feedback_owner_present"] is False,
                "feedback_prior_status_and_implementation_scope")
        require(result["new_cell_pair_calls"] == result["hia_native_calls"]
                == result["ordinary_execute_calls"] == result["head_edit_bound_api_calls"]
                == result["circuit_state_or_artifact_publications"]
                == result["risk_reservations"] == 0, "feedback_no_other_work")
    except BaseException as error:
        errors.append(failure(error, "feedback_qualification_result_readback"))
    passed = (not errors and not process_cost["errors"] and process_cost["exit_code"] == 0
        and result is not None and result["status"] == "passed" and before == after
        and len(result["cases"]) == 8 and not result["not_attempted"]
        and tuple(row["case"] for row in result["cases"]) == CASE_NAMES
        and all(row["passed"] for row in result["cases"]))
    receipt = dict(schema="hepta.memory-feedback.process-result.v1",
        status="passed" if passed else "failed", qualification=process_cost, errors=errors,
        source_before=before, source_after=after,
        loaded_before=loaded_before, loaded_after=loaded_after,
        protocol_sha256=PROTOCOL_SHA256, source_manifest_sha256=args.sources_sha256,
        result_sha256=None if result_raw is None else sha(result_raw),
        actual_accounting=None if result is None else result["actual"],
        full_outer_wall_ns=time.monotonic_ns()-began, parent_cpu_ns=time.process_time_ns()-cpu,
        cost_scope="source checks, complete qualification, shutdown and readbacks; excludes final receipt publication",
        wait4_scope="exact qualification PID OS usage; do not add nested Rust rusage to it",
        original_first_suite_status="failed", original_query_replay=False,
        host_cell_pair_calls=0, hia_native_calls=0, ordinary_execute_calls=0,
        all_nested_rust_exits_confirmed=bool(passed),
        any_unmatched_or_unread_prefix_remains_unknown=not passed,
        unfinished_origin_or_authority_reset=False, live_feedback_owner_present=False,
        semantic_training=False, risk_reservations=0, automatic_retry=False)
    write(out/"FINISH.json", receipt)
    print(json.dumps(dict(status=receipt["status"], qualification_pid=process_cost["pid"],
        qualification_exit_code=process_cost["exit_code"], result_sha256=receipt["result_sha256"],
        source_before_equals_after=before == after, out=str(out)), sort_keys=True), flush=True)
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
