"""One local scientific child; primary failures and original artifacts are immutable."""
import time
STARTED_NS = time.monotonic_ns()
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import argparse
import os
import signal
from actions_io import Failure, bounded_read, inventory, pin, put, write_bytes
from completion_supervisor import supervise
from route_support import (ACTUAL, BASE, FINAL_RESERVE, HOST_RESERVE, TOTAL_BYTES,
                           check_clock, enforce, environment_snapshot, fresh_root,
                           json_file, load_run, require, source_snapshot)
from result_checks import validate

expired = False


def alarm(*unused):
    global expired
    expired = True
    raise TimeoutError("RESIDUAL_OUTER_EIGHTY_FOUR_SECONDS")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--run-sha256", required=True)
    parser.add_argument("--authorization", required=True)
    parser.add_argument("--authorization-sha256", required=True)
    args = parser.parse_args()
    failure = Failure()
    root = run = supervision = before = after = env_before = env_after = result = None
    try:
        enforce()
        signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL,
                        max(.001, 84 - (time.monotonic_ns() - STARTED_NS) / 1e9))
        run = load_run(args.run, args.run_sha256)
        require(Path(args.authorization) == BASE / "EXECUTION_AUTHORIZATION_V1.json",
                "EXACT_AUTH_PATH")
        raw_auth = bounded_read(args.authorization)
        require(pin(raw_auth)["sha256"] == args.authorization_sha256, "AUTH_SHA256")
        auth = json_file(args.authorization)
        require(auth["authorized"] is True and auth["run_sha256"] == args.run_sha256
                and auth["request_id"] == run["request_id"]
                and auth["maximum_scientific_executions_all_routes"] == 2
                and auth["cohort"] == 2
                and auth["aggregate_memory_scope"] == "PER_PROCESS_AS_ONLY",
                "EXPLICIT_LOCAL_AUTHORIZATION")
        before = source_snapshot(run)
        env_before = environment_snapshot(run)
        check_clock(STARTED_NS, 8, expired)
        root = fresh_root()
        write_bytes(root, "RUN_FREEZE.json", bounded_read(args.run))
        write_bytes(root, "EXECUTION_AUTHORIZATION.json", raw_auth)
        put(root, "SOURCE_BEFORE.json", before)
        put(root, "ENVIRONMENT_BEFORE.json", env_before)
        os.environ["NDU_RESIDUAL_STARTED_NS"] = str(STARTED_NS)
        os.environ["NDU_RESIDUAL_PARENT_PID"] = str(os.getpid())
        command = {"schema": "hepta.completion-supervisor-command.v1",
                   "argv": run["child_argv_prefix"] + [args.run_sha256],
                   "stdout": str(root / "science.stdout.log"),
                   "stderr": str(root / "science.stderr.log"),
                   "deadline_seconds": 70}
        put(root, "SUPERVISOR_COMMAND.json", command)
        check_clock(STARTED_NS, 8, expired)
        supervision = supervise(command)
        put(root, "SUPERVISION.json", supervision)
        require(supervision["passed"] is True
                and supervision["complete_tree_quiescent"] is True
                and supervision["cleanup"]["complete"] is True
                and supervision["adopted_descendants"] == [], "SCIENCE_AND_ECHILD")
    except BaseException as error:
        failure.remember("launch_or_science", error)
    finally:
        if root is not None and run is not None:
            # Each complete diagnostic operation is inside Failure.attempt.
            after = failure.attempt("source_after", lambda: source_snapshot(run))
            env_after = failure.attempt("environment_after", lambda: environment_snapshot(run))
            failure.attempt("source_after_record", lambda: put(root, "SOURCE_AFTER.json", after))
            failure.attempt("environment_after_record",
                            lambda: put(root, "ENVIRONMENT_AFTER.json", env_after))
    quiescent = bool(supervision and supervision["complete_tree_quiescent"])
    if root is not None:
        if failure.primary is None:
            failure.attempt("same_sources", lambda: require(before == after, "SOURCE_UNCHANGED"))
            failure.attempt("same_environment", lambda: require(
                env_before["identity_files"] == env_after["identity_files"],
                "ENVIRONMENT_UNCHANGED"))
            result = failure.attempt("scientific_originals", lambda: validate(root / "science", run))
            failure.attempt("result_record", lambda: put(root, "RESULT_READBACK.json", result))
        if quiescent:
            capacity = failure.attempt("inclusive_inventory", lambda: inventory(root))
            if capacity is not None:
                rows, size = capacity
                failure.attempt("reserved_capacity", lambda: require(
                    size <= TOTAL_BYTES - HOST_RESERVE - FINAL_RESERVE
                    and len(rows) <= 1018, "INCLUSIVE_CAPACITY_WITH_FINAL_AND_HOST_RESERVE"))
                failure.attempt("output_manifest", lambda: put(root, "OUTPUT_MANIFEST.json", {
                    "files": rows, "bytes": size, "includes": "all current originals",
                    "excludes_future": ["OUTPUT_MANIFEST.json", "TERMINAL_GATE.json",
                                        "LAUNCH_FAILURE.json", "external_host_streams"],
                    "external_host_stream_reserve_bytes": HOST_RESERVE}, 131072))
        failure.attempt("preterminal_clock", lambda: check_clock(STARTED_NS, 90, expired))
        failure.attempt("terminal_record", lambda: put(root, "TERMINAL_GATE.json", {
            "passed": failure.primary is None and quiescent,
            "request_id": None if run is None else run["request_id"],
            "complete_tree_quiescent": quiescent, "failure": failure.record(),
            "scientific_child_created": None if supervision is None else
                supervision["scientific_leader_pid"] is not None,
            "elapsed_seconds": (time.monotonic_ns() - STARTED_NS) / 1e9,
            "aggregate_owned_cgroup_memory_verified": False,
            "aggregate_owned_cgroup_memory_bytes": None,
            "authority_requires_zero_tool_exit_and_postflush_deadline": True}, 32768))
        if quiescent:
            final_capacity = failure.attempt("final_inventory", lambda: inventory(root))
            if final_capacity is not None:
                failure.attempt("final_original_bound", lambda: require(
                    final_capacity[1] <= TOTAL_BYTES - HOST_RESERVE,
                    "FINAL_INCLUSIVE_RESERVE"))
    failure.attempt("summary_flush", lambda: print(
        '{"request_id":"ndu-residual15-local-cohort2-ca8ebade3ce1-v1","actual_root":'
        + repr(str(ACTUAL)).replace("'", '"') + ',"passed":'
        + ("true" if failure.primary is None and quiescent else "false") + "}", flush=True))
    failure.attempt("postflush_clock", lambda: check_clock(STARTED_NS, 90, expired))
    failure.attempt("alarm_disarm", lambda: signal.setitimer(signal.ITIMER_REAL, 0))
    failure.attempt("postdisarm_clock", lambda: check_clock(STARTED_NS, 90, expired))
    if failure.primary is not None and root is not None:
        failure.attempt("failure_record", lambda: put(root, "LAUNCH_FAILURE.json", failure.record(), 32768))
    failure.raise_first()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
