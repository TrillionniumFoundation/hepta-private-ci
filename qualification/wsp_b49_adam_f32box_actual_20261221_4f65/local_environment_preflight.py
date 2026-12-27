"""Check the frozen numerical runtime guard without reading model inputs."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

ROOT = Path(__file__).resolve().parent
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[name] = "1"
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
os.setpriority(os.PRIO_PROCESS, 0, 15)
for key, value in (
    (resource.RLIMIT_CPU, (45, 46)), (resource.RLIMIT_AS, (1073741824, 1073741824)),
    (resource.RLIMIT_FSIZE, (4194304, 4194304)), (resource.RLIMIT_NOFILE, (64, 64)),
    (resource.RLIMIT_CORE, (0, 0)),
):
    resource.setrlimit(key, value)
runtime_path = ROOT / "frozen_v2/source/runtime_guard.py"
profile_path = ROOT / "frozen_v2/source/head_numeric_profile.py"
runtime_raw = runtime_path.read_bytes()
profile_raw = profile_path.read_bytes()
assert hashlib.sha256(runtime_raw).hexdigest() == "1d6ee5a6dca6d7bd4dfa540658c9167e0910d69b512bbdbe649114bad0cab94a"
assert hashlib.sha256(profile_raw).hexdigest() == "881df5dc9c13cac5dc50812a796dfc31ec24cf48ebb30058418815222a67f11d"
namespace = {"__name__": "_preflight_runtime"}
exec(compile(runtime_raw, str(runtime_path), "exec"), namespace)
limits = namespace["limits"]()
guard, denials = namespace["runtime_denials_and_inventory"]()
import numpy as np
profile_ns = {"__name__": "_preflight_profile"}
exec(compile(profile_raw, str(profile_path), "exec"), profile_ns)
profile = profile_ns["observe"](np, profile_ns["RoundingGuard"]())
assert [sys.version_info.major, sys.version_info.minor, sys.version_info.micro, np.__version__] in [[3, 12, 16, "2.3.5"], [3, 13, 18, "2.4.6"]]
result = {"schema": "hepta.b49-local-venue-preflight.v1", "passed": True, "limits": limits,
          "guard": guard, "profile": profile, "denials": denials, "model_inputs_read": False,
          "training_updates": 0, "actual_heads": 0, "cpu_seconds": time.process_time()}
with (ROOT / "LOCAL_ENVIRONMENT_PREFLIGHT.json").open("x") as handle:
    json.dump(result, handle, indent=2)
    handle.write("\n")
print(json.dumps({"passed": True, "python": profile["python"], "numpy": profile["numpy"], "training_updates": 0, "actual_heads": 0, "cpu_seconds": result["cpu_seconds"]}))
