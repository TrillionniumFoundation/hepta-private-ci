"""One bounded invocation of the frozen belief-information oracle."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT = Path("/tmp/hepta-belief-information-20261216-v1")
SOURCE = ROOT / "verify_belief_information.py"
RUN = ROOT / "run_01"
EXPECTED_SHA256 = "cbfa1ec005350d28b76710047360784160e33f81d487d1bea6ed23a937899677"
EXPECTED_BLOB = "63856a869e6ba5d6f21fd2f258985740994e6e4e"
MEMORY = 256 * 1024 * 1024
WALL_SECONDS = 10
CPU_SECONDS = 10


def identity(path):
    if not path.exists():
        return None
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n",
                    encoding="utf-8")


def main():
    RUN.mkdir(exist_ok=False)
    before = identity(SOURCE)
    allowed = sorted(os.sched_getaffinity(0))
    receipt = {"execution_kind": "one_bounded_standard_library_engineering_oracle",
               "expected_source_sha256": EXPECTED_SHA256, "expected_source_git_blob": EXPECTED_BLOB,
               "source_before": before, "source_started": False, "run_count": 0,
               "cpu_affinity": [allowed[0]], "cpu_count_limit": 1,
               "memory_limit_bytes": MEMORY, "wall_timeout_seconds": WALL_SECONDS,
               "cpu_rlimit_seconds": CPU_SECONDS, "nice": 15,
               "scientific_trials": 0, "training_steps": 0, "random_draws": 0,
               "runner_identity": identity(Path(__file__)),
               "argv": [sys.executable, "-I", "-B", str(SOURCE), "--output",
                        str(RUN / "verification.json")]}
    save(RUN / "launch_manifest.json", receipt)
    if before is None or before["sha256"] != EXPECTED_SHA256 or before["git_blob"] != EXPECTED_BLOB:
        receipt["status"] = "source_identity_rejected_no_execution"
        save(RUN / "run_receipt.json", receipt)
        print(json.dumps({"status": receipt["status"], "receipt": str(RUN / "run_receipt.json")}))
        return 2

    def restrict():
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
        resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
        os.sched_setaffinity(0, {allowed[0]})
        os.nice(15)

    environment = os.environ.copy()
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
        environment[key] = "1"
    started = time.perf_counter()
    process = None
    try:
        with (RUN / "stdout.log").open("wb") as out, (RUN / "stderr.log").open("wb") as err:
            process = subprocess.Popen(receipt["argv"], stdout=out, stderr=err, cwd=RUN,
                                       env=environment, preexec_fn=restrict, start_new_session=True)
            receipt["source_started"], receipt["run_count"], receipt["pid"] = True, 1, process.pid
            save(RUN / "started.json", {"pid": process.pid, "source_started": True,
                                      "source_identity": before, "invocations": 1})
            try:
                receipt["exit_code"] = process.wait(timeout=WALL_SECONDS)
                receipt["timed_out"] = False
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                receipt["exit_code"] = process.wait()
                receipt["timed_out"] = True
    except Exception as exc:
        receipt["supervisor_error"] = {"type": type(exc).__name__, "message": str(exc)}
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            receipt["exit_code"] = process.wait()
    receipt["wall_seconds"] = time.perf_counter() - started
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt["cpu_user_seconds"], receipt["cpu_system_seconds"] = usage.ru_utime, usage.ru_stime
    receipt["peak_rss_kib"] = usage.ru_maxrss
    receipt["source_after"] = identity(SOURCE)
    receipt["source_unchanged"] = receipt["source_after"] == before
    receipt["files"] = {name: identity(RUN / name)
                        for name in ("verification.json", "stdout.log", "stderr.log",
                                     "launch_manifest.json", "started.json")}
    try:
        result = json.loads((RUN / "verification.json").read_text(encoding="utf-8"))
        receipt["oracle_status"] = result.get("status")
        groups = result.get("groups", [])
        receipt["completed_groups"] = len(groups)
        receipt["group_names"] = [item.get("name") for item in groups]
        receipt["all_groups_passed"] = all(item.get("passed") is True for item in groups)
        receipt["result_source_sha256"] = result.get("source", {}).get("sha256")
        receipt["result_source_unchanged"] = result.get("source_unchanged")
        receipt["groups_match"] = receipt["group_names"] == [
            "hidden_past_reward", "observed_past_reward", "filter_and_measure_changes",
            "risk_state_policy_improvement"]
    except Exception as exc:
        receipt["result_read_error"] = {"type": type(exc).__name__, "message": str(exc)}
    passed = (receipt.get("exit_code") == 0 and receipt.get("oracle_status") == "passed"
              and receipt.get("result_source_sha256") == EXPECTED_SHA256
              and receipt["source_unchanged"] and receipt.get("result_source_unchanged") is True
              and receipt.get("groups_match") and receipt.get("all_groups_passed")
              and not receipt.get("timed_out", False)
              and receipt["wall_seconds"] <= WALL_SECONDS
              and "supervisor_error" not in receipt and receipt["run_count"] == 1)
    receipt["status"] = "passed" if passed else "failed_outputs_retained"
    save(RUN / "run_receipt.json", receipt)
    print(json.dumps({"status": receipt["status"], "wall_seconds": receipt["wall_seconds"],
                      "peak_rss_kib": receipt["peak_rss_kib"], "receipt": str(RUN / "run_receipt.json"),
                      "verification": str(RUN / "verification.json")}))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
