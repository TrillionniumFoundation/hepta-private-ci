"""Bounded process supervision; candidate seal precedes reference process import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 131072:
        raise ValueError("supervisor record too large")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def child_limits():
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 121))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def stage(output, name, command, timeout):
    started = time.monotonic()
    record = {"command": command, "timeout_seconds": timeout,
              "exit_code": None, "timed_out": False, "error": None}
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"})
    with (output / (name + ".stdout.log")).open("xb") as stdout, (output / (name + ".stderr.log")).open("xb") as stderr:
        try:
            process = subprocess.run(command, cwd=HERE, env=env, stdout=stdout, stderr=stderr,
                timeout=timeout, check=False, preexec_fn=child_limits)
            record["exit_code"] = process.returncode
        except subprocess.TimeoutExpired:
            record["timed_out"] = True
        except Exception as error:
            record["error"] = {"type": type(error).__name__, "message": str(error)[:2048]}
        stdout.flush()
        stderr.flush()
        os.fsync(stdout.fileno())
        os.fsync(stderr.fileno())
    record["elapsed_host_seconds"] = time.monotonic() - started
    save(output / (name + ".PROCESS.json"), record)
    return record


def main(output):
    start = time.monotonic()
    os.umask(0o077)
    manifest_bytes = (HERE / "SOURCE_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    for entry in manifest["files"]:
        raw = (HERE / entry["path"]).read_bytes()
        if len(raw) != entry["bytes"] or hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise RuntimeError("frozen source bytes differ: " + entry["path"])
    output.mkdir(parents=True, exist_ok=False)
    save(output / "SUPERVISOR_ENTERED.json", {"source_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "python": sys.version, "platform": platform.platform(),
        "candidate_wall_cap_seconds": 140, "reference_wall_cap_seconds": 120,
        "each_child_cpu_soft_hard_seconds": [120, 121], "each_child_address_space_bytes": 1 << 30,
        "each_child_file_bytes_cap": 1 << 20, "whole_artifact_bytes_cap": 10 << 20,
        "candidate_cooperative_deadline_seconds": 120, "thread_environment": 1,
        "authority": "DENY_ALL", "actual_host_fee": None})
    candidate = stage(output, "candidate", [sys.executable, "-I", "-B", str(HERE / "candidate.py"),
        "--out", str(output / "candidate")], 140)
    reference = None
    seal = output / "candidate/CANDIDATE_SEAL.json"
    if candidate["exit_code"] == 0 and seal.is_file():
        reference = stage(output, "reference", [sys.executable, "-I", "-B", str(HERE / "reference.py"),
            "--candidate", str(output / "candidate"), "--out", str(output / "REFERENCE_RESULTS.json")], 120)
    files = {}
    for path in sorted(output.rglob("*")):
        if path.is_file():
            raw = path.read_bytes()
            files[str(path.relative_to(output))] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    size = sum(x["bytes"] for x in files.values())
    passed = candidate["exit_code"] == 0 and reference is not None and reference["exit_code"] == 0 and size <= 10 << 20
    final = {"source_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(), "candidate": candidate,
        "reference": reference, "passed": passed, "actual_artifact_bytes_before_final_record": size,
        "files": files, "elapsed_host_seconds": time.monotonic() - start,
        "model_fits": 0, "model_forwards": 0, "native_executions": 0, "owner_writes": 0,
        "natural_population_coverage": None, "actual_host_fee": None, "authority": "DENY_ALL"}
    save(output / "EXECUTION.json", final)
    print(json.dumps({k: final[k] for k in ("passed", "candidate", "reference", "actual_artifact_bytes_before_final_record", "elapsed_host_seconds")}, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    raise SystemExit(main(parser.parse_args().out.resolve()))
