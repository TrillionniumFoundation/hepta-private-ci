"""One source-bound stdlib fault qualification; no retry or model replay."""
import time
ENTERED = time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import traceback
import zipfile


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, value):
    raw = value if type(value) is bytes else (
        json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    return pin(raw)


def checked(root, name, expected):
    rel = Path(name)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("relative snapshot member")
    path = root / rel
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular snapshot member")
    raw = path.read_bytes()
    if pin(raw) != {k: expected[k] for k in ("bytes", "sha256")}:
        raise ValueError("source identity: " + name)
    return raw


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    cpus = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpus[0]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executor-manifest", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.output.is_absolute() or args.output.parent.resolve(strict=True) != args.output.parent:
        raise ValueError("absolute output under existing resolved parent")
    os.umask(0o077)
    args.output.mkdir(mode=0o700, parents=False, exist_ok=False)
    result = {"schema": "hepta.f32-return-retention-execution.v1", "status": "started",
              "publication_commit": args.commit, "automatic_retry": False,
              "model_Torch_HIA_calls": 0, "child_returncode": None,
              "child_termination_confirmed": False, "Popen_returned": False}
    proc = None
    here = Path(__file__).resolve().parent
    try:
        if not re.fullmatch("[0-9a-f]{40}", args.commit):
            raise ValueError("immutable publication commit")
        if sys.implementation.name != "cpython" or sys.version.split()[0] != "3.14.4":
            raise ValueError("fixed CPython3.14.4")
        if sys.executable != "/usr/bin/python3":
            raise ValueError("fixed executable")
        em_raw = (here / "EXECUTOR_MANIFEST.json").read_bytes()
        if hashlib.sha256(em_raw).hexdigest() != args.executor_manifest:
            raise ValueError("executor manifest")
        em = json.loads(em_raw)
        snapshot = args.output / "executor_snapshot"
        snapshot.mkdir()
        for item in em["files"]:
            write(snapshot / item["path"], checked(here, item["path"], item))
        write(snapshot / "EXECUTOR_MANIFEST.json", em_raw)
        plan = json.loads((snapshot / "PLAN_FIXED.json").read_bytes())
        sm_raw = (here.parent / "SOURCE_MANIFEST.json").read_bytes()
        if hashlib.sha256(sm_raw).hexdigest() != plan["source_manifest_sha256"]:
            raise ValueError("qualification source manifest")
        sm = json.loads(sm_raw)
        source = args.output / "source_snapshot"
        source.mkdir()
        for item in sm["files"]:
            raw = checked(here.parent, item["path"], item)
            dest = source / item["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            write(dest, raw)
        write(source / "SOURCE_MANIFEST.json", sm_raw)
        write(args.output / "ADMISSION.json",
              {"source": pin(sm_raw), "executor": pin(em_raw), "python": sys.version,
               "executable": sys.executable, "implementation": sys.implementation.name,
               "limits": plan["child_limits"], "source_imports_before_child": 0})
        command = [sys.executable, "-I", "-S", str(source / "QUALIFY.py"),
                   "--manifest", plan["source_manifest_sha256"],
                   "--output", str(args.output / "qualification")]
        env = dict(os.environ)
        env.update(PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                   OPENBLAS_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
        with (args.output / "STDOUT.raw").open("xb") as stdout, (
                args.output / "STDERR.raw").open("xb") as stderr:
            write(args.output / "CHILD_INTENT.json",
                  {"argv": command, "new_process_group": True, "retry": False})
            remaining = ENTERED + plan["admission_wait_deadline_seconds"] - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("deadline before Popen; no child started")
            proc = subprocess.Popen(command, stdout=stdout, stderr=stderr, env=env,
                                    start_new_session=True, preexec_fn=limits)
            result["Popen_returned"] = True
            result["child_pid"] = proc.pid
            remaining = ENTERED + plan["admission_wait_deadline_seconds"] - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("deadline after Popen")
            result["child_returncode"] = proc.wait(
                timeout=min(plan["child_wait_seconds"], remaining))
            result["child_termination_confirmed"] = True
        if result["child_returncode"] != 0:
            raise RuntimeError("first qualification returned nonzero")
        returned = (args.output / "qualification/RESULT.json").read_bytes()
        result["returned_result"] = pin(returned)
        if not json.loads(returned)["passed"]:
            raise RuntimeError("first qualification did not pass")
        result["status"] = "passed"
    except BaseException as error:
        result.update(status="failed", error_type=type(error).__name__, error=str(error),
                      traceback=traceback.format_exc())
    finally:
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
                result["child_returncode"] = proc.wait(timeout=5)
                result["child_termination_confirmed"] = True
            except BaseException as cleanup:
                result["cleanup_error"] = {"type": type(cleanup).__name__, "error": str(cleanup)}
        elif proc is not None:
            result["child_returncode"] = proc.returncode
            result["child_termination_confirmed"] = True
        result["elapsed_before_archive_seconds"] = time.monotonic() - ENTERED
        write(args.output / "EXECUTION.json", result)
    members = []
    for path in sorted(args.output.rglob("*")):
        if path.is_symlink():
            raise ValueError("no symlink in retained originals")
        if path.is_file():
            raw = path.read_bytes()
            members.append({"path": path.relative_to(args.output).as_posix(), **pin(raw)})
    write(args.output / "FILE_MANIFEST.json", {"files": members})
    archive = args.output.parent / (args.output.name + ".original.zip")
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as bundle:
        for item in members:
            bundle.write(args.output / item["path"], item["path"])
        bundle.write(args.output / "FILE_MANIFEST.json", "FILE_MANIFEST.json")
    with zipfile.ZipFile(archive) as bundle:
        if bundle.testzip() is not None:
            raise ValueError("original archive CRC")
        for item in members:
            if pin(bundle.read(item["path"])) != {k: item[k] for k in ("bytes", "sha256")}:
                raise ValueError("archive member identity")
    raw = archive.read_bytes()
    transport = {"archive": str(archive), **pin(raw), "all_members_verified": len(members),
                 "limit_bytes": 4 << 20, "within_limit": len(raw) <= 4 << 20,
                 "original_execution_status": result["status"], "retry": False}
    write(args.output / "TRANSPORT_RECEIPT.json", transport)
    print(json.dumps(transport, sort_keys=True), flush=True)
    return 0 if result["status"] == "passed" and transport["within_limit"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
