"""One fresh process, one immutable attempt directory, complete outer costs."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


def main():
    receipt_dir = Path(sys.argv[1])
    receipt_dir.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, str(Path(__file__).with_name("run_study.py")), *sys.argv[2:]]
    environment = os.environ.copy()
    names = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
    environment.update({name: "1" for name in names})
    start = datetime.now(timezone.utc).isoformat()
    wall, before = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
    with (receipt_dir / "STDOUT.log").open("xb") as stdout, (receipt_dir / "STDERR.log").open("xb") as stderr:
        child = subprocess.run(command, env=environment, stdout=stdout, stderr=stderr, check=False)
        stdout.flush()
        stderr.flush()
        os.fsync(stdout.fileno())
        os.fsync(stderr.fileno())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {"command": command, "started_utc": start, "ended_utc": datetime.now(timezone.utc).isoformat(),
               "exit_code": child.returncode, "wall_seconds_including_imports": time.perf_counter() - wall,
               "user_seconds": after.ru_utime - before.ru_utime, "system_seconds": after.ru_stime - before.ru_stime,
               "max_rss_platform_units": after.ru_maxrss, "thread_environment": {name: "1" for name in names}}
    with (receipt_dir / "OUTER_EXECUTION.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(receipt_dir, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    print(json.dumps(receipt), flush=True)
    raise SystemExit(child.returncode)


if __name__ == "__main__":
    main()
