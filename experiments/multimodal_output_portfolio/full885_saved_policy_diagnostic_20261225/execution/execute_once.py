"""Actual fixed-role supervisor: one fresh child, no retry, complete prefixes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import sys
import time
import traceback
import zipfile

ENTERED, CPU_ENTERED = time.monotonic(), time.process_time()
ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser()
parser.add_argument("--role", choices=("qualify", "diagnose"), required=True)
parser.add_argument("--commit", required=True)
parser.add_argument("--executor-manifest", required=True)
parser.add_argument("--output", required=True)
parser.add_argument("--qualification-root")
parser.add_argument("--qualification-manifest")
args = parser.parse_args()
output = Path(args.output)
if output.exists() or output.is_symlink():
    raise SystemExit("Fresh output required; no automatic retry or output renaming")
output.mkdir(parents=True, exist_ok=False)
errors, child, summary, archive_info = [], None, None, None
child_status, child_code, out_stream, err_stream = "not_started", None, None, None
captured_job = os.environ.get("HEPTA_RUNTIME_JOB_ID")
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
def complete(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb", buffering=0) as stream:
        view = memoryview(raw)
        while view:
            count = stream.write(view)
            if type(count) is not int or not 0 < count <= len(view):
                raise OSError("Non-progressing or invalid complete write")
            view = view[count:]
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError("Exact output readback differs")
def save(name, value):
    complete(output / name, encode(value))
def fsha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while block := stream.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()
def attempt(name, function):
    try:
        return function()
    except BaseException as error:
        errors.append({"phase": name, "error": repr(error)})
        try:
            os.write(2, (name + ": " + repr(error) + "\n").encode())
        except BaseException:
            pass
def checked(root, name, item):
    path = root / name
    relative = Path(name)
    if (type(name) is not str or relative.is_absolute() or ".." in relative.parts
            or relative.as_posix() != name or path.is_symlink()
            or not path.resolve(strict=True).is_relative_to(root.resolve(strict=True))):
        raise ValueError("Unsafe frozen source member")
    raw = path.read_bytes()
    if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
        raise ValueError("Frozen member identity differs: " + name)
    return raw
plan, deadline = None, None
try:
    save("REQUEST.json", dict(vars(args), captured_runtime_job=captured_job))
    if re.fullmatch("[0-9a-f]{40}", args.commit) is None or re.fullmatch("[0-9a-f]{64}", args.executor_manifest) is None:
        raise ValueError("Actual publication and executor identities are required")
    executor_raw = (ROOT / "execution" / "EXECUTOR_MANIFEST.json").read_bytes()
    if sha(executor_raw) != args.executor_manifest:
        raise ValueError("Actual executor manifest differs")
    executor = json.loads(executor_raw)
    for name, item in executor["files"].items():
        checked(ROOT / "execution", name, item)
    plan = json.loads((ROOT / "execution" / "PLAN_FIXED.json").read_bytes())
    if str(output) != plan["outputs"][args.role]:
        raise ValueError("Use the one fixed fresh output for this role")
    profile = plan["roles"][args.role]
    deadline = ENTERED + profile["outer_seconds"]
    source_raw = (ROOT / "SOURCE_MANIFEST.json").read_bytes()
    if sha(source_raw) != plan["source_manifest_sha256"]:
        raise ValueError("Science manifest differs before imports")
    source_manifest = json.loads(source_raw)
    source_files = {name: checked(ROOT, name, item) for name, item in source_manifest["files"].items()}
    expected_files = set(source_files) | {"SOURCE_MANIFEST.json", "execution/EXECUTOR_MANIFEST.json"}
    expected_files |= {"execution/" + name for name in executor["files"]}
    actual_files = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file()}
    if any(p.is_symlink() for p in ROOT.rglob("*")) or actual_files != expected_files:
        raise ValueError("Unexpected file in complete frozen source")
    if shutil.disk_usage(output).free < 1 << 30:
        raise ValueError("One GiB free space is required before the fixed role")
    snapshot = output / "source_snapshot"
    for name, raw in source_files.items():
        complete(snapshot / name, raw)
    complete(snapshot / "SOURCE_MANIFEST.json", source_raw)
    for name, item in executor["files"].items():
        complete(snapshot / "execution" / name, checked(ROOT / "execution", name, item))
    complete(snapshot / "execution" / "EXECUTOR_MANIFEST.json", executor_raw)
    sys.path.insert(0, str(snapshot))
    from sp_environment import identity as environment_identity
    from sp_io import copy_file, manifest
    from sp_admission import copy_saved_inputs
    from sp_success import verify_inner, verify_outer
    environment = environment_identity()
    numerical_environment = {k: v for k, v in environment.items() if k != "runtime_job"}
    identity = {"role": args.role, "commit": args.commit, "executor_manifest_sha256": args.executor_manifest,
                "source_manifest_sha256": plan["source_manifest_sha256"]}
    save("ADMISSION.json", dict(identity, environment=environment, captured_runtime_job=captured_job,
        deadline_accounting_seconds=profile["outer_seconds"],
        hard_realtime_parent_IO_guarantee=False, qualification_root=args.qualification_root))
    qualification_snapshot = None
    if args.role == "diagnose":
        if args.qualification_root != plan["outputs"]["qualify"] or not args.qualification_manifest:
            raise ValueError("The one fixed successful qualification must be bound")
        qualification = Path(args.qualification_root)
        checked_qualification = verify_outer(qualification, "qualify", identity, args.qualification_manifest)
        old_environment = checked_qualification["admission"]["environment"]
        if {k: v for k, v in old_environment.items() if k != "runtime_job"} != numerical_environment:
            raise ValueError("The successful qualification environment differs")
        qualification_snapshot = output / "qualification_snapshot"
        for name, item in checked_qualification["outer_manifest"]["files"].items():
            copy_file(qualification / name, qualification_snapshot / name, item)
        for old, new in ((qualification / "FILE_MANIFEST.json", qualification_snapshot / "FILE_MANIFEST.json"),
                         (qualification.with_name(qualification.name + ".RECEIPT.json"),
                          qualification_snapshot.with_name(qualification_snapshot.name + ".RECEIPT.json")),
                         (qualification.with_name(qualification.name + ".original.zip"),
                          qualification_snapshot.with_name(qualification_snapshot.name + ".original.zip"))):
            copy_file(old, new, {"bytes": old.stat().st_size, "sha256": fsha(old)})
        binding = json.loads((snapshot / "INPUT_BINDING.json").read_bytes())
        save("SAVED_INPUT_ADMISSION.json", copy_saved_inputs(binding, output / "inputs"))
        save("QUALIFICATION_BINDING.json", {"root": str(qualification),
            "manifest_sha256": args.qualification_manifest, "receipt": checked_qualification["receipt"],
            "actual_exit0_authority": "root must have observed the original normal h terminal before this request"})
    elif args.qualification_root is not None or args.qualification_manifest is not None:
        raise ValueError("Pure qualification has no original input or prior-qualification argument")
    child_request = dict(identity, numerical_environment=numerical_environment,
        science_output=str(output / "science"), input_snapshot=str(output / "inputs"),
        qualification_snapshot=None if qualification_snapshot is None else str(qualification_snapshot),
        qualification_manifest_sha256=args.qualification_manifest,
        absolute_work_deadline=deadline - 15)
    save("CHILD_REQUEST.json", child_request)
    command = [sys.executable, "-I", "-B", str(snapshot / "run_diagnostic.py"),
               "--request", str(output / "CHILD_REQUEST.json")]
    save("CHILD_INTENT.json", {"argv": command, "new_process_group": True, "retry": 0,
                              "captured_runtime_job": captured_job})
    out_stream = (output / "child.stdout").open("xb", buffering=0)
    err_stream = (output / "child.stderr").open("xb", buffering=0)
    # Recompute after all preceding writes; parent IO is not an asynchronous hard deadline.
    remaining = min(profile["child_seconds"], deadline - time.monotonic() - 15)
    if remaining <= 0:
        raise TimeoutError("No child starts after the fixed admission/wait budget")
    child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out_stream, stderr=err_stream,
                             cwd=str(snapshot), start_new_session=True)
    child_status = "running"
    try:
        child_code = child.wait(timeout=remaining)
        child_status = "exited"
    except subprocess.TimeoutExpired:
        child_status = "timeout"
        os.killpg(child.pid, signal.SIGKILL)
        child_code = child.wait(timeout=5)
        raise TimeoutError("The single child exceeded its bounded wait")
    if child_code != 0:
        raise RuntimeError("The original child returned failure")
    checked_science = verify_inner(output / "science", args.role, identity)
    summary = checked_science["result"]
except BaseException as error:
    errors.append({"phase": "execute", "error": repr(error), "traceback": traceback.format_exc()})
    attempt("failure_retention", lambda: save("FAILURE.json", errors[-1]))
finally:
    if child is not None and child.poll() is None:
        attempt("kill_unresolved_child", lambda: os.killpg(child.pid, signal.SIGKILL))
        attempt("reap_unresolved_child", lambda: child.wait(timeout=5))
        child_status, child_code = "terminated_after_failure", child.returncode
    for name, stream in (("stdout", out_stream), ("stderr", err_stream)):
        if stream is not None:
            attempt(name + "_fsync", lambda stream=stream: os.fsync(stream.fileno()))
            attempt(name + "_close", stream.close)
    if os.environ.get("HEPTA_RUNTIME_JOB_ID") != captured_job:
        errors.append({"phase": "owner", "error": "Original runtime identity changed"})
    execution = {"child_status": child_status, "child_exit_code": child_code,
        "captured_runtime_job": captured_job, "current_runtime_job": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        "wall_seconds_before_finalization": time.monotonic() - ENTERED,
        "process_cpu_seconds": time.process_time() - CPU_ENTERED,
        "children_rusage": list(resource.getrusage(resource.RUSAGE_CHILDREN)),
        "errors_before_finalization": list(errors), "retry": 0}
    attempt("execution_retention", lambda: save("EXECUTION.json", execution))
    def inventory():
        result = {}
        for path in sorted(output.rglob("*")):
            if path.is_symlink():
                raise ValueError("Symlink in output")
            if path.is_file():
                result[path.relative_to(output).as_posix()] = {"bytes": path.stat().st_size, "sha256": fsha(path)}
        return result
    attempt("manifest_retention", lambda: save("FILE_MANIFEST.json", {"files": inventory(), "errors": list(errors)}))
    archive = output.with_name(output.name + ".original.zip")
    def preserve():
        with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as bundle:
            for path in sorted(output.rglob("*")):
                if path.is_symlink():
                    raise ValueError("Symlink in retained prefix")
                if path.is_file():
                    bundle.write(path, path.relative_to(output).as_posix())
        with zipfile.ZipFile(archive) as bundle:
            if bundle.testzip() is not None:
                raise ValueError("Complete archive CRC check failed")
        return {"bytes": archive.stat().st_size, "sha256": fsha(archive), "path": str(archive)}
    archive_info = attempt("archive_retention", preserve)
    if archive_info is not None and plan is not None:
        if archive_info["bytes"] > plan["roles"][args.role]["archive_bytes"]:
            errors.append({"phase": "archive_cap", "error": "Complete archive retained above the fixed admission cap"})
    passed = summary is not None and child_status == "exited" and child_code == 0 and not errors
    receipt = {"passed": passed, "role": args.role, "errors": list(errors), "archive": archive_info,
               "child_status": child_status, "child_exit_code": child_code, "output": str(output)}
    attempt("receipt_retention", lambda: complete(output.with_name(output.name + ".RECEIPT.json"), encode(receipt)))
    try:
        print(json.dumps({"passed": passed and not errors, "errors": errors, "archive": archive_info,
                          "child_status": child_status, "child_exit_code": child_code}), flush=True)
    except BaseException:
        pass
raise SystemExit(0 if summary is not None and child_status == "exited" and child_code == 0 and not errors else 1)
