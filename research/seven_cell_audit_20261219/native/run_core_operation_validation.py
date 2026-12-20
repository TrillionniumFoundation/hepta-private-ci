"""Real cold-process validation of the existing Cell journal's native consumer."""

import argparse
import json
from pathlib import Path
import subprocess
import time
import traceback

from native_memory_operations import encode, sha
from run_owner_next_use import create_case


def hashes(root):
    return {p.name: sha(p.read_bytes()) for p in root.iterdir() if p.is_file()}


def run(args):
    root = args.output.resolve()
    root.mkdir(exist_ok=False, parents=True)
    create_case(
        root,
        "clipped",
        1,
        1,
        2,
        [4096, 0, 32767, -32768, 32767, -32768],
        [[4096]],
        [[-4096]],
    )
    expected = [134217728, -134217728, 0, 0, 0]
    report = {
        "schema": "hepta.memory.core-operation-validation.v1",
        "passed": False,
        "checks": [],
    }
    processes = []

    def request(name, feature, timebase):
        value = {
            "operation_id": "operation." + name,
            "request_id": "request." + name,
            "partition_digest": "a" * 64,
            "features_q12": [feature],
            "monotonic_micros": timebase,
            "deadline_micros": timebase + 60_000_000,
        }
        path = root / (name + ".request.json")
        path.write_bytes(encode(value))
        return path

    def call(binary, state, req, mode, fault="none", exit_code=0):
        label = "%03d" % (len(processes) + 1)
        started = time.monotonic_ns()
        result = subprocess.run(
            [
                str(binary.resolve()),
                str(root / "clipped/model.bin"),
                str(root / "clipped/manifest.json"),
                str(req),
                str(state),
                mode,
                fault,
            ],
            capture_output=True,
            timeout=30,
        )
        (root / (label + ".stdout")).write_bytes(result.stdout)
        (root / (label + ".stderr")).write_bytes(result.stderr)
        processes.append(
            {
                "label": label,
                "exit_code": result.returncode,
                "wall_ns": time.monotonic_ns() - started,
                "stdout_sha256": sha(result.stdout),
                "stderr_sha256": sha(result.stderr),
            }
        )
        assert (
            result.returncode != 0
            if exit_code == "reject"
            else result.returncode == exit_code
        ), result.stderr.decode()
        return json.loads(result.stdout) if result.stdout else None

    try:
        first_request = request("first", 4096, 1_000_000)
        second_request = request("second", -4096, 2_000_000)
        for profile, binary in (
            ("native", args.native_binary),
            ("reference", args.reference_binary),
        ):
            state = root / (profile + "-state")
            first = call(binary, state, first_request, "bootstrap")
            assert first["inference_executions_in_process"] == 1
            assert first["receipt"]["representation"] == {
                "drive_q24": expected,
                "prediction_q24": [0] * 5,
            }
            assert (
                first["receipt"]["authority_granted"] is False
                and first["child_wall_elapsed_ns"] is None
            )
            original_state = hashes(state)
            replay = call(binary, state, first_request, "readback")
            assert (
                replay["receipt"] == first["receipt"]
                and replay["inference_executions_in_process"] == 0
            )
            assert (
                replay["process_id"] != first["process_id"]
                and hashes(state) == original_state
            )
            second = call(binary, state, second_request, "execute")
            assert second["current_sequence"] == 2
            assert (
                second["receipt"]["checkpoint_before"]
                == first["receipt"]["checkpoint_after"]
            )
            later_state = hashes(state)
            later_replay = call(binary, state, first_request, "execute")
            assert (
                later_replay["receipt"] == first["receipt"]
                and later_replay["inference_executions_in_process"] == 0
            )
            assert (
                later_replay["current_sequence"] == 2 and hashes(state) == later_state
            )
            conflict = root / (profile + ".conflict.json")
            value = json.loads(first_request.read_bytes())
            value["features_q12"] = [0]
            conflict.write_bytes(encode(value))
            call(binary, state, conflict, "execute", exit_code="reject")
            assert hashes(state) == later_state
            report["checks"].append(
                profile
                + ": exact clipped output, cold readback, next-use and immutable original operation"
            )
        state = root / "native-state"
        before = hashes(state)
        call(
            args.reference_binary, state, first_request, "readback", exit_code="reject"
        )
        assert hashes(state) == before
        report["checks"].append(
            "different runtime binary rejected without changing the retained state"
        )
        for fault, code in (("after-commit", 74), ("before-witness", 75)):
            state = root / fault
            call(args.native_binary, state, first_request, "bootstrap", fault, code)
            before = hashes(state)
            recovered = call(args.native_binary, state, first_request, "readback")
            assert (
                recovered["state"] == "completed"
                and recovered["inference_executions_in_process"] == 0
            )
            assert recovered["receipt"]["representation"]["drive_q24"] == expected
            assert recovered["current_sequence"] == 1
            after = hashes(state)
            assert before["journal.bin"] == after["journal.bin"]
            if fault == "after-commit":
                assert after == before
            else:
                assert before["witness.bin"] != after["witness.bin"]
            again = call(args.native_binary, state, first_request, "readback")
            assert again["receipt"] == recovered["receipt"] and hashes(state) == after
            next_result = call(args.native_binary, state, second_request, "execute")
            assert next_result["current_sequence"] == 2
            assert (
                next_result["receipt"]["checkpoint_before"]
                == recovered["receipt"]["checkpoint_after"]
            )
            report["checks"].append(
                fault + ": cold receipt recovery without inference, then exact next-use"
            )
        state = root / "after-infer"
        call(args.native_binary, state, first_request, "bootstrap", "after-infer", 73)
        before = hashes(state)
        unknown = call(args.native_binary, state, first_request, "readback")
        assert unknown["state"] == "UNKNOWN" and unknown["pending"] is True
        assert (
            unknown["inference_executions_in_process"] == 0
            and unknown["original_model_cost"] is None
        )
        call(args.native_binary, state, first_request, "execute", exit_code="reject")
        call(args.native_binary, state, second_request, "execute", exit_code="reject")
        assert hashes(state) == before
        report["checks"].append(
            "inference before commit remains UNKNOWN and blocks equal/new operation dispatch"
        )
        report.update(
            passed=True,
            native_base_model_invocations=2,
            reference_base_model_invocations=2,
            crash_scenarios=3,
            serving_admission=False,
            raw_diagnostic_logits_retained=False,
            child_wall_cost_atomically_recorded=False,
        )
    except Exception:
        report["error"] = traceback.format_exc()
    report["processes"] = processes
    (root / "RESULT.json").write_bytes(encode(report))
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "checks": len(report["checks"]),
                "processes": len(processes),
                "error": report.get("error"),
            }
        ),
        flush=True,
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-binary", type=Path, required=True)
    parser.add_argument("--reference-binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
