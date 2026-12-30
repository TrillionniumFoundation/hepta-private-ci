"""Run the public replay API with an explicit host runtime budget.

The default CLI and the one-thread replay each exceeded the original 300-second
program wall limit on this shared CPU host. The optional cap changes runtime
only, preserving the program, model, forward function, hashes, and held-out data.
All failed/default attempts remain separate artifacts.
"""
import os
for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "1"
from pathlib import Path
import argparse
import functools
import json
import resource
import sys
import time

ROOT = Path(os.environ.get("WEIGHTCODE_CHECKOUT", Path(__file__).resolve().parents[1])).resolve()
sys.path.insert(0, str(ROOT))
from weightcode.examples import scan
from weightcode.sandbox.program import UnisolatedRunner

out = ROOT / "out"
parser = argparse.ArgumentParser()
parser.add_argument("--program-wall-seconds", type=float, default=300.0)
args = parser.parse_args()
if args.program_wall_seconds <= 0:
    parser.error("--program-wall-seconds must be positive")
label = f"reproduce_single_thread_{args.program_wall_seconds:g}s"
scan.replay_session = functools.partial(scan.replay_session, wall_s=args.program_wall_seconds)
start = time.perf_counter()
receipt = {"runner_threads": 1, "program_wall_limit_seconds": args.program_wall_seconds,
           "original_program_wall_limit_seconds": 300,
           "scope": "Unchanged numerical replay through its public Python API; explicit host thread count and runtime cap recorded."}
status = 1
with (out / f"{label}.log").open("w") as logfile:
    def log(line):
        print(line, flush=True)
        logfile.write(str(line) + "\n")
        logfile.flush()
    try:
        result = scan.run(out / "scan", UnisolatedRunner(python=Path(sys.executable),
                          memory_bytes=8 * 2**30, threads=1), log=log)
        status = 0 if result.get("matches_paper") else 1
        receipt["matches_paper"] = result.get("matches_paper")
    except Exception as error:
        receipt["error"] = f"{type(error).__name__}: {error}"
        log(receipt["error"])
    finally:
        own = resource.getrusage(resource.RUSAGE_SELF)
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt.update(exit_code=status, wall_seconds=time.perf_counter()-start,
                       cpu_user_seconds=own.ru_utime+child.ru_utime,
                       cpu_system_seconds=own.ru_stime+child.ru_stime,
                       max_rss_kib=max(own.ru_maxrss,child.ru_maxrss))
        (out / f"{label}_timing.json").write_text(json.dumps(receipt,indent=2)+"\n")
        log(json.dumps(receipt))
sys.exit(status)
