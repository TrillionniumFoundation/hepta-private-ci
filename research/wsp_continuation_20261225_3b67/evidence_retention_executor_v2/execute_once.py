"""Retention execution with admission/wait deadline accounting, not hard real time."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time
import traceback
import zipfile

ENTERED = time.monotonic()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def exact_tree(root, manifest_name, expected_sha):
    raw = (root / manifest_name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("Manifest identity differs: " + manifest_name)
    files = json.loads(raw)["files"]
    found = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if found != set(files) | {manifest_name}:
        raise ValueError("Complete file set differs: " + str(root))
    for name, wanted in files.items():
        item = root / name
        if Path(name).is_absolute() or ".." in Path(name).parts or item.is_symlink():
            raise ValueError("Source member is not a regular relative path")
        if pin(item.read_bytes()) != wanted:
            raise ValueError("Source member differs: " + name)
    return {**files, manifest_name: pin(raw)}


def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


def launch_before_deadline(deadline, clock, launch):
    """Reject a stale admission immediately before invoking the supplied launcher.

    No I/O occurs between the observed clock check and the launcher call here.
    Scheduling and the launcher itself are not an atomic hard-real-time boundary.
    """
    if deadline - clock() <= 0:
        raise TimeoutError("Outer deadline reached immediately before child launch")
    return launch()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--executor-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output, source = args.output.resolve(), args.source.resolve()
    if output == source or output.is_relative_to(source):
        raise ValueError("Outputs must be outside the immutable source")
    output.mkdir()
    process = None
    success = False
    receipt = {"automatic_retries": 0, "source_commit": args.source_commit,
               "child_started": False, "state": "admitting", "exit_code": None,
               "outer_deadline_seconds_from_entry": 30}
    try:
        here = Path(__file__).resolve().parent
        executor_files = exact_tree(here, "EXECUTOR_MANIFEST.json", args.executor_manifest_sha256)
        plan = json.loads((here / "PLAN_FIXED.json").read_bytes())
        if plan["outer_absolute_seconds"] != 30 or plan["automatic_retries"] != 0:
            raise ValueError("The fixed execution plan differs")
        if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
            raise ValueError("A full publication commit is required")
        executable = Path(sys.executable).resolve()
        observed = {"implementation": platform.python_implementation(),
                    "version": platform.python_version(), "executable": str(executable),
                    "executable_identity": pin(executable.read_bytes())}
        if (observed["implementation"] != plan["python"]["implementation"]
                or observed["version"] != plan["python"]["version"]
                or str(executable) != plan["python"]["executable"]
                or observed["executable_identity"]["sha256"] != plan["python"]["executable_sha256"]):
            raise ValueError("The exact admitted local interpreter differs")
        members = exact_tree(source, "SOURCE_MANIFEST.json", plan["source_manifest_sha256"])
        save(output / "INTENT.json", {"plan": plan, "environment": observed,
             "executor_manifest_sha256": args.executor_manifest_sha256,
             "source_commit": args.source_commit, "source_members": members})
        for label, root, entries in (("source", source, members), ("executor", here, executor_files)):
            for name, wanted in entries.items():
                destination = output / label / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                raw = (root / name).read_bytes()
                if pin(raw) != wanted:
                    raise ValueError("Source changed while materializing snapshot")
                with destination.open("xb") as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
        argv = [str(executable), "-I", "-S", "-B", str(output / "source/qualify_retention.py"),
                "--manifest-sha256", plan["source_manifest_sha256"],
                "--source-commit", args.source_commit, "--output", str(output / "qualification")]
        env = dict(os.environ)
        env.update(PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                   MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
        remaining = ENTERED + 30.0 - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Outer deadline reached before child launch")
        save(output / "CHILD_INTENT.json", {"argv": argv, "new_process_group": True,
             "remaining_outer_seconds": remaining, "limits": plan["child_limits"]})
        with (output / "stdout.txt").open("xb") as stdout, (output / "stderr.txt").open("xb") as stderr:
            process = launch_before_deadline(
                ENTERED + 30.0, time.monotonic,
                lambda: subprocess.Popen(argv, cwd=output, env=env, stdout=stdout, stderr=stderr,
                                         start_new_session=True, preexec_fn=child_limits))
            receipt.update(child_started=True, pid=process.pid, state="running")
            save(output / "CHILD_STARTED.json", {"pid": process.pid, "process_group": process.pid})
            try:
                receipt["exit_code"] = process.wait(timeout=max(0.001, ENTERED + 30 - time.monotonic()))
            except subprocess.TimeoutExpired:
                receipt["state"] = "outer_timeout"
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                receipt["exit_code"] = process.wait(timeout=3)
                raise TimeoutError("Fixed absolute outer process-group deadline reached")
            finally:
                stdout.flush()
                stderr.flush()
                os.fsync(stdout.fileno())
                os.fsync(stderr.fileno())
        result_path = output / "qualification/RESULT.json"
        result = json.loads(result_path.read_bytes()) if result_path.is_file() else None
        if receipt["exit_code"] != 0 or result is None or result.get("passed") is not True:
            raise RuntimeError("The first synthetic qualification did not pass")
        exact_tree(source, "SOURCE_MANIFEST.json", plan["source_manifest_sha256"])
        exact_tree(output / "source", "SOURCE_MANIFEST.json", plan["source_manifest_sha256"])
        receipt["state"] = "passed"
        success = True
    except BaseException as error:
        if process is not None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                receipt["exit_code"] = process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                receipt["termination_unconfirmed"] = True
        receipt.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
        if receipt["state"] not in ("outer_timeout",):
            receipt["state"] = "failed"
    finally:
        receipt["wall_seconds_before_archive"] = time.monotonic() - ENTERED
        receipt["process_termination_confirmed"] = process is not None and process.poll() is not None
        save(output / "EXECUTION.json", receipt)
        files = {str(p.relative_to(output)): pin(p.read_bytes())
                 for p in sorted(output.rglob("*")) if p.is_file()}
        save(output / "FILE_MANIFEST.json", {"files": files})
        archive = output.with_name(output.name + ".original.zip")
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as store:
            for path in sorted(output.rglob("*")):
                if path.is_file():
                    store.write(path, str(path.relative_to(output)))
        archive_pin = pin(archive.read_bytes())
        archive_ok = archive_pin["bytes"] <= 32 << 20
        transport = {"archive": archive.name, "identity": archive_pin,
                     "transport_cap_bytes": 32 << 20, "within_cap": archive_ok,
                     "complete_archive_retained_even_when_above_cap": True}
        save(output.with_name(output.name + ".TRANSPORT.json"), transport)
        print(json.dumps({"execution": receipt, "transport": transport}, sort_keys=True))
    return 0 if success and archive_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
