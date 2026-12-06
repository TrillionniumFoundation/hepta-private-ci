"""One immutable process attempt with complete child wall/CPU and durable logs."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


def main():
    phase, output = sys.argv[1], Path(sys.argv[2])
    if phase not in ("export", "certify"):
        raise ValueError("unknown phase")
    output.mkdir(parents=True, exist_ok=False)
    descriptor = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    source = Path(__file__).with_name("export_tables.py" if phase == "export" else "bounds.py")
    command = [sys.executable, str(source), *sys.argv[3:]]
    environment = os.environ.copy()
    configured = {name: "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS",
                                       "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")}
    configured.update(PYTHONDONTWRITEBYTECODE="1", PYTHONOPTIMIZE="0")
    environment.update(configured)
    started = datetime.now(timezone.utc).isoformat()
    wall, before = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
    with (output / "STDOUT.log").open("xb") as stdout, (output / "STDERR.log").open("xb") as stderr:
        child = subprocess.run(command, env=environment, stdout=stdout, stderr=stderr, check=False)
        for stream in (stdout, stderr):
            stream.flush()
            os.fsync(stream.fileno())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {"phase": phase, "command": command, "started_utc": started,
               "ended_utc": datetime.now(timezone.utc).isoformat(), "exit_code": child.returncode,
               "wall_seconds_including_child_imports": time.perf_counter() - wall,
               "user_seconds": after.ru_utime - before.ru_utime,
               "system_seconds": after.ru_stime - before.ru_stime,
               "max_rss_platform_units": after.ru_maxrss, "environment": configured,
               "time_scope": "child launch through log fsync; excludes outer launcher setup and final receipt write"}
    with (output / "OUTER_EXECUTION.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    print(json.dumps(receipt), flush=True)
    raise SystemExit(child.returncode)


if __name__ == "__main__":
    main()
