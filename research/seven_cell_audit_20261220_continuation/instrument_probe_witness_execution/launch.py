"""One released fixed witness; no rebuild, old qualification rerun or retry."""

import argparse
import datetime
import hashlib
import json
import os
import resource
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

BASE = Path("/workspace/scratch/1d6dbe589671")
EVIDENCE = BASE / "continuation_20261220"
ROOT = EVIDENCE / "instrument_probe_witness"
FROZEN = ROOT / "source-v1"
TRANSPORT = EVIDENCE / "native_iv_migration/source-v1"
NATIVE = EVIDENCE / "native_iv_native"
OUTPUT, LAUNCH = ROOT / "result-v1", ROOT / "launch-v1"
PUBLICATION = "7d3f1da841e359123657c6b9da726596e00bb7d6"
SOURCE_PIN = "18d1ffca9061469a11bd416e6884cdff07051dc9ac6f51e8cc36cc14c8c04c6a"
PROTOCOL_PIN = "bdeb18e0abf9ad9fd7a6c4073163ce5d8f734953083195944a0beee347ded4d4"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(name, value):
    with (LAUNCH / name).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def source_gate(captured, launcher_pin):
    def checked(path, pin, size=None):
        raw = path.read_bytes()
        if sha(raw) != pin or (size is not None and len(raw) != size):
            raise ValueError("pinned bytes differ: " + str(path))
        captured[path] = raw
        return raw

    def capsule(root, pin, schema, publication, count):
        manifest = json.loads(checked(root / "SOURCE_MANIFEST.json", pin))
        if (manifest["schema"] != schema
                or manifest["publication_commit"] != publication
                or len(manifest["files"]) != count):
            raise ValueError("complete published capsule differs")
        for name, item in manifest["files"].items():
            if Path(name).name != name:
                raise ValueError("flat source capsule required")
            checked(root / "source" / name, item["sha256"], item["bytes"])

    checked(Path(__file__).resolve(), launcher_pin)
    capsule(FROZEN, SOURCE_PIN, "hepta.exogenous-probe.source.v1", PUBLICATION, 8)
    protocol = json.loads(checked(FROZEN / "source/protocol.json", PROTOCOL_PIN))
    if protocol["cases"] != ["actual_U", "independent_probe"] or protocol["rows"] != 64:
        raise ValueError("fixed two-call order and rows required")
    transport, native = protocol["transport_capsule"], protocol["native"]
    capsule(TRANSPORT, transport["source_pin"], transport["schema"],
            transport["publication_commit"], 8)
    capsule(NATIVE / "source-v1", native["source_pin"],
            "hepta.native-iv-w.source.v1", native["publication_commit"], 14)
    build = json.loads(checked(NATIVE / "build-v1/BUILD_RESULT.json", native["build_pin"]))
    if (build["status"] != "PASS" or build["source_pin"] != native["source_pin"]
            or build["library"] != "libtemporal_iv_w_q8.so"
            or build["library_sha256"] != native["library_pin"]):
        raise ValueError("successful original native build required")
    checked(NATIVE / "build-v1/SOURCE_MANIFEST.json", native["source_pin"])
    checked(NATIVE / "build-v1" / build["library"], native["library_pin"], 140072)
    for name, pin in native["qualification_files"].items():
        checked(NATIVE / "qualification-v1" / name, pin)


def read_result(record):
    path = OUTPUT / "RESULT.json"
    if not path.exists():
        record["native_outcome"] = "unknown; no terminal child result"
        return None
    raw = path.read_bytes()
    result = json.loads(raw)
    record.update(result_sha256=sha(raw), child_result_status=result["status"],
                  retained_host_cost=result.get("cost"),
                  retained_native_cost=result.get("native_cost"))
    return result


def check_result(result):
    if result is None:
        raise ValueError("complete original result required")
    n, h = result["native_cost"], result["cost"]
    if (result["status"] != "PASS" or result["source_pin"] != SOURCE_PIN
            or result["captured_inputs_unchanged"] is not True
            or result["postcheck_errors"] or h["cases_matched"] != 2
            or h["constructed_diagnostic_rows"] != 64
            or h["fraction_oracle_rows"] != 128 or h["compared_output_bytes"] != 480
            or not (n["attempted_calls"] == n["returned_calls"] == n["validated_abi_calls"] == 2)
            or not (n["completed_input_rows"] == n["candidate_fold_rows"] == 128)
            or n["returned_statuses"] != {"candidate": 2, "hold": 0, "reject": 0, "other": 0}
            or n["validated_statuses"] != {"candidate": 2, "hold": 0, "reject": 0}
            or [r["label"] for r in result["cases"]] != ["actual_U", "independent_probe"]
            or [r["coefficients_q8"] for r in result["cases"]] != [[352, 640], [256, 512]]):
        raise ValueError("complete two-call functional result differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--launcher-pin", required=True)
    args = parser.parse_args()
    LAUNCH.mkdir(parents=True, exist_ok=False)
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    command = [
        sys.executable, "-B", str(FROZEN / "source/run.py"),
        "--manifest", str(FROZEN / "SOURCE_MANIFEST.json"), "--source-pin", SOURCE_PIN,
        "--transport-manifest", str(TRANSPORT / "SOURCE_MANIFEST.json"),
        "--transport-source-root", str(TRANSPORT / "source"),
        "--native-manifest", str(NATIVE / "source-v1/SOURCE_MANIFEST.json"),
        "--native-source-root", str(NATIVE / "source-v1/source"),
        "--build", str(NATIVE / "build-v1"),
        "--qualification-root", str(NATIVE / "qualification-v1"), "--output", str(OUTPUT),
    ]
    record = {
        "schema": "hepta.exogenous-probe.outer-launch.v1", "status": "STARTED",
        "utc_start": datetime.datetime.now(datetime.UTC).isoformat(),
        "argv": command, "cwd": str(BASE), "source_pin": SOURCE_PIN,
        "publication_commit": PUBLICATION, "launcher_pin": args.launcher_pin,
        "planned_native_calls": 2, "planned_presented_rows": 128,
        "planned_unique_diagnostic_rows": 64, "new_scientific_samples": 0,
        "new_builds": 0, "repeated_qualifications": 0, "requested_attempts": 1,
        "automatic_retry": False, "child_started": False, "timeout_seconds": 120,
        "timing_scope": "Launcher interval after parse/mkdir and before OUTCOME persistence; includes gates, child startup/imports/exit, logs and postchecks. Child resource CPU covers the complete reaped child.",
    }
    save("LAUNCH.json", record)
    captured, process, failure, gate_passed = {}, None, None, False
    try:
        if OUTPUT.exists():
            raise ValueError("fresh output required; no automatic retry")
        source_gate(captured, args.launcher_pin)
        record["free_bytes_before"] = shutil.disk_usage(BASE).free
        if record["free_bytes_before"] < 16 * 1024 * 1024:
            raise RuntimeError("insufficient space to retain the fixed witness")
        save("SOURCE_GATE.json", {
            "status": "PASS", "source_pin": SOURCE_PIN,
            "files": {str(p): {"bytes": len(raw), "sha256": sha(raw)}
                      for p, raw in captured.items()},
        })
        gate_passed = True
        overrides = dict(PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1",
                         OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
        record["environment_overrides"] = overrides
        with (LAUNCH / "stdout.txt").open("xb") as stdout, (LAUNCH / "stderr.txt").open("xb") as stderr:
            try:
                process = subprocess.Popen(command, cwd=BASE,
                                           env=dict(os.environ, **overrides),
                                           stdin=subprocess.DEVNULL,
                                           stdout=stdout, stderr=stderr)
                record.update(child_started=True, child_pid=process.pid,
                              child_start_utc=datetime.datetime.now(datetime.UTC).isoformat())
                save("CHILD_STARTED.json", {"pid": process.pid, "argv": command,
                                           "utc": record["child_start_utc"]})
                record["exit_code"] = process.wait(timeout=120)
            finally:
                if process is not None and process.poll() is None:
                    record["stopped_own_child"] = True
                    process.kill()
                    record["exit_code"] = process.wait(timeout=15)
                if process is not None:
                    record["exit_code"] = process.returncode
                stdout.flush()
                stderr.flush()
                os.fsync(stdout.fileno())
                os.fsync(stderr.fileno())
                record["child_end_utc"] = datetime.datetime.now(datetime.UTC).isoformat()
        result = read_result(record)
        if record["exit_code"] != 0:
            raise RuntimeError("original child failed; retain without retry")
        check_result(result)
        record["status"] = "PASS_FIXED_FUNCTIONAL_WITNESS"
    except BaseException as error:  # noqa: BLE001 -- retain original failure and run all postchecks.
        failure = error
        record.update(status="FAIL_OR_INCOMPLETE", error=traceback.format_exc())
    finally:
        post_errors = []
        try:
            if record["child_started"]:
                read_result(record)
            else:
                record["native_outcome"] = "not started; no native call in this attempt"
        except BaseException:  # noqa: BLE001 -- preserve partial child-result failure.
            post_errors.append({"stage": "child_result", "error": traceback.format_exc()})
        for path, raw in captured.items():
            try:
                if path.read_bytes() != raw:
                    raise ValueError("outer input changed: " + str(path))
            except BaseException:  # noqa: BLE001 -- check every retained input independently.
                post_errors.append({"stage": "input_postcheck", "path": str(path),
                                    "error": traceback.format_exc()})
        files = {}
        try:
            if record["child_started"] and OUTPUT.exists():
                for path in sorted(OUTPUT.rglob("*")):
                    if path.is_file():
                        raw = path.read_bytes()
                        files[path.relative_to(OUTPUT).as_posix()] = {
                            "bytes": len(raw), "sha256": sha(raw)}
            save("OUTPUT_PINS.json", {"root": str(OUTPUT), "files": files})
        except BaseException:  # noqa: BLE001 -- preserve output-indexing failure.
            post_errors.append({"stage": "output_index", "error": traceback.format_exc()})
        if not gate_passed or post_errors:
            record["status"] = "FAIL_OR_INCOMPLETE"
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update(postcheck_errors=post_errors,
                      all_outer_inputs_unchanged=gate_passed and not post_errors,
                      outer_input_count=len(captured), output_files=len(files),
                      utc_end=datetime.datetime.now(datetime.UTC).isoformat(),
                      wall_ns=time.perf_counter_ns() - start,
                      launcher_cpu_ns=time.process_time_ns() - cpu,
                      child_user_seconds=after.ru_utime - before.ru_utime,
                      child_system_seconds=after.ru_stime - before.ru_stime,
                      free_bytes_after=shutil.disk_usage(BASE).free)
        try:
            save("OUTCOME.json", record)
        except BaseException as logging_error:
            if failure is not None:
                raise BaseExceptionGroup("launcher and outcome retention failed",
                                         [failure, logging_error]) from None
            raise
        print(json.dumps({"status": record["status"], "output_files": len(files),
                          "launch": str(LAUNCH), "result": str(OUTPUT)}))
    if failure is not None:
        raise failure
    if record["status"] != "PASS_FIXED_FUNCTIONAL_WITNESS":
        raise RuntimeError("outer witness postcheck failed")


if __name__ == "__main__":
    main()
