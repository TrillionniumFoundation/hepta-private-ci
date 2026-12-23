"""Hard limits for one synthetic aggregation qualification; no cloud launcher."""
import os
import resource
import sys

sys.dont_write_bytecode = True
sys.set_int_max_str_digits(20000)


def lower(kind, soft, hard):
    current_soft, current_hard = resource.getrlimit(kind)
    take = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    hard = take(current_hard, hard)
    resource.setrlimit(kind, (min(take(current_soft, soft), hard), hard))
    return list(resource.getrlimit(kind))


limits = dict(CPU=lower(resource.RLIMIT_CPU, 10, 11),
              AS=lower(resource.RLIMIT_AS, 256 << 20, 256 << 20),
              FSIZE=lower(resource.RLIMIT_FSIZE, 1 << 20, 1 << 20),
              NOFILE=lower(resource.RLIMIT_NOFILE, 64, 64),
              CORE=lower(resource.RLIMIT_CORE, 0, 0))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
if os.nice(0) < 15:
    os.nice(15-os.nice(0))
import hashlib
import json
from pathlib import Path
import runpy
import time
import traceback

root = Path(__file__).resolve().parent
os.umask(0o077)
control = root / "execution_control"
control.mkdir(mode=0o700, exist_ok=False)
def save(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    assert len(raw) <= 1 << 16
    with (control/name).open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
protocol = (root/"PROTOCOL_FROZEN.json").read_bytes()
start, cpu = time.monotonic(), time.process_time()
save("STARTED.json", dict(protocol_sha256=hashlib.sha256(protocol).hexdigest(),
     limits=limits, pid=os.getpid(), affinity=sorted(os.sched_getaffinity(0)), nice=os.nice(0),
     Python=sys.version, external_GNU_timeout_KILL_seconds=20,
     synthetic_only=True, actual305=False, cloud=False))
state, error = "FAILED", None
try:
    sys.argv = [str(root/"run_qualification.py"), str(root/"actual")]
    runpy.run_path(sys.argv[0], run_name="__main__")
    state = "COMPLETED"
except BaseException as exc:
    error = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
    raise
finally:
    save("END.json", dict(state=state,error=error,CPU_seconds=time.process_time()-cpu,
         whole_process_CPU_seconds=time.process_time(),wall_seconds=time.monotonic()-start,
         max_rss_Linux_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
         source_science_unchanged=True, actual305=False, model_or_solver_calls=0))
