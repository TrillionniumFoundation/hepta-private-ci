"""Single bounded audit launch; never launches the original producer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main(args):
    root = Path(__file__).resolve().parent
    execution, output = root/"execution_review_v1", root/"results_review_v1"
    execution.mkdir(exist_ok=False)
    if output.exists():
        raise RuntimeError("Review output already exists; no replay")
    freeze_path = root/"REVIEW_FREEZE.json"
    if digest(freeze_path) != args.freeze_sha256:
        raise RuntimeError("Review freeze differs; zero launch")
    freeze = json.loads(freeze_path.read_text())
    before = {row["file"]: digest(root/row["file"]) for row in freeze["files"]}
    if before != {row["file"]: row["sha256"] for row in freeze["files"]}:
        raise RuntimeError("Review member identity differs; zero launch")
    protocol = json.loads((root/"review_protocol.json").read_text())
    limits = protocol["execution_limits"]
    threads = {key: "1" for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                                    "BLIS_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}
    env = os.environ.copy(); env.update(threads)
    selected_cpu = min(os.sched_getaffinity(0))
    def child_setup():
        os.sched_setaffinity(0, {selected_cpu})
        resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_seconds"],)*2)
    command = [sys.executable, "-B", str(root/"review_population.py"),
               "--original", str(args.original.resolve()), "--members", str(args.members.resolve()),
               "--archive", str(args.archive.resolve()), "--output", str(output),
               "--freeze-sha256", args.freeze_sha256]
    started = time.perf_counter()
    timed_out, exception, exit_code = False, None, None
    with (execution/"stdout.txt").open("xb") as stdout, (execution/"stderr.txt").open("xb") as stderr:
        try:
            child = subprocess.run(command, cwd=root, env=env, preexec_fn=child_setup,
                stdout=stdout, stderr=stderr, timeout=limits["wall_seconds"], check=False)
            exit_code = child.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
        except Exception as error:
            exception = {"type": type(error).__name__, "reason": str(error)}
    elapsed = time.perf_counter()-started
    after = {row["file"]: digest(root/row["file"]) for row in freeze["files"]}
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    report_path = output/"RAW_REVIEW.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else None
    passed = exit_code == 0 and not timed_out and exception is None and before == after and bool(report and report["passed"])
    receipt = {"schema": "hcsn.population.independent-audit.controller.v1", "passed": passed,
        "review_freeze_sha256": args.freeze_sha256, "exit_code": exit_code,
        "timed_out": timed_out, "launch_exception": exception, "limits": limits,
        "requested_thread_environment": threads, "child_affinity_cpu": selected_cpu,
        "thread_scope": "Six environment requests and child single-CPU affinity; native thread getter not queried.",
        "wall_seconds": elapsed, "child_user_seconds": usage.ru_utime,
        "child_system_seconds": usage.ru_stime, "child_maxrss_bytes_linux": usage.ru_maxrss*1024,
        "source_before": before, "source_after": after, "sources_unchanged": before == after,
        "producer_calls": 0, "producer_imports": 0, "new_linear_solves": 0,
        "cost_scope": "This audit child only. Do not add to original producer timings as if they shared scope."}
    with (execution/"receipt.json").open("x") as f:
        json.dump(receipt, f, indent=2, allow_nan=False); f.write("\n")
    print(json.dumps(receipt, allow_nan=False))
    return 0 if passed else 1

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("original", "members", "archive"):
        parser.add_argument("--"+key, type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    raise SystemExit(main(parser.parse_args()))
