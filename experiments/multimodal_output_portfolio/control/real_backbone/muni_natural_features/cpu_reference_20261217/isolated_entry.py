import json
import os
from pathlib import Path
import resource
import sys

if not sys.flags.isolated or sys.flags.optimize != 0:
    raise RuntimeError("Require isolated Python with optimization disabled")
allowed = sorted(os.sched_getaffinity(0))
if not allowed:
    raise RuntimeError("No allowed CPU available")
selected_cpu = allowed[0]
os.sched_setaffinity(0, {selected_cpu})
os.setpriority(os.PRIO_PROCESS, 0, 15)
observed_affinity = sorted(os.sched_getaffinity(0))
observed_nice = os.getpriority(os.PRIO_PROCESS, 0)
limit_names = (
    "RLIMIT_AS", "RLIMIT_CPU", "RLIMIT_CORE", "RLIMIT_FSIZE",
    "RLIMIT_DATA", "RLIMIT_STACK", "RLIMIT_NOFILE", "RLIMIT_NPROC",
    "RLIMIT_MEMLOCK",
)
observation = {
    "schema": "hepta.natural-isolated-preimport-runtime.v1",
    "pid": os.getpid(),
    "allowed_cpus_before": allowed,
    "selected_cpu": selected_cpu,
    "affinity": observed_affinity,
    "nice": observed_nice,
    "isolated": sys.flags.isolated,
    "optimize": sys.flags.optimize,
    "rlimits": {name: list(resource.getrlimit(getattr(resource, name))) for name in limit_names},
    "proc_self_cgroup": Path("/proc/self/cgroup").read_text(),
    "declared_outer_memory_max_bytes": 4 * 1024**3,
    "memory_control": "h_process_start MemoryMax; loader does not modify RLIMIT_AS",
    "memory_max_verified_by_loader": False,
    "rlimits_modified_by_loader": False,
    "thread_environment": {name: os.environ.get(name) for name in
                           ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")},
    "affinity_and_nice_verified": observed_affinity == [selected_cpu] and observed_nice == 15,
    "scientific_module_entered": False,
}
print(json.dumps(observation, allow_nan=False), flush=True)
if not observation["affinity_and_nice_verified"]:
    raise RuntimeError("Single CPU affinity or nice15 was not enforced")

import runpy
source = Path(sys.argv[1]).resolve(strict=True)
if sys.argv[2] not in ("admit_quality.py", "run_quality.py"):
    raise ValueError("Frozen admission/science target required")
script = source / sys.argv[2]
sys.path.insert(0, str(source))
sys.argv = [str(script), *sys.argv[3:]]
runpy.run_path(str(script), run_name="__main__")
