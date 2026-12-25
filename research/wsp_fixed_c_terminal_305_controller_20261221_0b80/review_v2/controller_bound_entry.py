"""Resource wrapper for metadata packaging/receipt validation only."""
import os
import resource
import sys

sys.dont_write_bytecode = True
sys.set_int_max_str_digits(20000)


def lower(kind, soft, hard):
    a, b = resource.getrlimit(kind)
    cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    hard = cap(b, hard)
    resource.setrlimit(kind, (min(cap(a, soft), hard), hard))
    return list(resource.getrlimit(kind))


limits = {
    "CPU": lower(resource.RLIMIT_CPU, 60, 61),
    "AS": lower(resource.RLIMIT_AS, 1 << 30, 1 << 30),
    "FSIZE": lower(resource.RLIMIT_FSIZE, 128 << 20, 128 << 20),
    "NOFILE": lower(resource.RLIMIT_NOFILE, 64, 64),
    "CORE": lower(resource.RLIMIT_CORE, 0, 0)}
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
if os.nice(0) < 15:
    os.nice(15-os.nice(0))
import argparse
from pathlib import Path
import runpy
import time
import traceback

import controller_common as c

p = argparse.ArgumentParser()
p.add_argument("--run-dir", required=True)
p.add_argument("script", choices=("prepare_batches.py", "seal_construct.py", "aggregate.py"))
p.add_argument("args", nargs=argparse.REMAINDER)
a = p.parse_args()
root = Path(__file__).resolve().parent
manifest_raw = c.read(root / "SOURCE_MANIFEST_FROZEN.json", 1 << 20)
manifest = c.unique(manifest_raw)
for row in manifest["files"]:
    c.read(root / row["name"], 1 << 20, row)
run_dir = Path(a.run_dir)
c.need(run_dir.is_absolute() and not run_dir.exists(), "unique metadata-wrapper event")
run_dir.mkdir(mode=0o700, parents=False, exist_ok=False)
started_wall = time.monotonic()
started_cpu = time.process_time()
c.create(run_dir / "CONTROLLER_STARTED.json", c.jb(dict(
    schema="fixed-c-metadata-controller-start-v2", event=c.EVENT,
    script=a.script, args=a.args, source_manifest=c.pin(manifest_raw), limits=limits,
    affinity=sorted(os.sched_getaffinity(0)), nice=os.nice(0), pid=os.getpid(),
    Python=sys.version, requires_external_GNU_timeout_KILL_seconds=90,
    actual305_cloud_dispatch=False, actor_or_solver_entry=False)))
state, error = "FAILED", None
try:
    sys.argv = [str(root / a.script), *a.args]
    runpy.run_path(sys.argv[0], run_name="__main__")
    state = "COMPLETED"
except BaseException as exc:
    error = {"type": type(exc).__name__, "message": str(exc)[:2048],
             "traceback": traceback.format_exc()[-8192:]}
    raise
finally:
    c.create(run_dir / "CONTROLLER_END.json", c.jb(dict(
        schema="fixed-c-metadata-controller-end-v2", event=c.EVENT, state=state, error=error,
        cpu_seconds=time.process_time()-started_cpu,
        process_cpu_seconds=time.process_time(),
        wall_seconds=time.monotonic()-started_wall,
        max_rss_Linux_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        total_process_CPU_is_bounded_by_inherited_limits=True,
        no_cloud_plan_or_execute_was_called=True)))
