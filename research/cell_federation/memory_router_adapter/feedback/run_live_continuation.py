"""One exact-PID continuation; the original four-case failure remains immutable."""
import argparse
import json
from pathlib import Path
import sys
import time

REPOSITORY = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPOSITORY))
from research.cell_federation.memory_router_adapter.feedback.live_continue_binding import (
    CASE_IDS, PROTOCOL_SHA, frozen, load_manifest, plan)
from research.cell_federation.memory_router_adapter.records import require
from research.cell_federation.memory_router_adapter.run_model_controls import (
    CLEANUP_SECONDS, QUALIFICATION_SECONDS, execute, failure, read, sha, write)


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "sources", "sources-sha256", "compiled-build", "risk-source"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    out = Path(args.out)
    require(out.is_absolute() and sys.flags.optimize == 0, "continuation_outer_paths_and_guards")
    out.mkdir(mode=0o700)
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    manifest = before = declared = None
    try:
        manifest = load_manifest(args.sources, args.sources_sha256)
        declared = plan()
        before = frozen(REPOSITORY, manifest, args.compiled_build, args.risk_source)
    except BaseException as error:
        write(out/"PRECHECK_FAILURE.json", dict(error=failure(error, "continuation_preflight"),
            new_model_or_Cell_calls=0, qualification_spawned=False, automatic_retry=False,
            original_live_suite_status="failed", L01_rerun=False, G01_rerun=False,
            full_outer_wall_ns=time.monotonic_ns()-started,
            parent_cpu_ns=time.process_time_ns()-cpu))
        return 1
    command = [sys.executable, "-B", "-m",
        "research.cell_federation.memory_router_adapter.feedback.live_continue_qualify",
        "--out", str(out/"cases"), "--sources", args.sources,
        "--sources-sha256", args.sources_sha256, "--compiled-build", args.compiled_build,
        "--risk-source", args.risk_source]
    write(out/"START.json", dict(command=command, python=sys.version, optimize=sys.flags.optimize,
        source_manifest_sha256=args.sources_sha256, continuation_protocol_sha256=PROTOCOL_SHA,
        source_before=before, qualification_processes=1,
        maximum_actual_work=declared["maximum_actual_work"],
        qualification_deadline_seconds=QUALIFICATION_SECONDS, cleanup_seconds=CLEANUP_SECONDS,
        original_live_suite_status="failed", L01_rerun=False, G01_rerun=False))
    process = execute(command, REPOSITORY, out)
    after = result = raw = None
    errors = []
    try:
        after = frozen(REPOSITORY, manifest, args.compiled_build, args.risk_source)
    except BaseException as error:
        errors.append(failure(error, "continuation_source_after"))
    try:
        raw = read(out/"cases/RESULT.json")
        result = json.loads(raw)
        require(result["schema"] == "hepta.memory-feedback.live-continuation-qualification.v1"
                and result["source_manifest_sha256"] == args.sources_sha256
                and result["continuation_protocol_sha256"] == PROTOCOL_SHA
                and result["original_live_suite_status"] == "failed"
                and result["original_live_suite_rewritten"] is False
                and result["automatic_retry"] is result["L01_rerun"] is result["G01_rerun"] is False
                and result["original_kernel_or_query_replay"] is False,
                "continuation_actual_result_identity")
        require(result["hia_calls"] == result["ordinary_execute_calls"]
                == result["new_statistical_reservations"] == result["new_ledger_creates"] == 0,
                "continuation_registered_execution_boundary")
    except BaseException as error:
        errors.append(failure(error, "continuation_result_readback"))
    passed = (not errors and not process["errors"] and process["exit_code"] == 0
        and before == after and result is not None and result["status"] == "passed"
        and result["attempted_cases"] == list(CASE_IDS) and not result["not_attempted"]
        and not result["errors"] and not result["completion_unknown"] and result["actual"] is not None)
    receipt = dict(schema="hepta.memory-feedback.live-continuation-process.v1",
        status="passed" if passed else "failed", qualification=process, errors=errors,
        source_before=before, source_after=after,
        continuation_protocol_sha256=PROTOCOL_SHA, source_manifest_sha256=args.sources_sha256,
        result_sha256=None if raw is None else sha(raw),
        actual=None if result is None else result["actual"],
        full_outer_wall_ns=time.monotonic_ns()-started, parent_cpu_ns=time.process_time_ns()-cpu,
        cost_scope="full qualification, shutdown, all predecessor/prefix/source readback; nested costs not added",
        exact_pid_scope="OS wait4 owned qualification PID; actual child costs remain separately labeled",
        completion_unknown=None if result is None else result["completion_unknown"],
        original_live_suite_status="failed", original_live_suite_rewritten=False,
        L01_rerun=False, G01_rerun=False, unmatched_or_unread_prefix_not_assumed_zero=True,
        automatic_retry=False, unfinished_authority_or_owner_reset=False,
        original_kernel_or_query_replay=False, semantic_utility_measured=False,
        new_hia_calls=0, new_statistical_reservations=0)
    write(out/"FINISH.json", receipt)
    print(json.dumps(dict(status=receipt["status"], out=str(out), qualification_pid=process["pid"],
        qualification_exit_code=process["exit_code"], result_sha256=receipt["result_sha256"],
        source_before_equals_after=before == after, original_live_suite_status="failed"),
        sort_keys=True), flush=True)
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
