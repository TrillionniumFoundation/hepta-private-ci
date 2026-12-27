"""Execute the fixed 33 native + 6 host roster once after outer admission."""
import argparse
import hashlib
from pathlib import Path
import time
import traceback

import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from direct_cases import native_cases, host_cases
from direct_native import DirectNativeV1, save_json
from direct_reference import evaluate
from direct_wire import encode, reject_overlap, verify_binding


def require(condition, label):
    if not condition:
        raise RuntimeError(label)


def host_case(case_id, arguments, root, native):
    before = (native.begun, native.returned)
    if arguments is None:
        good = encode(0, hashlib.sha256(b"host-binding-original").digest())
        bad = bytearray(good)
        bad[16] ^= 4
        original = {"case_id": case_id, "raw_hex": bytes(bad).hex(),
                    "expected_exception": "ValueError",
                    "expected_message": "full frame binding differs"}
        operation = lambda: verify_binding(bytes(bad))
    else:
        message = ("pointer range endpoint overflow" if "overflow" in case_id
                   else "invalid pointer representation" if case_id == "negative-address"
                   else "overlapping nonempty buffers")
        original = {"case_id": case_id, "pointer_ranges": list(arguments),
                    "expected_exception": "ValueError", "expected_message": message}
        operation = lambda: reject_overlap(*arguments)
    case = root / case_id
    case.mkdir()
    save_json(case / "INPUT.json", original)
    try:
        operation()
    except ValueError as error:
        require(str(error) == original["expected_message"], "wrong host rejection")
        outcome = {"status": "EXPECTED_REJECTION", "exception": type(error).__name__,
                   "message": str(error), "native_begin_before_after": [before[0], native.begun],
                   "native_return_before_after": [before[1], native.returned]}
        require(before == (native.begun, native.returned), "host case dispatched native")
        save_json(case / "OUTCOME.json", outcome)
        return outcome
    raise RuntimeError("host refusal unexpectedly accepted")


def qualify(library, library_sha256, output):
    output.mkdir()
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    native = None
    completed = []
    try:
        rows = native_cases()
        require(len(rows) == 33, "native denominator")
        native = DirectNativeV1(library, library_sha256, output / "native")
        for row in rows:
            expected_status, expected_prefix = evaluate(
                row["raw"], output_capacity=row["output_capacity"],
                workspace_length=row["workspace_length"])
            require(expected_status == row["expected_status"], "case vs independent reference")
            status, before, after, returned = native.invoke(row)
            require(status == expected_status, "actual native status differs")
            expected_output = bytearray(before[1])
            if expected_prefix is not None:
                expected_output[16:144] = expected_prefix
            require(after[1] == bytes(expected_output), "full actual output/tail differs")
            require(after[0] == before[0] and after[2] == before[2], "read/workspace modified")
            completed.append({"case_id": row["case_id"], "status_u32": status,
                              "native_calls": 1, "kind": "success" if status == 128 else "native_refusal"})
            save_json(output / "native" / row["case_id"] / "OUTCOME.json",
                      {**completed[-1], "status": "PASS",
                       "expected_output_sha256": hashlib.sha256(expected_output).hexdigest(),
                       "actual_output_sha256": hashlib.sha256(after[1]).hexdigest(),
                       "return_record_native_calls": returned["native_calls"]})
        host_root = output / "host"
        host_root.mkdir()
        host = [host_case(name, args, host_root, native) for name, args in host_cases()]
        require(len(host) == 6 and native.begun == native.returned == 33, "fixed completed counts")
        result = {"schema": "hepta.mem.direct-quarter.qualification.v1", "status": "PASS",
                  "native_begin": native.begun, "native_confirmed_return": native.returned,
                  "native_unknown_intervals": 0,
                  "native_success": sum(x["status_u32"] == 128 for x in completed),
                  "native_refusal": sum(x["status_u32"] != 128 for x in completed),
                  "host_refusal": 6, "library": native.identity, "completed": completed,
                  "inner_started_monotonic_ns": started,
                  "whole_inner_wall_ns_before_result": time.perf_counter_ns() - started,
                  "whole_inner_process_cpu_ns_before_result": time.process_time_ns() - cpu_started,
                  "scope": {"model": 0, "Reader": 0, "old_MEM": 0, "old_trace": 0,
                            "training": 0, "official_data": 0}}
        save_json(output / "QUALIFICATION_RESULT.json", result)
        return result
    except BaseException as error:
        # A completed f0 followed by failed persistence remains unknown on disk.
        failure = {"schema": "hepta.mem.direct-quarter.failure.v1", "status": "FAIL",
                   "error": repr(error), "traceback": traceback.format_exc(),
                   "completed_case_ids": [x["case_id"] for x in completed],
                   "in_process_begin": None if native is None else native.begun,
                   "in_process_returned": None if native is None else native.returned,
                   "scope": "partial only; authoritative outer status and original BEGIN/RETURN required",
                   "wall_ns_before_failure_record": time.perf_counter_ns() - started}
        save_json(output / "QUALIFICATION_FAILURE.json", failure)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", required=True, type=Path)
    parser.add_argument("--library-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    qualify(args.library, args.library_sha256, args.output)
