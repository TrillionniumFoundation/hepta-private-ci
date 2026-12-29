"""Actual create-only process-group supervisor; no retry and no scientific import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
import time
import traceback
import zipfile

ENTRY = time.monotonic()


def sha(data): return hashlib.sha256(data).hexdigest()


def write(path, value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2, allow_nan=False).encode("ascii")+b"\n"
    with path.open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    if path.read_bytes() != data:
        raise OSError("Supervisor evidence readback differs")


def verify(root, name, expected):
    raw = (root/name).read_bytes()
    if sha(raw) != expected:
        raise ValueError("Manifest differs from its expected immutable digest: "+name)
    manifest = json.loads(raw)
    for relative, metadata in manifest["files"].items():
        path = root/relative
        if not path.resolve().is_relative_to(root) or path.is_symlink():
            raise ValueError("Source member escapes its expected closure")
        data = path.read_bytes()
        if len(data) != metadata["bytes"] or sha(data) != metadata["sha256"]:
            raise ValueError("Source member differs: "+relative)
    return manifest


def snapshot(root, manifest, manifest_name, destination):
    destination.mkdir()
    for name in [*manifest["files"], manifest_name]:
        path = destination/name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = (root/name).read_bytes()
        with path.open("xb") as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        if path.read_bytes() != data:
            raise OSError("Snapshot differs from admitted source")


def stop_group(child, signals):
    if child.poll() is not None:
        return
    for sig, grace in ((signal.SIGTERM, 2), (signal.SIGKILL, 2)):
        try:
            os.killpg(child.pid, sig)
            signals.append({"signal": sig.name, "monotonic_ns": time.monotonic_ns()})
        except ProcessLookupError:
            pass
        try:
            child.wait(timeout=grace)
            return
        except subprocess.TimeoutExpired:
            continue
    raise RuntimeError("The original process group has no confirmed termination")


def archive(output, cap):
    members = {}
    for path in sorted(output.rglob("*")):
        if path.is_symlink():
            raise ValueError("Output prefix unexpectedly contains a symlink")
        if path.is_file():
            data = path.read_bytes()
            members[path.relative_to(output).as_posix()] = {"bytes": len(data), "sha256": sha(data)}
    write(output/"FILES_MANIFEST.json", {"files": members, "members": len(members)})
    target = output.with_name(output.name+".original.zip")
    with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
        for path in sorted(output.rglob("*")):
            if path.is_file():
                bundle.write(path, path.relative_to(output).as_posix())
    with zipfile.ZipFile(target, "r") as bundle:
        if bundle.testzip() is not None:
            raise OSError("Original ZIP CRC readback failed")
        for name, metadata in members.items():
            raw = bundle.read(name)
            if len(raw) != metadata["bytes"] or sha(raw) != metadata["sha256"]:
                raise OSError("Original ZIP member readback differs")
    raw = target.read_bytes()
    return {"archive": str(target), "bytes": len(raw), "sha256": sha(raw),
            "payload_members": len(members), "zip_members": len(members)+1,
            "transport_cap_bytes": cap, "transport_passed": len(raw) <= cap,
            "whole_zip_crc_and_payload_sha_readback": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--expected-executor-manifest", required=True)
    args = parser.parse_args()
    if re.fullmatch(r"[0-9a-f]{40}", args.published_commit) is None or re.fullmatch(r"[0-9a-f]{64}", args.expected_executor_manifest) is None:
        raise ValueError("Actual complete publication and executor digests are required")
    source, output = Path(args.source).resolve(), Path(args.output).resolve()
    if output.exists() or output.is_relative_to(source) or output.with_name(output.name+".original.zip").exists():
        raise ValueError("Output and original archive must be new and outside source")
    output.mkdir(parents=True)
    child, passed, termination, timed_out, signals, failure = None, False, True, False, [], None
    cap = 32*1024*1024
    try:
        executor = Path(__file__).resolve().parent
        executor_manifest = verify(executor, "EXECUTOR_MANIFEST.json", args.expected_executor_manifest)
        plan = json.loads((executor/"PLAN_FIXED.json").read_text())
        executable = Path(plan["python"]).resolve()
        if Path(sys.executable).resolve() != executable or platform.python_version() != plan["python_version"] or platform.node() != plan["host_name"]:
            raise ValueError("The actual supervisor executable/version differs")
        if sha(executable.read_bytes()) != plan["python_sha256"]:
            raise ValueError("The actual supervisor executable bytes differ")
        if shutil.disk_usage(output).free < plan["minimum_free_bytes"]:
            raise RuntimeError("Insufficient observed free space before source snapshot")
        science = verify(source, "SOURCE_MANIFEST.json", plan["source_manifest_sha256"])
        snapshot(source, science, "SOURCE_MANIFEST.json", output/"source")
        snapshot(executor, executor_manifest, "EXECUTOR_MANIFEST.json", output/"executor")
        write(output/"ADMISSION.json", {"published_commit": args.published_commit,
            "science_manifest_sha256": plan["source_manifest_sha256"],
            "executor_manifest_sha256": args.expected_executor_manifest,
            "source_members": len(science["files"]), "python": str(executable),
            "python_sha256": plan["python_sha256"], "python_version": platform.python_version(),
            "host": platform.node(), "profile": "hepta-runtime-rog-standard-library-single-process-v1",
            "cloud_execution": False, "new_model_or_data_access": 0})
        command = [str(executable), "-B", str(output/"source/run_qualification.py"),
            "--expected-manifest", plan["source_manifest_sha256"],
            "--published-commit", args.published_commit, "--output", str(output/"work")]
        env = dict(os.environ)
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                     "NUMEXPR_NUM_THREADS", "PYTHONDONTWRITEBYTECODE"):
            env[name] = "1"
        env.update(PYTHONHASHSEED="0", PYTHONUNBUFFERED="1", PYTHONPATH="")
        write(output/"CHILD_INTENT.json", {"argv": command, "maximum_children": 1,
            "automatic_retries": 0, "outer_accounting_seconds": 120, "child_wait_seconds": 110})
        with (output/"stdout.raw").open("xb") as stdout, (output/"stderr.raw").open("xb") as stderr:
            # This check is deliberately after all intent and stream I/O, immediately before launch.
            if time.monotonic() >= ENTRY+120:
                raise TimeoutError("Outer accounting deadline reached before any child launch")
            child = subprocess.Popen(command, cwd=output/"source", env=env,
                stdout=stdout, stderr=stderr, start_new_session=True)
            started = time.monotonic()
            termination = False
            write(output/"CHILD_STARTED.json", {"pid": child.pid, "monotonic_ns": time.monotonic_ns(),
                "source_admitted_before_launch": True})
            try:
                remaining = min(ENTRY+120, started+110)-time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, 0)
                child.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                timed_out = True
                stop_group(child, signals)
            termination = child.poll() is not None
            stdout.flush(); stderr.flush(); os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
        if child.returncode == 0 and not timed_out:
            result = json.loads((output/"work/RESULT.json").read_text())
            passed = result["status"] == "passed" and result["source_manifest_sha256"] == plan["source_manifest_sha256"]
        cap = plan["transport_cap_bytes"]
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        if child is not None and child.poll() is None:
            try:
                stop_group(child, signals)
            except BaseException:
                failure["termination_failure"] = traceback.format_exc()
        termination = child is None or child.poll() is not None
        traceback.print_exc()
    write(output/"EXECUTION.json", {"child_started": child is not None,
        "child_exit_code": None if child is None else child.returncode,
        "scientific_passed": passed, "timed_out": timed_out, "termination_confirmed": termination,
        "signals": signals, "failure": failure, "automatic_retries": 0,
        "accounting_elapsed_ns_before_archive": int((time.monotonic()-ENTRY)*1_000_000_000),
        "deadline_scope": "launch admission and wait; termination grace, archive and parent I/O are additional"})
    receipt = archive(output, cap)
    receipt.update(scientific_passed=passed, termination_confirmed=termination,
        overall_passed=passed and termination and receipt["transport_passed"],
        total_elapsed_ns=int((time.monotonic()-ENTRY)*1_000_000_000))
    write(output.with_name(output.name+".archive_receipt.json"), receipt)
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt["overall_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
