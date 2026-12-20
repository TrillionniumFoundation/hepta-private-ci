"""One new process resumes the original Q24 state; no retry or hidden warmup."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

from build import DEPENDENCIES, require, sha, write
from check_cases import input_at, trajectory_parameters


def suffix_child(
    native, payload_path, expected_sha, build_sha, library_sha, freeze_sha
):
    payload_bytes = payload_path.read_bytes()
    require(
        hashlib.sha256(payload_bytes).hexdigest() == expected_sha,
        "original suffix bytes",
    )
    payload = json.loads(payload_bytes)
    require(
        payload["schema"] == "hepta.hia-diagonal-q24-saved-state.v1", "suffix schema"
    )
    require(payload["build_result_sha256"] == build_sha, "suffix original build")
    require(payload["library_sha256"] == library_sha, "suffix original library")
    require(payload["freeze_sha256"] == freeze_sha, "suffix original source")
    require(payload["dependencies"] == DEPENDENCIES, "suffix fixed dependencies")
    a, b, _ = trajectory_parameters()
    require(payload["a"] == a and payload["b"] == b, "unchanged suffix coefficients")
    require(payload["first_step"] == 65 and payload["last_step"] == 256, "suffix range")
    require(payload["inputs"] == [input_at(t) for t in range(65, 257)], "suffix inputs")
    state, states = payload["saved_actual_state"], []
    for step, inputs in enumerate(payload["inputs"], start=65):
        state = native.step(f"fresh_process_suffix/{step}", a, b, state, inputs)
        states.append(state)
    require(len(states) == 192, "complete fresh-process suffix")
    return {
        "case": "fresh_process_suffix",
        "states": states,
        "input_sha256": expected_sha,
    }


def run_suffix(args, a, b, states, inputs_all, build_sha, library_sha):
    payload_path = args.output / "RESUME_INPUT.json"
    write(
        payload_path,
        {
            "schema": "hepta.hia-diagonal-q24-saved-state.v1",
            "build_result_sha256": build_sha,
            "library_sha256": library_sha,
            "freeze_sha256": sha(args.freeze),
            "dependencies": DEPENDENCIES,
            "a": a,
            "b": b,
            "saved_actual_state": states[63],
            "first_step": 65,
            "last_step": 256,
            "inputs": inputs_all[64:],
        },
    )
    payload_sha = sha(payload_path)
    child_output = args.output / "fresh-process-suffix"
    command = [
        sys.executable,
        "-B",
        str(Path(__file__).with_name("check.py").resolve()),
        "--build",
        str(args.build.resolve()),
        "--freeze",
        str(args.freeze.resolve()),
        "--g-build",
        str(args.g_build.resolve()),
        "--g-freeze",
        str(args.g_freeze.resolve()),
        "--g-generator",
        str(args.g_generator.resolve()),
        "--output",
        str(child_output.resolve()),
        "--child-payload",
        str(payload_path.resolve()),
        "--child-payload-sha256",
        payload_sha,
    ]
    record = {
        "schema": "hepta.hia-diagonal-q24-child-process.v1",
        "command": command,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "timeout_seconds": 30,
        "parent_pid": os.getpid(),
        "retried": False,
    }
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.perf_counter()
    process = failure = failure_traceback = None
    try:
        with (args.output / "CHILD_STDOUT.log").open("xb") as stdout:
            with (args.output / "CHILD_STDERR.log").open("xb") as stderr:
                process = subprocess.Popen(command, stdout=stdout, stderr=stderr)
                record["pid"] = process.pid
                write(
                    args.output / "CHILD_STARTED.json",
                    {**record, "observation": "STARTED"},
                )
                try:
                    record["returncode"] = process.wait(timeout=30)
                    record["timed_out"] = False
                except subprocess.TimeoutExpired:
                    process.kill()
                    record["returncode"] = process.wait()
                    record["timed_out"] = True
    except BaseException as error:
        failure, failure_traceback = error, error.__traceback__
        record["error"] = traceback.format_exc()
    finally:
        cleanup_failure = None
        record["terminal_observed"] = None
        if process is not None:
            try:
                record["cleanup_kill_required"] = process.poll() is None
                if record["cleanup_kill_required"]:
                    process.kill()
                record["returncode"] = process.wait()
                record["terminal_observed"] = True
            except BaseException as error:
                cleanup_failure = error
                record["terminal_observed"] = False
                record["cleanup_error"] = traceback.format_exc()
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record["wall_seconds"] = time.perf_counter() - started
        record["child_user_seconds"] = after.ru_utime - before.ru_utime
        record["child_system_seconds"] = after.ru_stime - before.ru_stime
        try:
            write(args.output / "CHILD_PROCESS.json", record)
        except BaseException as error:
            original = failure if failure is not None else cleanup_failure
            if original is None:
                raise
            original.add_note(
                f"Child receipt write failed: {error!r}; "
                f"pid={record.get('pid')}, returncode={record.get('returncode')}, "
                f"terminal_observed={record['terminal_observed']}"
            )
        if cleanup_failure is not None:
            if failure is None:
                raise cleanup_failure
            failure.add_note("Child cleanup also failed: " + record["cleanup_error"])
    if failure is not None:
        raise failure.with_traceback(failure_traceback)
    require(
        record["returncode"] == 0 and not record["timed_out"], "fresh child execution"
    )
    require(record["pid"] != os.getpid(), "actually separate process")
    result_path = child_output / "CHECK_RESULT.json"
    result = json.loads(result_path.read_bytes())
    require(
        result["status"] == "PASS" and result["role"] == "fresh_process_suffix",
        "child status",
    )
    require(result["pid"] == record["pid"], "child process identity")
    require(result["library_sha256"] == library_sha, "fresh child library")
    require(result["build_result_sha256"] == build_sha, "fresh child build")
    require(result["freeze_sha256"] == sha(args.freeze), "fresh child source")
    require(result["dependencies"] == DEPENDENCIES, "fresh child dependencies")
    require(
        result["q24_native"]["native_calls_attempted"] == 192, "fresh child call count"
    )
    require(result["g_q12_native"] is None, "no G invocation inside child")
    require(result["cases"][0]["states"] == states[64:], "all original suffix states")
    require(sha(payload_path) == payload_sha, "original resume payload unchanged")
    return {
        "case": "saved_state_continuation",
        "saved_after_step": 64,
        "suffix_steps": 192,
        "all_outputs_equal": True,
        "child_pid": record["pid"],
        "child_process_record_sha256": sha(args.output / "CHILD_PROCESS.json"),
        "child_result_sha256": sha(result_path),
        "child_q24_native": result["q24_native"],
        "scope": "explicit saved numeric state in a new process; no owner/crash journal",
    }
