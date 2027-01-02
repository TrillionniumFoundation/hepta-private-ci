"""One create-only, bounded pure-catalog qualification subprocess."""
import argparse
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

p = argparse.ArgumentParser()
p.add_argument("--source-root", required=True)
p.add_argument("--output-root", required=True)
p.add_argument("--freeze-sha256", required=True)
args = p.parse_args()
root, source = Path(args.output_root), Path(args.source_root)
root.mkdir(parents=False, exist_ok=False)
command = [sys.executable, "-I", "-B", str(source/"qualify_catalog15.py"),
           "--freeze-sha256", args.freeze_sha256, "--output", str(root/"results")]
def write(name, value):
    with (root/name).open("x") as f:
        json.dump(value, f, sort_keys=True, indent=2)
        f.write("\n")
write("INVOCATION.private.json", dict(command=command, deadline_seconds=70,
    cpu_affinity=1, address_space_bytes=536870912, candidate_scientific_calls=0))
def constrain():
    available = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {available[0]})
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_CPU, (65, 65))
start, timed_out = time.perf_counter(), False
with (root/"stdout.raw").open("xb") as out, (root/"stderr.raw").open("xb") as err:
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out,
        stderr=err, start_new_session=True, preexec_fn=constrain)
    write("STARTED.private.json", dict(pid=process.pid, automatic_retry=False))
    try:
        code = process.wait(timeout=70)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(process.pid, signal.SIGKILL)
        code = process.wait()
try:
    os.killpg(process.pid, 0)
except ProcessLookupError:
    quiescent = True
else:
    quiescent = False
receipt = dict(schema="hepta.copy15-pure-supervision.v1", exit_code=code,
    timed_out=timed_out, group_quiescent=quiescent,
    elapsed_seconds=time.perf_counter()-start, deadline_seconds=70,
    cpu_affinity=1, address_space_bytes=536870912,
    source_freeze_sha256=args.freeze_sha256, python_version=sys.version,
    actual_execution_count=1, automatic_retry=False)
write("EXECUTION.json", receipt)
print(json.dumps(receipt, sort_keys=True))
raise SystemExit(0 if code == 0 and quiescent else 1)
