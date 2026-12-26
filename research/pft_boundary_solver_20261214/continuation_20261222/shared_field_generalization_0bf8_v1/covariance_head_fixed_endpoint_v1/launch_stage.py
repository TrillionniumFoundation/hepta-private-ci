"""Bounded stdlib supervisor; stage outputs and failures are never overwritten."""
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

def sha(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            value.update(block)
    return value.hexdigest()

def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())

def main():
    started, wrapper_cpu = time.monotonic(), time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["construct", "evaluate"], required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--construction-dir")
    parser.add_argument("--binding")
    parser.add_argument("--binding-sha256")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    if sha(root / "PROTOCOL.json") != args.protocol_sha256:
        raise ValueError("supervisor protocol SHA mismatch")
    if re.fullmatch(r"[0-9a-f]{40}", args.source_commit) is None:
        raise ValueError("source frozen commit required")
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    for name, expected in protocol["source_sha256"].items():
        if sha(root / name) != expected:
            raise ValueError("supervisor source hash mismatch: " + name)
    out = Path(args.out)
    if out.exists():
        raise FileExistsError("scientific output already exists; no rerun")
    logdir = out.parent / (out.name + "-launch")
    logdir.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, "-B", str(root / "run_stage.py"),
               "--stage", args.stage, "--out", str(out),
               "--protocol-sha256", args.protocol_sha256,
               "--source-commit", args.source_commit]
    if args.stage == "evaluate":
        if not args.binding or not args.binding_sha256 or not args.construction_dir:
            raise ValueError("evaluation requires a published construction binding")
        command += ["--binding", args.binding, "--binding-sha256", args.binding_sha256,
                    "--construction-dir", args.construction_dir]
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_started, utc_started = time.monotonic(), time.time_ns()
    timed_out = False
    with (logdir / "MAIN.stdout").open("xb") as stdout, (logdir / "MAIN.stderr").open("xb") as stderr:
        child = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
        try:
            child.wait(timeout=protocol["execution"]["stage_child_timeout_seconds"])
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=5)
    child_wall = time.monotonic() - child_started
    utc_ended = time.time_ns()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    out.mkdir(parents=True, exist_ok=True)
    for name in ("MAIN.stdout", "MAIN.stderr"):
        if (out / name).exists():
            raise FileExistsError("child unexpectedly wrote supervisor log path")
        shutil.copyfile(logdir / name, out / name)
    receipt = {
        "schema": "pft.fixed_endpoint_covariance_head.launch.v1", "stage": args.stage,
        "source_commit": args.source_commit, "protocol_sha256": args.protocol_sha256,
        "child_pid": child.pid, "child_exit_code": child.returncode, "timed_out": timed_out,
        "scientific_launches": 1, "automatic_retry": False,
        "child_lifecycle_wall_seconds": child_wall,
        "child_and_reaped_descendants_user_seconds": after.ru_utime - before.ru_utime,
        "child_and_reaped_descendants_system_seconds": after.ru_stime - before.ru_stime,
        "children_maxrss_kib_nonadditive": after.ru_maxrss,
        "utc_window_unix_ns": [utc_started, utc_ended],
        "clock": "CLOCK_MONOTONIC on this ROG host boot; UTC bounds are not the duration source",
        "wrapper_wall_before_final_receipt_seconds": time.monotonic() - started,
        "wrapper_cpu_before_final_receipt_seconds": time.process_time() - wrapper_cpu,
        "measurement_scope": "Child interpreter launch through reaping, including imports, all science, checks, I/O and child final reports.",
        "external_costs": "H dispatch/staging, wrapper preflight and final wrapper artifacts are separate from child lifecycle.",
        "stdout_bytes": (out / "MAIN.stdout").stat().st_size,
        "stderr_bytes": (out / "MAIN.stderr").stat().st_size}
    write_json(out / "LAUNCH_RECEIPT.json", receipt)
    files = {}
    for path in sorted(out.rglob("*")):
        if path.is_file():
            files[path.relative_to(out).as_posix()] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    write_json(out / "FINAL_MANIFEST.json", {
        "schema": "pft.fixed_endpoint_covariance_head.final-manifest.v1",
        "stage": args.stage, "files": files, "scientific_restarts": 0})
    completion = json.loads((out / "COMPLETION.json").read_text()) if (out / "COMPLETION.json").exists() else {}
    success = child.returncode == 0 and not timed_out and completion.get("delivery_complete") is True
    print(json.dumps({"stage": args.stage, "child_exit_code": child.returncode,
                      "timed_out": timed_out, "delivery_complete": success,
                      "child_lifecycle_wall_seconds": child_wall,
                      "final_manifest_sha256": sha(out / "FINAL_MANIFEST.json"),
                      "out": str(out)}, sort_keys=True), flush=True)
    return 0 if success else 1

if __name__ == "__main__":
    raise SystemExit(main())
