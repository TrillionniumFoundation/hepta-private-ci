"""One exact-PID live feedback qualification, gated by the zero-model lock control."""
import argparse
import json
from pathlib import Path
import sys
import time

REPOSITORY = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPOSITORY))
from research.cell_federation.memory_router_adapter.feedback.live_binding import (
    PROTOCOL_SHA, frozen, load_manifest, plan)
from research.cell_federation.memory_router_adapter.records import require
from research.cell_federation.memory_router_adapter.run_model_controls import (
    CLEANUP_SECONDS, QUALIFICATION_SECONDS, execute, failure, read, sha, write)


def lease_order_gate(manifest, source_sha):
    directory = Path(manifest["lease_order_output"])
    require(directory.is_absolute(), "live_feedback_registered_lease_control_path")
    receipt_raw, result_raw = read(directory/"FINISH.json"), read(directory/"case/RESULT.json")
    receipt, result = json.loads(receipt_raw), json.loads(result_raw)
    require(receipt["schema"] == "hepta.memory-feedback.lease-order-process.v1"
            and receipt["status"] == result["status"] == "passed"
            and receipt["source_before"] == receipt["source_after"]
            and receipt["result_sha256"] == sha(result_raw)
            and receipt["qualification"]["exit_code"] == 0
            and not receipt["qualification"]["errors"]
            and result["schema"] == "hepta.memory-feedback.lease-order-qualification.v1"
            and result["source_manifest_sha256"] == source_sha
            and result["control"]["case"] == "G01"
            and result["control"]["completion_unknown"] is False
            and result["actual_model_or_Cell_calls"] == 0
            and receipt["automatic_retry"] is result["automatic_retry"] is False,
            "live_feedback_actual_zero_model_lease_gate")
    return dict(directory=str(directory), receipt_sha256=sha(receipt_raw),
        result_sha256=sha(result_raw), qualification_pid=receipt["qualification"]["pid"],
        model_or_Cell_calls=0, new_control_execution=False)


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "sources", "sources-sha256", "compiled-build", "risk-source"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    out = Path(args.out)
    require(out.is_absolute() and sys.flags.optimize == 0, "live_feedback_outer_paths_and_guards")
    out.mkdir(mode=0o700)
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    manifest = before = declared = gate = None
    try:
        manifest = load_manifest(args.sources, args.sources_sha256)
        declared = plan()
        before = frozen(REPOSITORY, manifest, args.compiled_build, args.risk_source)
        gate = lease_order_gate(manifest, args.sources_sha256)
    except BaseException as error:
        write(out/"PRECHECK_FAILURE.json", dict(error=failure(error, "preflight"),
            actual_model_or_Cell_calls=0, qualification_spawned=False,
            automatic_retry=False, original_kernel_or_query_replay=False,
            full_outer_wall_ns=time.monotonic_ns()-started,
            parent_cpu_ns=time.process_time_ns()-cpu))
        return 1
    command = [sys.executable, "-B", "-m",
        "research.cell_federation.memory_router_adapter.feedback.live_qualify",
        "--out", str(out/"cases"), "--sources", args.sources,
        "--sources-sha256", args.sources_sha256, "--compiled-build", args.compiled_build,
        "--risk-source", args.risk_source]
    write(out/"START.json", dict(command=command, python=sys.version, optimize=sys.flags.optimize,
        source_manifest_sha256=args.sources_sha256, protocol_sha256=PROTOCOL_SHA,
        source_before=before, lease_order_gate=gate,
        qualification_processes=1, maximum_actual_work=declared["maximum_actual_work"],
        qualification_deadline_seconds=QUALIFICATION_SECONDS, cleanup_seconds=CLEANUP_SECONDS))
    process = execute(command, REPOSITORY, out)
    after = result = raw = None
    errors = []
    try:
        after = frozen(REPOSITORY, manifest, args.compiled_build, args.risk_source)
    except BaseException as error:
        errors.append(failure(error, "source_after"))
    try:
        raw = read(out/"cases/RESULT.json")
        result = json.loads(raw)
        require(result["schema"] == "hepta.memory-feedback.live-qualification.v1"
                and result["source_manifest_sha256"] == args.sources_sha256
                and result["protocol_sha256"] == PROTOCOL_SHA
                and result["feedback_owner_present"] is True
                and result["automatic_retry"] is False
                and result["original_first_suite_status"] == "failed"
                and result["original_kernel_or_query_replay"] is False,
                "live_feedback_actual_result_identity")
        require(result["hia_calls"] == result["ordinary_execute_calls"]
                == result["new_statistical_reservations"] == result["new_ledger_creates"] == 0,
                "live_feedback_registered_execution_boundary")
    except BaseException as error:
        errors.append(failure(error, "result_readback"))
    passed = (not errors and not process["errors"] and process["exit_code"] == 0
        and before == after and result is not None and result["status"] == "passed"
        and result["attempted_cases"] == ["L01", "L02", "L03", "L04"]
        and not result["not_attempted"] and not result["errors"]
        and not result["completion_unknown"] and result["actual"] is not None)
    receipt = dict(schema="hepta.memory-feedback.live-process.v1",
        status="passed" if passed else "failed", qualification=process, errors=errors,
        source_before=before, source_after=after, lease_order_gate=gate,
        protocol_sha256=PROTOCOL_SHA, source_manifest_sha256=args.sources_sha256,
        result_sha256=None if raw is None else sha(raw),
        actual=None if result is None else result["actual"],
        full_outer_wall_ns=time.monotonic_ns()-started, parent_cpu_ns=time.process_time_ns()-cpu,
        cost_scope="full qualification, shutdown, prefix readback and source checks; nested costs not added",
        exact_pid_scope="OS usage of owned qualification PID; child Rust costs remain separately labeled",
        completion_unknown=None if result is None else result["completion_unknown"],
        unmatched_or_unread_prefix_not_assumed_zero=True, automatic_retry=False,
        unfinished_authority_or_owner_reset=False, original_kernel_or_query_replay=False,
        semantic_training_or_utility_claimed=False, new_hia_calls=0, new_statistical_reservations=0)
    write(out/"FINISH.json", receipt)
    print(json.dumps(dict(status=receipt["status"], out=str(out), qualification_pid=process["pid"],
        qualification_exit_code=process["exit_code"], result_sha256=receipt["result_sha256"],
        source_before_equals_after=before == after), sort_keys=True), flush=True)
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
