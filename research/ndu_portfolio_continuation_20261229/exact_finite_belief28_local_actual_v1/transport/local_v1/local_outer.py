"""Single local outer supervisor; retain a failed or partial first execution."""
import time
STARTED = time.monotonic()

import json
from pathlib import Path
import signal
import sys

sys.path.insert(0, str(Path(__file__).resolve(strict=True).parent))
import completion_supervisor as supervisor
from actions_io import Failure, inventory, put, raw_json
from actions_metadata import stage_snapshot
from local_common import absolute, arguments, load_binding, resources, transport_snapshot

OUTER_TEXT_RESERVE = 131072
ARTIFACT_BYTES = 33554432 - OUTER_TEXT_RESERVE


def main():
    args = arguments()
    run, admission = load_binding(args)
    environment = resources(run)
    before = transport_snapshot(run, parse=True)
    source_root = absolute(run["science"]["source_root"])
    stage_before = stage_snapshot(source_root, run["metadata_stage"], True)
    actual = absolute(run["actual_root"], exists=False)
    if time.monotonic() - STARTED >= 5:
        raise TimeoutError("INSUFFICIENT_LOCAL_OUTER_LAUNCH_BUDGET")
    actual.mkdir(mode=0o700, exist_ok=False)
    failure = Failure()
    state = {"expired": False}
    created = False
    launch_attempted = subreaper = quiescent = False
    supervision = source_after = transport_after = None
    receipt_identity = None

    def check_total():
        if state["expired"] or time.monotonic() - STARTED >= 120:
            raise TimeoutError("LOCAL_OUTER_120_SECONDS")

    def alarm(signum, frame):
        state["expired"] = True
        raise TimeoutError("LOCAL_OUTER_RETENTION_DEADLINE")

    try:
        signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL, max(0.000001, STARTED + 117 - time.monotonic()))
        supervisor.become_subreaper()
        subreaper = True
        here = Path(__file__).resolve(strict=True).parent
        command = {"schema": "hepta.completion-supervisor-command.v1",
                   "argv": [sys.executable, "-I", "-B", str(here / "local_guard.py"),
                            "--run", args.run, "--run-sha256", args.run_sha256,
                            "--authorization", args.authorization,
                            "--authorization-sha256", args.authorization_sha256,
                            "--started", repr(STARTED)],
                   "stdout": str(actual / "guard.stdout.log"),
                   "stderr": str(actual / "guard.stderr.log"),
                   "deadline_seconds": max(0.001, STARTED + 112 - time.monotonic())}
        launch_attempted = True
        created = None
        supervision = supervisor.supervise(command)
        if (type(supervision.get("scientific_leader_pid")) is int
                and supervision["scientific_leader_pid"] > 0):
            created = True
        quiescent = supervision.get("complete_tree_quiescent") is True
        if (not quiescent or supervision.get("passed") is not True
                or supervision.get("scientific_exit_code") != 0):
            raise RuntimeError("ORIGINAL_LOCAL_GUARD_SUPERVISION_FAILED")
        check_total()
    except BaseException as error:
        failure.remember("local_guard_supervision", error)
    finally:
        if subreaper and not quiescent:
            try:
                rows = []
                result = supervisor.terminate_all(
                    rows, seconds=max(0.001, min(1.0, STARTED + 119 - time.monotonic())))
                quiescent = result.get("complete") is True
            except BaseException as error:
                failure.remember("local_mandatory_cleanup", error)

    try:
        if not quiescent:
            raise RuntimeError("LOCAL_ECHILD_REQUIRED_BEFORE_RETENTION")
        source_after = stage_snapshot(source_root, run["metadata_stage"], False)
        transport_after = transport_snapshot(run)
        load_binding(args)
        if source_after != stage_before or transport_after != before:
            raise ValueError("LOCAL_ORIGINALS_CHANGED")
        rows, total = inventory(actual)
        if supervision and supervision.get("passed") is True and len(rows) != 127:
            raise ValueError("LOCAL_SUCCESS_127_PRE_RECEIPT_FILES")
        record = {"schema": "hepta.belief28.local-outer-receipt.v1",
                  "request_id": run["request_id"], "admission": admission,
                  "execution_route": "local_executor",
                  "guard_launch_attempted": launch_attempted,
                  "guard_process_created": created, "supervision": supervision,
                  "complete_tree_quiescent": quiescent, "environment": environment,
                  "source_before": stage_before, "source_after": source_after,
                  "transport_before": before, "transport_after": transport_after,
                  "files_excluding_self": rows, "files_including_self": len(rows) + 1,
                  "bytes_excluding_self": total, "bytes_including_self": 0,
                  "host_tool_text_reserved_bytes": OUTER_TEXT_RESERVE,
                  "host_tool_text_actual_bytes_require_readback": True,
                  "inclusive_artifact_and_reserved_text_limit": 33554432,
                  "elapsed_before_receipt": time.monotonic() - STARTED,
                  "aggregate_cgroup_memory_verified": False,
                  "actions_activated": False, "unknown_requests_touched": False,
                  "passed_before_final_flush": failure.primary is None and quiescent,
                  "final_exit_and_original_readback_required": True,
                  **failure.record()}
        for _ in range(10):
            size = total + len(raw_json(record))
            if record["bytes_including_self"] == size:
                break
            record["bytes_including_self"] = size
        else:
            raise ValueError("LOCAL_RECEIPT_SIZE_FIXPOINT")
        if len(rows) + 1 > 128 or size > ARTIFACT_BYTES:
            raise ValueError("LOCAL_INCLUSIVE_ARTIFACT_CAP")
        receipt_identity = put(actual, "LOCAL_OUTER_RECEIPT.json", record)
        final_rows, final_bytes = inventory(actual)
        if len(final_rows) != len(rows) + 1 or final_bytes != size:
            raise ValueError("LOCAL_FINAL_RETAINED_SET")
        check_total()
    except BaseException as error:
        failure.remember("local_retention", error)
    try:
        print(json.dumps({"request_id": run["request_id"],
                          "execution_route": "local_executor",
                          "passed_before_final_exit": failure.primary is None,
                          "complete_tree_quiescent": quiescent,
                          "outer_receipt": receipt_identity,
                          "elapsed_seconds": time.monotonic() - STARTED,
                          "original_failure": failure.record()},
                         sort_keys=True, allow_nan=False), flush=True)
        check_total()
    except BaseException as error:
        failure.remember("local_terminal_flush", error)
    finally:
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
            check_total()
        except BaseException as error:
            failure.remember("local_terminal_disarm", error)
    failure.raise_first()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
