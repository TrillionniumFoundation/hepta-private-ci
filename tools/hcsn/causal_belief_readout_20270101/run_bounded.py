"""CPU-bounded runner and lossless artifact bundler for the declared cloud contract."""
import argparse
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
resource.setrlimit(resource.RLIMIT_CPU, (480, 500))


def cpu_deadline(signum, frame):
    raise TimeoutError("predeclared scientific CPU soft deadline480s")


signal.signal(signal.SIGXCPU, cpu_deadline)
parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--artifacts", type=Path, required=True)
args = parser.parse_args()
args.artifacts.mkdir(parents=True, exist_ok=False)
if args.output.exists() or args.artifacts.resolve().is_relative_to(args.output.resolve()):
    raise ValueError("fresh distinct raw output and artifact directories required")
for i in range(20):
    (args.artifacts / ("ARTIFACTS.part" + str(i).zfill(2))).write_bytes(b"")
(args.artifacts / "INDEX.json").write_text('{"status":"RUNNING"}\n')
(args.artifacts / "STATUS.json").write_text('{"status":"RUNNING"}\n')
started = time.monotonic()
status = dict(status="FAILED", science_exit_code=None)
code = 1
try:
    import qualify
    sys.argv = [str(Path(qualify.__file__)), "--output", str(args.output)]
    code = qualify.main()
    status = dict(status="COMPLETED", science_exit_code=code, scientific_gate_passed=code == 0)
except BaseException as error:
    status.update(error_type=type(error).__name__, detail=str(error), traceback=traceback.format_exc())
finally:
    signal.signal(signal.SIGXCPU, signal.SIG_IGN)
    try:
        from artifact_io import NPZ_RECEIPTS, package
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "NPZ_SHARD_INDEX.json").write_text(
            json.dumps(dict(output_root=str(args.output.resolve()), archives=NPZ_RECEIPTS), indent=2, sort_keys=True) + "\n")
        index = package(args.output, args.artifacts)
        status["artifact_whole_sha256"] = index["whole_sha256"]
        status["used_artifact_slots"] = sum(row["used"] for row in index["slots"])
    except BaseException as error:
        status["packaging_error"] = dict(type=type(error).__name__, detail=str(error))
        code = 1
    own, children = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    status.update(wall_seconds=time.monotonic() - started,
                  self_cpu_seconds=own.ru_utime + own.ru_stime,
                  child_cpu_seconds=children.ru_utime + children.ru_stime,
                  peak_rss_kib=own.ru_maxrss, cpu_soft_limit=480, cpu_hard_limit=500,
                  artifact_slots=20, max_file_bytes=3_670_016)
    if status["self_cpu_seconds"] + status["child_cpu_seconds"] > 500:
        status["aggregate_cpu_budget_exceeded"] = True
        code = 1
    status["runner_exit_code"] = code
    (args.artifacts / "STATUS.json").write_text(json.dumps(status, indent=2, sort_keys=True) + "\n")
raise SystemExit(code)
