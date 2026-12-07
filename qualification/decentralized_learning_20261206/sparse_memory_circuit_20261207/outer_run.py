"""Keep full command logs and whole-process costs; never retries a phase."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument("--log-dir", type=Path, required=True)
parser.add_argument("command", nargs=argparse.REMAINDER)
args = parser.parse_args()
args.log_dir.mkdir(parents=False, exist_ok=False)
command = args.command
if command and command[0] == "--":
    command = command[1:]
if not command:
    raise ValueError("explicit argv required")
started = time.perf_counter()
begin = datetime.now(timezone.utc).isoformat()
before = resource.getrusage(resource.RUSAGE_CHILDREN)
with (args.log_dir / "stdout.log").open("xb") as out, (args.log_dir / "stderr.log").open("xb") as err:
    result = subprocess.run(command, stdout=out, stderr=err, check=False)
after = resource.getrusage(resource.RUSAGE_CHILDREN)
record = {"command": command, "started_utc": begin,
          "finished_utc": datetime.now(timezone.utc).isoformat(),
          "exit_code": result.returncode, "wall_seconds_including_imports": time.perf_counter()-started,
          "user_seconds": after.ru_utime-before.ru_utime, "system_seconds": after.ru_stime-before.ru_stime,
          "maximum_rss_platform_units": after.ru_maxrss,
          "thread_environment": {key: os.environ.get(key) for key in
            ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")},
          "automatic_retry": False,
          "logs": {name: hashlib.sha256((args.log_dir/name).read_bytes()).hexdigest()
                   for name in ("stdout.log","stderr.log")}}
with (args.log_dir / "RESULT.json").open("x") as stream:
    json.dump(record, stream, indent=2)
    stream.write("\n")
print(json.dumps(record), flush=True)
raise SystemExit(result.returncode)
