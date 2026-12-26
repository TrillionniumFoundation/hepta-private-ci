"""Actual one-shot role supervisor; retained qualification precedes training."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import time
import traceback
import zipfile

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def bootstrap_write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb", buffering=0) as stream:
        view = memoryview(raw)
        while view:
            n = stream.write(view)
            if not n:
                raise OSError("Non-progressing bootstrap write")
            view = view[n:]
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError("Bootstrap readback differs")

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def limits(cpu):
    resource.setrlimit(resource.RLIMIT_CPU, tuple(cpu))
    resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})

def main():
    start = time.monotonic()
    parser = argparse.ArgumentParser()
    for name in ("role", "source", "source-manifest", "executor-manifest", "environment-lock",
                 "environment-sha256", "closure-parent", "commit", "output"):
        parser.add_argument("--" + name, required=True)
    for name in ("qualification-root", "qualification-manifest", "qualification-receipt",
                 "qualification-receipt-sha256", "qualification-archive"):
        parser.add_argument("--" + name)
    args = parser.parse_args()
    if args.role not in ("qualify", "train"):
        raise ValueError("Unknown role")
    role = {"qualify": {"cpu": (85, 90), "wait": 90, "entry": 120,
                       "archive_cap": 1 << 30, "free": 3 << 30},
            "train": {"cpu": (550, 560), "wait": 600, "entry": 660,
                      "archive_cap": 4 << 30, "free": 8 << 30}}[args.role]
    root = Path(args.output).absolute()
    source = Path(args.source).resolve(strict=True)
    closure = Path(args.closure_parent).resolve(strict=True)
    proposed = root.parent.resolve(strict=True) / root.name
    for existing in (source, closure, *([Path(args.qualification_root).resolve(strict=True)]
                                        if args.qualification_root else [])):
        if proposed == existing or proposed.is_relative_to(existing) or existing.is_relative_to(proposed):
            raise ValueError("Fresh output must not mutate or contain an input tree")
    root.mkdir(exist_ok=False)
    errors, process, status, code = [], None, "not_started", None
    captured = os.environ.get("HEPTA_RUNTIME_JOB_ID")
    write, encode, manifest, file_sha = bootstrap_write, encoded, None, None
    try:
        # Bind all executor helpers before importing any candidate module.
        ex_raw = (source / "execution" / "EXECUTOR_MANIFEST.json").read_bytes()
        if sha(ex_raw) != args.executor_manifest:
            raise ValueError("Executor manifest differs")
        ex = json.loads(ex_raw)
        for name, item in ex["files"].items():
            relative = Path(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Unsafe executor member")
            path = source / relative
            raw = path.read_bytes()
            if (path.is_symlink() or not path.resolve().is_relative_to(source)
                    or sha(raw) != item["sha256"] or len(raw) != item["bytes"]):
                raise ValueError("Executor helper identity differs")
        if (Path(__file__).resolve() != source / "execution/execute_stage.py"
                or sha(Path(__file__).read_bytes()) != ex["files"]["execution/execute_stage.py"]["sha256"]):
            raise ValueError("Actual running supervisor differs")
        sys.path.insert(0, str(source))
        from fg_stage_io import write, encode, manifest, file_sha, check_members, copy_file
        from fg_success_gate import verify_inner, verify_outer
        source_raw = (source / "SOURCE_MANIFEST.json").read_bytes()
        if sha(source_raw) != args.source_manifest:
            raise ValueError("Science manifest differs")
        sm = json.loads(source_raw)
        check_members(source, sm["files"])
        if shutil.disk_usage(root).free < role["free"]:
            raise ValueError("Fixed complete-original storage admission failed")
        for name, item in sm["files"].items():
            copy_file(source / name, root / "source_snapshot" / name, item)
        write(root / "source_snapshot" / "SOURCE_MANIFEST.json", source_raw)
        binding = json.loads((source / "UPSTREAM_BINDING.json").read_bytes())
        for item in binding["closure_members"]:
            name = item["closure_path"]
            check_members(closure, {name: item})
            copy_file(closure / name, root / "source_snapshot" / "closure" / name, item)
        lock_raw = Path(args.environment_lock).read_bytes()
        if sha(lock_raw) != args.environment_sha256:
            raise ValueError("Environment lock differs")
        plan = json.loads((source / "execution" / "PLAN_FIXED.json").read_bytes())
        if args.environment_sha256 != plan["environment_lock_sha256"]:
            raise ValueError("A different observed environment requires a new source plan")
        lock = json.loads(lock_raw)
        if (lock["python_executable"] != sys.executable
                or file_sha(sys.executable) != lock["python_executable_sha256"]
                or lock["python_version"] != sys.version):
            raise ValueError("Actual interpreter differs")
        write(root / "ENVIRONMENT_LOCK.json", lock_raw)
        prior_args = (args.qualification_root, args.qualification_manifest,
                      args.qualification_receipt, args.qualification_receipt_sha256, args.qualification_archive)
        expected = None
        if args.role == "train":
            if any(value is None for value in prior_args):
                raise ValueError("Complete root-authorized qualification references required")
            expected = {"qualification_manifest_sha256": args.qualification_manifest,
                "source_manifest_sha256": args.source_manifest, "executor_manifest_sha256": args.executor_manifest,
                "environment_sha256": args.environment_sha256, "commit": args.commit}
            prior = Path(args.qualification_root).resolve(strict=True)
            prior_mf, prior_summary = verify_outer(prior, expected, args.qualification_receipt,
                args.qualification_receipt_sha256, args.qualification_archive)
            if sum(item["bytes"] for item in prior_mf["files"].values()) > (1 << 30) + (16 << 20):
                raise ValueError("Qualification snapshot bound exceeded")
            for name, item in prior_mf["files"].items():
                copy_file(prior / name, root / "qualification_snapshot" / name, item)
            copy_file(prior / "FILE_MANIFEST.json", root / "qualification_snapshot" / "FILE_MANIFEST.json",
                {"bytes": (prior / "FILE_MANIFEST.json").stat().st_size,
                 "sha256": args.qualification_manifest})
            verify_inner(root / "qualification_snapshot", expected)
            write(root / "QUALIFICATION_AUTHORIZED_RECEIPT.json", Path(args.qualification_receipt).read_bytes())
            write(root / "QUALIFICATION_BINDING.json", encode(expected))
        elif any(value is not None for value in prior_args):
            raise ValueError("Qualification cannot consume old result inputs")
        write(root / "ADMISSION.json", encode({"role": args.role, "commit": args.commit,
            "source_manifest_sha256": args.source_manifest, "executor_manifest_sha256": args.executor_manifest,
            "environment_sha256": args.environment_sha256, "captured_runtime_job": captured,
            "actual_outer_status_authority": "root must directly observe the original normal h job",
            "prior_qualification": expected, "resources": role}))
        environment = dict(os.environ)
        environment.update({name: "1" for name in
            ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")})
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        argv = [sys.executable, "-I", "-B", str(root / "source_snapshot" / "run_bridge_stage.py"),
            "--role", args.role, "--closure-parent", str(root / "source_snapshot" / "closure"),
            "--output", str(root / "science"), "--environment-lock", str(root / "ENVIRONMENT_LOCK.json"),
            "--source-manifest", args.source_manifest, "--environment-sha256", args.environment_sha256,
            "--executor-manifest", args.executor_manifest, "--commit", args.commit]
        if args.role == "train":
            argv += ["--qualification-root", str(root / "qualification_snapshot"),
                     "--qualification-manifest", args.qualification_manifest]
        with (root / "stdout.original").open("xb") as stdout, (root / "stderr.original").open("xb") as stderr:
            write(root / "CHILD_INTENT.json", encode({"argv": argv, "role": args.role,
                "requested_cpu_limits": list(role["cpu"]), "child_wait_seconds": role["wait"],
                "entry_accounting_seconds": role["entry"], "parent_io_not_hard_realtime": True,
                "captured_runtime_job": captured}))
            if role["entry"] - (time.monotonic() - start) <= 0:
                raise TimeoutError("Entry deadline expired after I/O; no new child")
            process = subprocess.Popen(argv, stdout=stdout, stderr=stderr, env=environment,
                start_new_session=True, preexec_fn=lambda: limits(role["cpu"]))
            status = "running"
            try:
                code = process.wait(timeout=min(role["wait"],
                    max(.001, role["entry"] - (time.monotonic() - start))))
                status = "exited"
            except subprocess.TimeoutExpired:
                status = "timeout"
                os.killpg(process.pid, signal.SIGKILL)
                code = process.wait()
            stdout.flush(); os.fsync(stdout.fileno())
            stderr.flush(); os.fsync(stderr.fileno())
        if status != "exited" or code != 0:
            raise RuntimeError("The unique child failed or timed out")
        child_process = json.loads((root / "science" / "PROCESS.json").read_bytes())
        inner_mf = json.loads((root / "science" / "FILE_MANIFEST.json").read_bytes())
        summary = json.loads((root / "science" / "RESULT.json").read_bytes())
        if (child_process["status"] != "PASSED" or child_process["error"] is not None
                or child_process["finalization_errors"] or inner_mf["finalization_errors"]
                or summary["passed"] is not True):
            raise ValueError("Child terminal material did not pass")
        check_members(root / "science", inner_mf["files"])
    except BaseException as error:
        errors.append({"phase": "execution", "error": repr(error), "traceback": traceback.format_exc()})
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
                code = process.wait()
            except BaseException as error:
                errors.append({"phase": "terminate", "error": repr(error)})
        if os.environ.get("HEPTA_RUNTIME_JOB_ID") != captured:
            errors.append({"phase": "owner", "error": "Runtime job identity changed"})
        try:
            write(root / "EXECUTION.json", encode({"child_status": status, "child_exit_code": code,
                "errors_before_finalization": list(errors), "role": args.role,
                "wall_seconds": time.monotonic() - start, "captured_runtime_job": captured,
                "current_runtime_job": os.environ.get("HEPTA_RUNTIME_JOB_ID")}))
        except BaseException as error:
            errors.append({"phase": "execution_receipt", "error": repr(error)})
        try:
            if manifest is None:
                members = {p.relative_to(root).as_posix(): {"bytes": p.stat().st_size,
                    "sha256": sha(p.read_bytes())} for p in root.rglob("*") if p.is_file() and not p.is_symlink()}
            else:
                members = manifest(root)
            write(root / "FILE_MANIFEST.json", encode({"files": members, "errors": list(errors)}))
        except BaseException as error:
            errors.append({"phase": "outer_manifest", "error": repr(error)})
        archive = root.with_name(root.name + ".original.zip")
        archive_info = None
        try:
            with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as bundle:
                for path in sorted(root.rglob("*")):
                    if path.is_symlink():
                        raise ValueError("Symlink in archive input")
                    if path.is_file():
                        bundle.write(path, path.relative_to(root).as_posix())
            if archive.stat().st_size > role["archive_cap"]:
                raise ValueError("Full archive cap exceeded; retain the original without shrinking")
            with zipfile.ZipFile(archive) as bundle:
                if bundle.testzip() is not None:
                    raise ValueError("Archive CRC failure")
            archive_info = {"path": str(archive), "bytes": archive.stat().st_size,
                "sha256": file_sha(archive) if file_sha else sha(archive.read_bytes())}
        except BaseException as error:
            errors.append({"phase": "archive", "error": repr(error)})
        try:
            write(root.with_name(root.name + ".RECEIPT.json"), encode({
                "passed": not errors and status == "exited" and code == 0, "role": args.role,
                "errors": errors, "archive": archive_info, "child_status": status, "child_exit_code": code}))
        except BaseException as error:
            errors.append({"phase": "final_receipt", "error": repr(error)})
        if errors:
            print(json.dumps({"errors": errors}), file=sys.stderr, flush=True)
    return 0 if not errors and status == "exited" and code == 0 else 1

if __name__ == "__main__":
    raise SystemExit(main())
