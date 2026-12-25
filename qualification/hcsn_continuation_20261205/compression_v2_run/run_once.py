"""Run one sealed stage once; preserve lifecycle and complete raw child logs."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
STAGES = {
    "producer": (HERE / "producer/compress.py", 180),
    "verifier": (HERE / "producer/interval_certificate/certify.py", 600),
}


def main():
    stage = sys.argv[1]
    source, timeout = STAGES[stage]
    start = {
        "stage": stage,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": str(source.relative_to(HERE)),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "execution_plan_sha256": hashlib.sha256((HERE / "EXECUTION_PLAN.json").read_bytes()).hexdigest(),
        "python": sys.executable,
        "timeout_seconds": timeout,
        "numerical_threads": 1,
    }
    with (HERE / f"{stage}_START.json").open("x") as stream:
        json.dump(start, stream, indent=2)
        stream.write("\n")
    env = dict(os.environ)
    env.update({"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
                "PYTHONDONTWRITEBYTECODE": "1"})
    began = time.perf_counter()
    outcome = dict(start)
    print(json.dumps(start), flush=True)
    with (HERE / f"{stage}_stdout.log").open("xb") as stdout, (HERE / f"{stage}_stderr.log").open("xb") as stderr:
        try:
            result = subprocess.run([sys.executable, "-B", str(source)], cwd=source.parent,
                                    env=env, stdout=stdout, stderr=stderr, timeout=timeout,
                                    check=False)
            outcome.update({"returncode": result.returncode, "timed_out": False})
        except subprocess.TimeoutExpired:
            outcome.update({"returncode": None, "timed_out": True})
    outcome.update({"finished_at_utc": datetime.now(timezone.utc).isoformat(),
                    "process_wall_seconds": time.perf_counter() - began})
    for label in ("stdout", "stderr"):
        path = HERE / f"{stage}_{label}.log"
        outcome[label] = {"file": path.name, "bytes": path.stat().st_size,
                          "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    with (HERE / f"{stage}_END.json").open("x") as stream:
        json.dump(outcome, stream, indent=2)
        stream.write("\n")
    print(json.dumps(outcome), flush=True)
    sys.exit(124 if outcome["timed_out"] else outcome["returncode"])


if __name__ == "__main__":
    main()
