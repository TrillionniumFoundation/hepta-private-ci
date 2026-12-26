"""Invoke the already-qualified binary once per fixed request; no build or tests."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import time
import traceback

BINARY_SHA = "223bba3ed83efcaf9517069775e717462feb3e30afa03520507911cc01ff482b"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_identity(path):
    digest = hashlib.sha256()
    size = 0
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
            size += len(chunk)
    return {"bytes": size, "sha256": digest.hexdigest()}


def write(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def main():
    parser = argparse.ArgumentParser()
    for name in ("binary", "package", "package-manifest-sha256", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    package, binary = Path(args.package).resolve(), Path(args.binary).resolve()
    manifest_raw = (package/"FILE_MANIFEST.json").read_bytes()
    if identity(manifest_raw)["sha256"] != args.package_manifest_sha256:
        raise ValueError("External prepared payload identity differs")
    manifest = json.loads(manifest_raw)
    for name, expected in manifest["files"].items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or (package/path).is_symlink() or file_identity(package/path) != expected:
            raise ValueError("Prepared source/model/request changed")
    payload = json.loads((package/"PAYLOAD.json").read_bytes())
    if (payload["binary_sha256"] != BINARY_SHA or file_identity(binary)["sha256"] != BINARY_SHA
            or file_identity(__file__) != manifest["files"]["run_native_replay.py"]
            or payload["panel_order"] != ["cold", "warm"] or payload["planned_native_calls"] != 1024
            or [(r["row"], r["mode"]) for r in payload["requests"]] != [(i, m) for i in range(256) for m in (0, 1)]):
        raise ValueError("Qualified binary or complete prospective matrix differs")
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    started, cpu_before = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"schema": "hepta.native-validation-replay.execution.v1", "status": "running",
        "source_freeze_commit": payload["source_freeze_commit"], "source_manifest_sha256": payload["replay_source_manifest_sha256"],
        "package_file_manifest_sha256": args.package_manifest_sha256, "payload_sha256": manifest["payload_sha256"],
        "binary_sha256": BINARY_SHA, "python": platform.python_version(), "platform": platform.platform(),
        "executions": [], "new_builds": 0, "unit_test_runs": 0, "optimizer_updates": 0,
        "candidate_selection": False, "wall_limit_seconds": 600, "per_case_limit_seconds": 30}
    try:
        for panel in payload["panel_order"]:
            destination = output/panel
            destination.mkdir()
            artifacts = package/"models"/panel
            command = [str(binary), str(artifacts/"model.hcsno"), str(artifacts/"control.hcsnc"), str(artifacts/"expected_binding.json")]
            for request in payload["requests"]:
                remaining = 600-(time.perf_counter()-started)
                if remaining <= 0:
                    raise TimeoutError("Fixed complete replay wall limit reached")
                name = f"case{request['row']:03d}_mode{request['mode']}"
                raw, tick = (package/request["path"]).read_bytes(), time.perf_counter()
                if identity(raw) != {k: request[k] for k in ("bytes", "sha256")}:
                    raise ValueError("Request changed after admission")
                try:
                    completed = subprocess.run(command, input=raw, capture_output=True, timeout=min(30., remaining), check=False)
                    stdout, stderr, exit_code, timed_out = completed.stdout, completed.stderr, completed.returncode, False
                except subprocess.TimeoutExpired as error:
                    stdout, stderr, exit_code, timed_out = error.stdout or b"", error.stderr or b"", None, True
                write(destination/(name+".stdout.json"), stdout)
                write(destination/(name+".stderr.txt"), stderr)
                row = {"panel": panel, "row": request["row"], "index": request["index"], "mode": request["mode"],
                    "request_sha256": request["sha256"], "stdout": identity(stdout), "stderr": identity(stderr),
                    "exit_code": exit_code, "timed_out": timed_out, "seconds": time.perf_counter()-tick}
                result["executions"].append(row)
                with (output/"EXECUTIONS.jsonl").open("ab") as stream:
                    stream.write((json.dumps(row, sort_keys=True)+"\n").encode())
                    stream.flush()
                    os.fsync(stream.fileno())
        if file_identity(binary)["sha256"] != BINARY_SHA or any(file_identity(package/n) != v for n, v in manifest["files"].items()):
            raise ValueError("Qualified binary or declared payload changed during replay")
        result["status"] = "passed" if len(result["executions"]) == 1024 and all(r["exit_code"] == 0 for r in result["executions"]) else "failed"
    except Exception as error:
        result.update(status="failed", error=repr(error), traceback=traceback.format_exc())
    finally:
        cpu_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(completed_cases=len(result["executions"]), wall_seconds=time.perf_counter()-started,
            native_children_cpu_seconds=cpu_after.ru_utime+cpu_after.ru_stime-cpu_before.ru_utime-cpu_before.ru_stime,
            numerical_parity_not_yet_evaluated=True, automatic_retry=False)
        write(output/"RUN.json", encoded(result))
        files = {str(p.relative_to(output)): file_identity(p) for p in sorted(output.rglob("*")) if p.is_file()}
        write(output/"FILE_MANIFEST.json", encoded({"files": files}))
        print(json.dumps({k: v for k, v in result.items() if k != "executions"}, sort_keys=True))
    if result["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
