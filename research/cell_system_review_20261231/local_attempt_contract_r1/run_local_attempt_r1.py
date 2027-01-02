#!/usr/bin/env python3
"""One fresh standalone verification; no network, HIA, model or automatic retry."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

FILES = ("local_attempt.rs", "local_attempt_codec.rs", "local_attempt_tests.rs",
         "verify_local_attempt.rs", "verify_wire_vectors.rs", "WIRE_VECTORS.tsv")


def bytes_identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob_sha1": hashlib.sha1(
                b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def identity(path):
    return bytes_identity(path.read_bytes())


def write_new(path, raw):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(raw)


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--rustc", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--execution-id", required=True)
    args = parser.parse_args()
    source_dir = Path(args.source_dir).resolve(strict=True)
    manifest_path = Path(args.manifest).resolve(strict=True)
    compiler = Path(args.rustc).resolve(strict=True)
    output = Path(args.output_dir).resolve()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    result = {"schema": "hepta.local-attempt-standalone-verification.v1",
              "execution_id": args.execution_id, "started_utc": utc(),
              "status": "incomplete", "rust_test_launch_requested": False,
              "new_hia_calls": 0, "new_model_calls": 0,
              "new_independent_histories": 0,
              "production_integration": False, "cargo_suite": False,
              "python": sys.version, "platform": platform.platform(),
              "commands": [], "input_before": {}, "input_after": {}}
    started = time.perf_counter_ns()
    manifest_before = identity(manifest_path)
    succeeded = False

    def invoke(label, command, timeout):
        begin = time.perf_counter_ns()
        entry = {"label": label, "argv": [str(part) for part in command],
                 "timeout_seconds": timeout}
        try:
            completed = subprocess.run(entry["argv"], cwd=output, capture_output=True,
                                       check=False, timeout=timeout)
            stdout, stderr = completed.stdout, completed.stderr
            entry["exit_code"] = completed.returncode
            entry["timed_out"] = False
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b"", error.stderr or b""
            entry["exit_code"] = None
            entry["timed_out"] = True
        entry["host_wall_ns"] = time.perf_counter_ns() - begin
        write_new(output / (label + ".stdout"), stdout)
        write_new(output / (label + ".stderr"), stderr)
        entry["stdout"] = identity(output / (label + ".stdout"))
        entry["stderr"] = identity(output / (label + ".stderr"))
        result["commands"].append(entry)
        if entry["timed_out"] or entry["exit_code"] != 0:
            raise RuntimeError(label + " did not complete successfully")
        return stdout.decode("utf-8", errors="strict")

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["schema"] != "hepta.local-attempt-research-input.v1":
            raise ValueError("unsupported input manifest")
        if manifest["required_rustc_release"] != "1.96.0":
            raise ValueError("project release pin changed")
        entries = manifest["files"]
        if len(entries) != len(FILES) or {entry["name"] for entry in entries} != set(FILES):
            raise ValueError("exactly the six declared source and fixture files are required")
        frozen = {entry["name"]: entry for entry in entries}
        for name in FILES:
            raw = (source_dir / name).read_bytes()
            actual = bytes_identity(raw)
            result["input_before"][name] = actual
            if (actual["bytes"], actual["git_blob_sha1"], actual["sha256"]) != (
                    frozen[name]["bytes"], frozen[name]["git_blob_sha1"], frozen[name]["sha256"]):
                raise ValueError("source differs from immutable input pin: " + name)
            write_new(output / name, raw)
        result["compiler"] = {"path": str(compiler), **identity(compiler)}
        version = invoke("compiler_version", [compiler, "--version", "--verbose"], 30)
        result["compiler_version"] = version
        release = re.search(r"^release: (.+)$", version, re.MULTILINE)
        if release is None or release.group(1) != "1.96.0":
            raise ValueError("compiler is not project release 1.96.0")
        executable = output / ("verify_local_attempt.exe" if os.name == "nt" else "verify_local_attempt")
        invoke("compile", [compiler, "--edition=2024", "--test", "-C", "overflow-checks=yes",
                           output / "verify_local_attempt.rs", "-o", executable], 120)
        executable.chmod(0o700)
        result["test_binary"] = identity(executable)
        result["rust_test_launch_requested"] = True
        tests = invoke("tests", [executable, "--test-threads=1"], 30)
        counts = re.search(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;", tests)
        if counts is None or tuple(map(int, counts.groups())) != (10, 0, 0):
            raise ValueError("the original complete ten-test panel did not pass")
        result["tests"] = {"passed": 10, "failed": 0, "ignored": 0}
        wire_binary = output / ("verify_wire_vectors.exe" if os.name == "nt" else "verify_wire_vectors")
        invoke("compile_wire", [compiler, "--edition=2024", "-C", "overflow-checks=yes",
                                output / "verify_wire_vectors.rs", "-o", wire_binary], 120)
        wire_binary.chmod(0o700)
        result["wire_binary"] = identity(wire_binary)
        wire = json.loads(invoke("wire_vectors", [wire_binary, output / "WIRE_VECTORS.tsv"], 30))
        if wire != {"status": "passed", "records": 44, "valid": 8, "invalid": 36}:
            raise ValueError("independent wire vector panel did not pass completely")
        result["wire_vectors"] = wire
        succeeded = True
    except Exception as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        for name in FILES:
            path = source_dir / name
            result["input_after"][name] = identity(path) if path.is_file() else None
        result["compiled_source_after"] = {name: identity(output / name) if (output / name).is_file() else None for name in FILES}
        result["compiled_source_unchanged"] = result["input_before"] == result["compiled_source_after"]
        result["manifest_before"] = manifest_before
        result["manifest_after"] = identity(manifest_path)
        result["source_unchanged"] = result["input_before"] == result["input_after"]
        result["manifest_unchanged"] = result["manifest_before"] == result["manifest_after"]
        succeeded = (succeeded and result["source_unchanged"] and result["manifest_unchanged"]
                     and result["compiled_source_unchanged"])
        result["status"] = "passed" if succeeded else "failed"
        result["ended_utc"] = utc()
        result["wrapper_host_wall_ns"] = time.perf_counter_ns() - started
        write_new(output / "RESULT_LOCAL_ATTEMPT_R1.json",
                  (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode())
        files = [{"name": path.name, **identity(path)} for path in sorted(output.iterdir())
                 if path.is_file()]
        write_new(output / "OUTPUT_MANIFEST_R1.json",
                  (json.dumps({"execution_id": args.execution_id, "files": files}, indent=2) + "\n").encode())
    print(json.dumps({"execution_id": args.execution_id, "status": result["status"],
                      "result_path": str(output / "RESULT_LOCAL_ATTEMPT_R1.json")}))
    return 0 if succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
