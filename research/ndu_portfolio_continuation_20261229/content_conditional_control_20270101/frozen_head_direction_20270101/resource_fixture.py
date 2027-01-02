"""Synthetic resource-only entry: no input data, model, arithmetic core or roots."""
import json
import os
from pathlib import Path
import resource
import signal

status = dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
checks = {
    "real_uid_nonzero": os.getuid() != 0,
    "effective_uid_nonzero": os.geteuid() != 0,
    "no_effective_capabilities": int(status["CapEff"].strip(),16) == 0,
    "one_cpu": len(os.sched_getaffinity(0)) == 1,
    "nproc_zero": resource.getrlimit(resource.RLIMIT_NPROC) == (0,0),
    "as_16gib": resource.getrlimit(resource.RLIMIT_AS) == (16*1024**3,)*2,
    "data_1gib": resource.getrlimit(resource.RLIMIT_DATA) == (1024**3,)*2,
    "cpu_180_185": resource.getrlimit(resource.RLIMIT_CPU) == (180,185),
    "fsize_32mib": resource.getrlimit(resource.RLIMIT_FSIZE) == (32*1024**2,)*2,
    "one_thread": len(list(Path("/proc/self/task").iterdir())) == 1,
    "no_new_privs": status["NoNewPrivs"].strip() == "1",
    "alarm_active_bounded": 0 < signal.getitimer(signal.ITIMER_REAL)[0] <= 180,
}
try:
    child = os.fork()
except OSError as exc:
    checks["fork_refused_under_nproc"] = exc.errno == 11
else:
    if child == 0:
        os._exit(95)
    os.waitpid(child,0)
    checks["fork_refused_under_nproc"] = False
print(json.dumps({"schema":"hepta.zerohead-resource-fixture.v1","passed":all(checks.values()),
    "checks":checks,"real_train_data_read":False,"train_dot_products":0,"model_calls":0,
    "ndu_inverse_roots":0},sort_keys=True),flush=True)
if not all(checks.values()):
    raise SystemExit(3)
