"""One external waited owner. No optimization or model logic lives here."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("--protocol", required=True)
ap.add_argument("--protocol-sha256", required=True)
ap.add_argument("--owner-output", required=True)
ap.add_argument("--child-output", required=True)
a = ap.parse_args()
raw = Path(a.protocol).read_bytes()
assert hashlib.sha256(raw).hexdigest() == a.protocol_sha256
p = json.loads(raw)
source = Path(p["source"]["path"])
assert hashlib.sha256(source.read_bytes()).hexdigest() == p["source"]["sha256"]
assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == p["owner_source"]["sha256"]
out = Path(a.owner_output)
out.mkdir(parents=True, exist_ok=False)
assert not Path(a.child_output).exists()
env = dict(os.environ)
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    env[key] = "1"
started, before = time.monotonic(), resource.getrusage(resource.RUSAGE_CHILDREN)
process, expired = None, False
try:
    with (out/"STDOUT.raw").open("xb") as stdout, (out/"STDERR.raw").open("xb") as stderr:
        process = subprocess.Popen([sys.executable, str(source), "--protocol", a.protocol,
            "--protocol-sha256", a.protocol_sha256, "--output", a.child_output],
            env=env, cwd=out, start_new_session=True, stdout=stdout, stderr=stderr)
        try:
            process.wait(timeout=p["budget"]["wall_seconds"]+10)
        except subprocess.TimeoutExpired:
            expired = True
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)
finally:
    if process is not None and process.poll() is None:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"protocol_sha256": a.protocol_sha256, "child_source": p["source"],
        "exit_code": process.returncode if process else None, "external_timeout": expired,
        "child_reaped": process is not None and process.poll() is not None,
        "waited_child_CPU_seconds": after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        "wall_seconds": time.monotonic()-started, "child_maxrss_KiB": after.ru_maxrss,
        "no_automatic_restart": True}
    with (out/"EXTERNAL_COST.json").open("x") as f:
        json.dump(result, f, sort_keys=True, separators=(",", ":"))
        f.write("\n")
    print(json.dumps(result), flush=True)
sys.exit(process.returncode if process and process.returncode is not None else 1)
