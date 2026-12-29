"""One retained child execution, bounded and never silently restarted."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
from bundle_identity import HERE, digest, identity


def limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (4 * 1024**3, 4 * 1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (300, 310))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024**2, 64 * 1024**2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--run-directory", type=Path, required=True)
    options = parser.parse_args()
    admitted = identity(options.source_manifest_sha256)
    run_dir = options.run_directory.resolve()
    if run_dir.is_relative_to(HERE / "inputs"):
        raise ValueError("An output directory cannot replace immutable inputs")
    run_dir.mkdir(parents=True, exist_ok=False)
    argv = [sys.executable, "-B", "-E", "-s", str(HERE / "verify_full400.py"),
            "--source-manifest-sha256", options.source_manifest_sha256,
            "--output", str(run_dir / "result")]
    request = {"schema": "hepta.hia.full400.local-child-request.v1",
        "execution_identity": "hia_floor_full400_v2_418b8fb2f8fc",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "argv": argv, "cwd": str(HERE), "admission": admitted,
        "limits": {"wall_seconds": 600, "cpu_seconds_soft": 300, "cpu_seconds_hard": 310,
                   "address_space_bytes": 4 * 1024**3, "file_bytes": 64 * 1024**2, "core_bytes": 0},
        "thread_environment": {key: os.environ.get(key) for key in (
            "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")},
        "resource_route": "workspace CPU; original replay Python/NumPy versions",
        "colab_or_kaggle_attestation_claim": False, "retry_policy": "observe this original run directory"}
    (run_dir / "REQUEST.json").write_text(json.dumps(request, indent=2) + "\n")
    started, timed_out = time.monotonic(), False
    with (run_dir / "STDOUT.txt").open("xb") as stdout, (run_dir / "STDERR.txt").open("xb") as stderr:
        process = subprocess.Popen(argv, cwd=HERE, stdout=stdout, stderr=stderr,
                                   start_new_session=True, preexec_fn=limits)
        running = {"status": "running", "pid": process.pid,
                   "request_sha256": digest(run_dir / "REQUEST.json")}
        (run_dir / "STARTED.json").write_text(json.dumps(running, indent=2) + "\n")
        try:
            process.wait(timeout=600)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=10)
        except BaseException:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=10)
            raise
    terminal = {"schema": "hepta.hia.full400.local-child-terminal.v1",
        "status": "timed_out" if timed_out else "succeeded" if process.returncode == 0 else "failed",
        "exit_code": process.returncode, "child_reaped": True, "wall_seconds": time.monotonic()-started,
        "request_sha256": digest(run_dir / "REQUEST.json"), "scientific_passed": False}
    report = run_dir / "result/QUALIFICATION.json"
    if report.is_file():
        terminal["qualification_sha256"] = digest(report)
        terminal["scientific_passed"] = bool(json.loads(report.read_bytes()).get("passed", False))
    terminal["streams"] = {name: {"bytes": (run_dir/name).stat().st_size, "sha256": digest(run_dir/name)}
                           for name in ("STDOUT.txt", "STDERR.txt")}
    try:
        terminal["source_after"] = identity(options.source_manifest_sha256)
    except Exception as error:
        terminal["source_after_error"] = str(error)
        terminal["status"] = "source_integrity_failed"
        terminal["scientific_passed"] = False
    (run_dir / "TERMINAL.json").write_text(json.dumps(terminal, indent=2) + "\n")
    print(json.dumps(terminal, indent=2), flush=True)
    if timed_out or process.returncode != 0 or not terminal["scientific_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
