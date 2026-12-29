"""One bounded synthetic gate check; retain the first failure and never retry."""
import argparse
import hashlib
import importlib.util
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
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def limits():
    for name, bound in ((resource.RLIMIT_CPU, (2, 3)), (resource.RLIMIT_AS, (128 << 20,) * 2),
                        (resource.RLIMIT_FSIZE, (4 << 20,) * 2), (resource.RLIMIT_CORE, (0, 0)),
                        (resource.RLIMIT_NOFILE, (64, 64))):
        resource.setrlimit(name, bound)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here, output = Path(__file__).resolve().parent, args.output.resolve()
    if output == here or output.is_relative_to(here):
        raise ValueError("Output must be outside the source")
    output.mkdir()
    process = None
    passed = False
    receipt = {"source_commit": args.source_commit, "source_manifest_sha256": args.manifest_sha256,
               "child_started": False, "automatic_retries": 0, "passed": False,
               "legacy_10_plus_4_repeated": 0, "deadline_accounting_seconds": 5,
               "deadline_is_hard_real_time": False}
    try:
        if not sys.dont_write_bytecode or not sys.flags.isolated or not sys.flags.no_site:
            raise ValueError("The supervisor must use -I -S -B before any local module import")
        if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
            raise ValueError("Full publication commit required")
        raw = (here / "EXECUTOR_MANIFEST.json").read_bytes()
        if pin(raw)["sha256"] != args.manifest_sha256:
            raise ValueError("Manifest identity differs")
        members = json.loads(raw)["files"]
        if {str(p.relative_to(here)) for p in here.rglob("*") if p.is_file()} != set(members) | {"EXECUTOR_MANIFEST.json"}:
            raise ValueError("Source set differs")
        for name, identity in members.items():
            if Path(name).is_absolute() or ".." in Path(name).parts or (here / name).is_symlink():
                raise ValueError("Invalid source member")
            if pin((here / name).read_bytes()) != identity:
                raise ValueError("Source member differs")
        plan = json.loads((here / "LAUNCH_GATE_PLAN.json").read_bytes())
        executable = Path(sys.executable).resolve()
        env_observed = {"implementation": platform.python_implementation(), "version": platform.python_version(),
                        "executable": str(executable), "identity": pin(executable.read_bytes())}
        if env_observed != plan["python"] or plan["outer_deadline_accounting_seconds"] != 5:
            raise ValueError("Fixed environment or deadline differs")
        save(output / "INTENT.json", {"plan": plan, "environment": env_observed, "members": members})
        snapshot = output / "source"
        snapshot.mkdir()
        for name, identity in {**members, "EXECUTOR_MANIFEST.json": pin(raw)}.items():
            data = (here / name).read_bytes()
            if pin(data) != identity:
                raise ValueError("Source changed during snapshot")
            with (snapshot / name).open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        spec = importlib.util.spec_from_file_location("checked_retention_executor_v2", snapshot / "execute_once.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        argv = [str(executable), "-I", "-S", "-B", str(snapshot / "qualify_launch_gate.py"),
                "--manifest-sha256", args.manifest_sha256, "--output", str(output / "qualification")]
        env = dict(os.environ)
        env.update(PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                   MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
        save(output / "CHILD_INTENT.json", {"argv": argv, "new_process_group": True})
        with (output / "stdout.txt").open("xb") as stdout, (output / "stderr.txt").open("xb") as stderr:
            process = module.launch_before_deadline(
                ENTERED + 5.0, time.monotonic,
                lambda: subprocess.Popen(argv, cwd=output, env=env, stdout=stdout, stderr=stderr,
                                         start_new_session=True, preexec_fn=limits))
            receipt.update(child_started=True, pid=process.pid)
            remaining = ENTERED + 5.0 - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("No remaining child wait budget")
            receipt["exit_code"] = process.wait(timeout=remaining)
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
        result = json.loads((output / "qualification/RESULT.json").read_bytes())
        if receipt["exit_code"] != 0 or result.get("passed") is not True:
            raise RuntimeError("The first synthetic gate qualification failed")
        for name, identity in {**members, "EXECUTOR_MANIFEST.json": pin(raw)}.items():
            if pin((here / name).read_bytes()) != identity or pin((snapshot / name).read_bytes()) != identity:
                raise ValueError("Source changed during qualification")
        receipt["passed"] = passed = True
    except BaseException as error:
        receipt.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
        if process is not None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                receipt["exit_code"] = process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                receipt["termination_unconfirmed"] = True
    finally:
        receipt["wall_seconds_before_archive"] = time.monotonic() - ENTERED
        receipt["leader_termination_confirmed"] = process is not None and process.poll() is not None
        save(output / "EXECUTION.json", receipt)
        save(output / "FILE_MANIFEST.json", {"files": {
            str(p.relative_to(output)): pin(p.read_bytes()) for p in sorted(output.rglob("*")) if p.is_file()}})
        archive = output.with_name(output.name + ".original.zip")
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as store:
            for path in sorted(output.rglob("*")):
                if path.is_file():
                    store.write(path, str(path.relative_to(output)))
        archive_identity = pin(archive.read_bytes())
        transport_ok = archive_identity["bytes"] <= 32 << 20
        save(output.with_name(output.name + ".TRANSPORT.json"), {"archive": archive_identity,
             "within_32MiB_cap": transport_ok, "oversize_original_preserved": True})
    return 0 if passed and transport_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
