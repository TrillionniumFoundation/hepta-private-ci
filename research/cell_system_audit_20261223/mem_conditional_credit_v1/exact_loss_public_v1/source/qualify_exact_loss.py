"""Run the frozen 14 native numerical cases once; imports do not load a library."""
import argparse
import hashlib
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from exact_cases import native_cases
from exact_native import ExactLossNativeV1, save_json
from exact_reference import evaluate
from exact_wire import verify_binding


def require(value, label):
    if not value:
        raise RuntimeError(label)


def qualify(library, library_sha256, output, deadline):
    output.mkdir()
    started = time.monotonic_ns()
    cpu0 = time.process_time_ns()
    native = None
    completed = []
    try:
        rows = native_cases()
        require(len(rows) == 14, "fixed fourteen-case denominator")
        require(time.monotonic_ns() < deadline, "original qualification deadline")
        native = ExactLossNativeV1(library, library_sha256, output / "native")
        for row in rows:
            verify_binding(row["raw"])
            expected_status, expected_frame = evaluate(
                row["raw"], output_capacity=row["output_capacity"],
                workspace_length=row["workspace_length"])
            require(expected_status == row["expected_status"], "literal case vs reference")
            if expected_frame is not None:
                require(int.from_bytes(expected_frame[112:120], "little", signed=True)
                        == row["expected_delta"], "literal expected exact numerator")
            require(time.monotonic_ns() < deadline, "original deadline before native")
            status, before, after, returned = native.invoke(row, deadline)
            require(status == expected_status, "actual f0 status")
            expected = bytearray(before[1])
            if expected_frame is not None:
                expected[16:208] = expected_frame
            require(after[1] == bytes(expected), "full original output and tail")
            require(after[0] == before[0] and after[2] == before[2], "read/workspace changed")
            outcome = {
                "case_id": row["case_id"], "status": "PASS", "native_calls": 1,
                "status_u32": status, "expected_delta_numerator_q48": row["expected_delta"],
                "actual_delta_numerator_q48": (
                    int.from_bytes(after[1][128:136], "little", signed=True) if status == 192 else None),
                "output_sha256": hashlib.sha256(after[1]).hexdigest(),
                "return_record_native_calls": returned["native_calls"],
                "scope": "ABI_SYNTHETIC_NUMERICAL_DOMAIN_ONLY",
            }
            save_json(output / "native" / row["case_id"] / "OUTCOME.json", outcome)
            completed.append(outcome)
            require(time.monotonic_ns() < deadline, "original deadline after retained case")
        require(native.begun == native.returned == len(completed) == 14, "actual complete count")
        require(sum(row["status_u32"] == 192 for row in completed) == 8, "eight legal results")
        require(sum(row["status_u32"] == 0 for row in completed) == 6, "six zero-write refusals")
        result = {
            "schema": "hepta.mem.exact-loss.qualification.v1", "status": "PASS",
            "native_begin": 14, "native_confirmed_return": 14, "native_unknown_intervals": 0,
            "native_success": 8, "native_refusal": 6, "host_refusal_cases": 0,
            "library": native.identity, "completed": completed,
            "started_monotonic_ns": started, "original_deadline_monotonic_ns": deadline,
            "observed_monotonic_ns": time.monotonic_ns(),
            "process_cpu_ns_before_result": time.process_time_ns() - cpu0,
            "scope": {"old_forward": 0, "old_trace": 0, "old_MEM": 0,
                      "Reader": 0, "official_data": 0, "training": 0, "owner_prefix": 0},
            "not_covered_by_native_rejection_roster": [
                "shape", "output_capacity", "workspace_length", "magic", "version",
                "context_zero", "binding_zero", "reserved", "aliasing",
            ],
        }
        require(result["observed_monotonic_ns"] < deadline, "original final child deadline")
        save_json(output / "QUALIFICATION_RESULT.json", result)
        require(time.monotonic_ns() < deadline, "original deadline after result persistence")
        return result
    except BaseException as error:
        save_json(output / "QUALIFICATION_FAILURE.json", {
            "schema": "hepta.mem.exact-loss.failure.v1", "status": "FAIL",
            "error": repr(error), "traceback": traceback.format_exc(),
            "completed_case_ids": [row["case_id"] for row in completed],
            "in_process_begin": None if native is None else native.begun,
            "in_process_returned": None if native is None else native.returned,
            "observed_monotonic_ns": time.monotonic_ns(),
            "scope": "partial only; original BEGIN/RETURN and outer terminal remain necessary",
        })
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", required=True, type=Path)
    parser.add_argument("--library-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--deadline-ns", required=True, type=int)
    args = parser.parse_args()
    qualify(args.library, args.library_sha256, args.output, args.deadline_ns)
