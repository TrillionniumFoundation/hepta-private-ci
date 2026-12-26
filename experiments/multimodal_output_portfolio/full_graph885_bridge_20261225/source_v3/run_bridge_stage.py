"""Two separately authorized roles; this child preserves its own terminal prefix."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def bootstrap_encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def bootstrap_write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb", buffering=0) as stream:
        view = memoryview(raw)
        while view:
            count = stream.write(view)
            if not count:
                raise OSError("Non-progressing child bootstrap write")
            view = view[count:]
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError("Child bootstrap readback differs")

def main():
    entered = time.monotonic()
    p = argparse.ArgumentParser()
    for name in ("role", "closure-parent", "output", "environment-lock", "source-manifest",
                 "environment-sha256", "executor-manifest", "commit"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--qualification-root")
    p.add_argument("--qualification-manifest")
    args = p.parse_args()
    if args.role not in ("qualify", "train"):
        raise ValueError("Explicit separately authorized role required")
    output = Path(args.output)
    if output.exists():
        raise ValueError("Create-only scientific output; no automatic retry")
    source = Path(__file__).resolve().parent
    errors, result, failure = [], None, None
    captured = os.environ.get("HEPTA_RUNTIME_JOB_ID")
    write, encode, manifest = bootstrap_write, bootstrap_encode, None
    try:
        source_raw = (source / "SOURCE_MANIFEST.json").read_bytes()
        if sha(source_raw) != args.source_manifest:
            raise ValueError("Actual child source differs")
        members = json.loads(source_raw)["files"]
        helper = source / "fg_stage_io.py"
        helper_raw = helper.read_bytes()
        if (helper.is_symlink() or helper.resolve().parent != source
                or sha(helper_raw) != members["fg_stage_io.py"]["sha256"]
                or len(helper_raw) != members["fg_stage_io.py"]["bytes"]):
            raise ValueError("Child standard-library helper differs before import")
        sys.path.insert(0, str(source))
        from fg_stage_io import check_members, encode, file_sha, manifest, write
        check_members(source, members)
        raw_lock = Path(args.environment_lock).read_bytes()
        if sha(raw_lock) != args.environment_sha256:
            raise ValueError("Environment lock differs")
        lock = json.loads(raw_lock)
        actual = {"python_version": sys.version, "implementation": platform.python_implementation(),
                  "numpy": importlib.metadata.version("numpy")}
        if (any(actual[k] != lock[k] for k in actual) or lock["python_executable"] != sys.executable
                or file_sha(sys.executable) != lock["python_executable_sha256"]):
            raise ValueError("Actual environment metadata differs before numerical import")
        names = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
        if any(os.environ.get(name) != "1" for name in names):
            raise ValueError("Four one-thread variables required before numerical import")
        cpu = (85, 90) if args.role == "qualify" else (550, 560)
        requested = {resource.RLIMIT_CPU: cpu, resource.RLIMIT_AS: (3 << 30, 3 << 30),
                     resource.RLIMIT_FSIZE: (64 << 20, 64 << 20), resource.RLIMIT_NOFILE: (64, 64)}
        limits = {str(k): list(resource.getrlimit(k)) for k in requested}
        admission = {"role": args.role, "source_manifest_sha256": args.source_manifest,
            "environment_sha256": args.environment_sha256, "environment": actual,
            "requested_limits": {str(k): list(v) for k, v in requested.items()},
            "actual_limits": limits, "affinity": sorted(os.sched_getaffinity(0)),
            "runtime_job": captured, "entry_to_admission_seconds": time.monotonic() - entered}
        write(output.parent / "CHILD_ADMISSION.json", encode(admission))
        if (any(resource.getrlimit(k) != value for k, value in requested.items())
                or len(os.sched_getaffinity(0)) != 1):
            raise ValueError("Actual child limits differ")
        prior_summary = None
        if args.role == "train":
            from fg_success_gate import verify_inner
            expected = {"qualification_manifest_sha256": args.qualification_manifest,
                "source_manifest_sha256": args.source_manifest, "environment_sha256": args.environment_sha256,
                "executor_manifest_sha256": args.executor_manifest, "commit": args.commit}
            _, prior_summary = verify_inner(Path(args.qualification_root), expected)
        elif args.qualification_root is not None or args.qualification_manifest is not None:
            raise ValueError("Qualification cannot consume old scientific outputs")
        if args.role == "qualify":
            from fg_retention_cases import qualify as qualify_retention
            retention = qualify_retention(output.parent / "retention_qualification")
            write(output.parent / "RETENTION_QUALIFICATION.json", encode(retention))
        from fg_dependencies import load
        reference, external = load(args.closure_parent)
        if args.role == "qualify":
            from fg_qualification import qualify
            result = qualify(reference, external, output)
        else:
            from fg_scientific_stage import run
            result = run(reference, external, output,
                         Path(args.qualification_root) / "science", prior_summary["baseline_ce"])
        write(output / "RESULT.json", encode(result))
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        print(failure["traceback"], file=sys.stderr, flush=True)
        try:
            write(output / "FAILURE.json", encode(failure))
        except BaseException as nested:
            errors.append({"stage": "failure_retention", "error": repr(nested)})
    finally:
        if os.environ.get("HEPTA_RUNTIME_JOB_ID") != captured:
            errors.append({"stage": "job_identity", "error": "Runtime job identity changed"})
        try:
            paths = sorted((output / "events").glob("*.json"))
            last_raw = paths[-1].read_bytes() if paths else b""
            last = json.loads(last_raw) if paths else None
            expected_tag = "qualification_passed" if args.role == "qualify" else "scientific_stage_passed"
            complete = failure is None and result is not None and result.get("passed") is True
            if complete and (last is None or last["tag"] != expected_tag):
                raise ValueError("Successful science requires its terminal journal event")
            write(output / "JOURNAL_CLOSE.json", encode({"complete": complete,
                "source_manifest_sha256": args.source_manifest, "role": args.role,
                "event_files": len(paths), "last_event": paths[-1].name if paths else None,
                "last_event_sha256": sha(last_raw) if paths else None,
                "last_tag": last["tag"] if last else None}))
        except BaseException as nested:
            errors.append({"stage": "journal_close", "error": repr(nested)})
        try:
            write(output / "PROCESS.json", encode({"role": args.role,
                "source_manifest_sha256": args.source_manifest, "environment_sha256": args.environment_sha256,
                "status": "PASSED" if failure is None and result is not None and not errors else "FAILED",
                "error": failure, "finalization_errors": list(errors),
                "runtime_job": captured, "usage": list(resource.getrusage(resource.RUSAGE_SELF)),
                "wall_before_manifest_seconds": time.monotonic() - entered}))
        except BaseException as nested:
            errors.append({"stage": "process_receipt", "error": repr(nested)})
        try:
            members = manifest(output) if manifest is not None else {
                p.relative_to(output).as_posix(): {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                for p in output.rglob("*") if p.is_file() and not p.is_symlink()}
            write(output / "FILE_MANIFEST.json", encode({"files": members, "finalization_errors": list(errors)}))
        except BaseException as nested:
            errors.append({"stage": "science_manifest", "error": repr(nested)})
        if errors:
            print(json.dumps({"finalization_errors": errors}), file=sys.stderr, flush=True)
    return 0 if failure is None and result is not None and result.get("passed") is True and not errors else 1

if __name__ == "__main__":
    raise SystemExit(main())
