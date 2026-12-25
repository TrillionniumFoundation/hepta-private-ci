"""One bounded replay of the original offline evidence checker; no neural inference."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def pin(path):
    body = path.read_bytes()
    return {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}


def main():
    os.umask(0o077)
    protocol = json.loads((ROOT / "RECORD_CHECK_PROTOCOL_V2.json").read_text())
    for field in protocol["inputs"]:
        assert pin(ROOT / field["path"]) == {k: field[k] for k in ("bytes", "sha256")}
    assert protocol["runner"] == "source/reproducibility/run_checks.py"
    out = ROOT / "record_checks_once"
    out.mkdir(mode=0o700)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(15)
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    environment = dict(os.environ)
    environment.update(PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                       MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", PYTHONHASHSEED="0")
    command = [sys.executable, "-I", "-B", str(ROOT / protocol["runner"]), str(ROOT / "twig-evidence.zip")]
    start, cpu = time.monotonic(), time.process_time()
    usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    status = "UNKNOWN"
    with (out / "stdout.log").open("xb") as stdout, (out / "stderr.log").open("xb") as stderr:
        process = subprocess.Popen(command, cwd=ROOT / "source", env=environment,
                                   stdout=stdout, stderr=stderr, start_new_session=True)
        (out / "START.json").write_text(json.dumps({"pid": process.pid, "command": command,
            "protocol": pin(ROOT / "RECORD_CHECK_PROTOCOL_V2.json"), "one_attempt": True}, indent=2) + "\n")
        try:
            code = process.wait(timeout=20)
            status = "COMPLETED" if code == 0 else "FAILED"
        except subprocess.TimeoutExpired:
            status = "TIMED_OUT"
            os.killpg(process.pid, signal.SIGTERM)
            try:
                code = process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                code = process.wait(timeout=2)
        stdout.flush()
        stderr.flush()
        os.fsync(stdout.fileno())
        os.fsync(stderr.fileno())
    usage1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    stdout = (out / "stdout.log").read_text()
    named = [line for line in stdout.splitlines() if line.startswith("--- check_")]
    actual = {"schema": "hepta.twig.offline-record-checks.v1", "status": status, "exit_code": code,
              "original_runner_attempts": 1, "checker_start_headers": named,
              "original_completion_marker": "Verified 34 files and completed all 9 checks." in stdout,
              "supervisor_wall_seconds_before_result_write": time.monotonic() - start,
              "supervisor_cpu_seconds_before_result_write": time.process_time() - cpu,
              "waited_children_cpu_seconds": (usage1.ru_utime + usage1.ru_stime) -
                  (usage0.ru_utime + usage0.ru_stime),
              "waited_children_max_rss_kib": usage1.ru_maxrss,
              "stdout": pin(out / "stdout.log"), "stderr": pin(out / "stderr.log"),
              "new_author_calls": 0, "neural_forwards": 0, "new_games": 0,
              "training_steps": 0, "new_scientific_outcomes_generated": 0,
              "interpretation": "Recomputed authors' archived records and checker assertions; not independent game replay"}
    (out / "RESULT.json").write_text(json.dumps(actual, indent=2) + "\n")
    print(json.dumps(actual, indent=2))
    return 0 if status == "COMPLETED" and actual["original_completion_marker"] and len(named) == 9 else 1


if __name__ == "__main__":
    raise SystemExit(main())
