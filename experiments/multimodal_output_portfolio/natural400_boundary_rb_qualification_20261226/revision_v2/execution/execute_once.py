"""Create-only one-shot supervisor. No retry, optimizer import, model or data access."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import zipfile

THREAD_NAMES = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
ARCHIVE_CAP = 32 * 1024 * 1024


def raw_json(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def create(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        offset = 0
        while offset < len(raw):
            count = os.write(fd, raw[offset:])
            if type(count) is not int or count <= 0 or count > len(raw) - offset:
                raise OSError("Incomplete write; original prefix retained")
            offset += count
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != raw:
        raise OSError("Saved bytes differ")


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def admit(directory, filename, expected):
    raw = (directory / filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Manifest SHA differs: " + filename)
    manifest = json.loads(raw)
    if {p.name for p in directory.iterdir()} != set(manifest["files"]) | {filename}:
        raise ValueError("Complete source/executor directory differs")
    for name, wanted in manifest["files"].items():
        if Path(name).name != name or identity(directory / name) != wanted:
            raise ValueError("Member identity differs: " + name)
    return raw, manifest


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (40, 45))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024 * 1024,) * 2)
    os.setpriority(os.PRIO_PROCESS, 0, 15)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--role", choices=("qualify", "io"), default="qualify")
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--executor-manifest", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    errors, child_exit, process, timed_out = [], None, None, False
    child_args = None
    archive = output.with_name(output.name + ".original.zip")
    try:
        if len(args.commit) != 40 or any(c not in "0123456789abcdef" for c in args.commit):
            raise ValueError("Actual immutable publication commit required")
        source, executor = Path(args.source).resolve(), Path(__file__).resolve().parent
        create(output / "INTENT.json", raw_json({
            "arguments": vars(args), "executable": str(Path(sys.executable).resolve()),
            "role": args.role, "retry": 0, "wait_seconds_after_popen": 60,
            "requested_outer_operator_timeout_seconds": 90,
            "requested_outer_cpu_percent": 100, "requested_outer_memory_bytes": 512 * 1024 * 1024,
            "requested_outer_nice": 15, "child_cpu": [40, 45],
            "child_address_space": 256 * 1024 * 1024,
            "archive_cap_is_post_creation": ARCHIVE_CAP}))
        _, em = admit(executor, "EXECUTOR_MANIFEST.json", args.executor_manifest)
        _, sm = admit(source, "SOURCE_MANIFEST.json", args.source_manifest)
        plan = json.loads((executor / "PLAN.json").read_bytes())
        if plan["source_manifest_sha256"] != args.source_manifest:
            raise ValueError("Executor plan binds another source")
        for directory, name, manifest in ((source, "source", sm), (executor, "executor", em)):
            manifest_name = "SOURCE_MANIFEST.json" if name == "source" else "EXECUTOR_MANIFEST.json"
            for member in (*manifest["files"], manifest_name):
                raw = (directory / member).read_bytes()
                create(output / name / member, raw)
                if identity(output / name / member) != identity(directory / member):
                    raise ValueError("Snapshot differs")
        admit(output / "source", "SOURCE_MANIFEST.json", args.source_manifest)
        admit(output / "executor", "EXECUTOR_MANIFEST.json", args.executor_manifest)
        environment = os.environ.copy()
        for name in THREAD_NAMES:
            environment[name] = "1"
        child_args = [str(Path(sys.executable).resolve()), "-I", "-S", "-B",
                      str(output / "source" / "run_qualification.py"),
                      "--output", str(output / "science"),
                      "--source-manifest", args.source_manifest,
                      "--published-commit", args.commit, "--role", args.role]
        create(output / "CHILD_COMMAND.json", raw_json({
            "argv": child_args, "cwd": str(output / "source"),
            "source_manifest_sha256": args.source_manifest,
            "executor_manifest_sha256": args.executor_manifest}))
        with open(output / "stdout.bin", "xb", buffering=0) as stdout, open(output / "stderr.bin", "xb", buffering=0) as stderr:
            process = subprocess.Popen(child_args, cwd=output / "source", env=environment,
                                       stdout=stdout, stderr=stderr, start_new_session=True,
                                       preexec_fn=limits)
            try:
                child_exit = process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, signal.SIGKILL)
                child_exit = process.wait(timeout=3)
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
        if child_exit != 0 or timed_out:
            raise RuntimeError("Original child failed or timed out")
        result = json.loads((output / "science" / "RESULT.json").read_bytes())
        status = json.loads((output / "science" / "PROCESS.json").read_bytes())
        admission = json.loads((output / "science" / "ADMISSION.json").read_bytes())
        if (result.get("status") != "PASSED" or status.get("status") != "PASSED"
                or status.get("error") is not None or status.get("finalization_errors") != []
                or admission.get("source_manifest_sha256") != args.source_manifest
                or admission.get("published_commit") != args.commit
                or admission.get("role") != args.role
                or result.get("qualification_role") != args.role
                or status.get("qualification_role") != args.role
                or result["counts"]["cases_passed"] != (21 if args.role == "qualify" else 6)):
            raise ValueError("Returned qualification is not complete")
        science_manifest = json.loads((output / "science" / "FILE_MANIFEST.json").read_bytes())
        actual = {str(p.relative_to(output / "science")) for p in (output / "science").rglob("*")
                  if p.is_file() and p != output / "science" / "FILE_MANIFEST.json"}
        if actual != set(science_manifest["files"]):
            raise ValueError("Complete science prefix differs")
        for name, wanted in science_manifest["files"].items():
            if Path(name).is_absolute() or ".." in Path(name).parts or identity(output / "science" / name) != wanted:
                raise ValueError("Science member identity differs")
    except BaseException as exc:
        errors.append({"phase": "execute_or_admit", "type": type(exc).__name__,
                       "message": str(exc), "traceback": traceback.format_exc()})
    if process is not None and process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
            child_exit = process.wait(timeout=3)
        except BaseException as exc:
            errors.append({"phase": "terminate_child", "type": type(exc).__name__, "message": str(exc)})
    record = {"child_exit": child_exit, "timed_out": timed_out, "errors": errors,
              "wall_seconds_before_archive": time.monotonic() - started,
              "child_pid": None if process is None else process.pid,
              "source_manifest_sha256": args.source_manifest,
              "executor_manifest_sha256": args.executor_manifest, "commit": args.commit,
              "role": args.role, "status_before_archive": "PASSED" if child_exit == 0 and not errors else "FAILED"}
    try:
        create(output / "PROCESS.json", raw_json(record))
    except BaseException as exc:
        errors.append({"phase": "save_process", "type": type(exc).__name__, "message": str(exc)})
    try:
        mf = {"files": {str(p.relative_to(output)): identity(p)
                        for p in sorted(output.rglob("*"))
                        if p.is_file() and p != output / "FILE_MANIFEST.json"}}
        create(output / "FILE_MANIFEST.json", raw_json(mf))
    except BaseException as exc:
        errors.append({"phase": "save_manifest", "type": type(exc).__name__, "message": str(exc)})
    archive_identity = None
    try:
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for path in sorted(output.rglob("*")):
                if path.is_file():
                    zf.write(path, str(path.relative_to(output)))
        archive_identity = identity(archive)
        if archive_identity["bytes"] > ARCHIVE_CAP:
            raise RuntimeError("Original archive exceeds fixed post-creation cap; retained")
        with zipfile.ZipFile(archive, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise ValueError("Original archive CRC differs: " + bad)
            names = zf.namelist()
            expected_names = [str(p.relative_to(output)) for p in sorted(output.rglob("*")) if p.is_file()]
            if names != expected_names:
                raise ValueError("Complete archive member order differs")
            for name in names:
                if zf.read(name) != (output / name).read_bytes():
                    raise ValueError("Original archive bytes differ")
    except BaseException as exc:
        errors.append({"phase": "archive", "type": type(exc).__name__, "message": str(exc),
                       "traceback": traceback.format_exc()})
    handoff = {"status": "PASSED" if child_exit == 0 and not errors else "FAILED",
               "child_exit": child_exit, "timed_out": timed_out, "errors": errors,
               "output": str(output), "archive": str(archive), "archive_identity": archive_identity,
               "source_manifest_sha256": args.source_manifest,
               "executor_manifest_sha256": args.executor_manifest, "commit": args.commit,
               "outer_wall_seconds": time.monotonic() - started, "retry": 0, "role": args.role}
    create(output.with_name(output.name + ".HANDOFF.json"), raw_json(handoff))
    print(json.dumps(handoff, sort_keys=True), flush=True)
    return 0 if handoff["status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
