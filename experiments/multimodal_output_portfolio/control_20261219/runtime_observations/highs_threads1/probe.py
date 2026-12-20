"""One fresh-process HiGHS threads=1 diagnostic; exactly one tiny LP."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import time
import warnings

def threads():
    return len(list(Path("/proc/self/task").iterdir()))

snapshots = {"before_import": threads()}
row = next(x for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
group = Path("/sys/fs/cgroup") / row.split("::", 1)[1].lstrip("/")
limits = {name: (group / name).read_text().strip() for name in ("memory.max", "cpu.max")}
assert limits["memory.max"] == "2147483648"
quota, period = map(int, limits["cpu.max"].split())
assert quota == period
import numpy as np
import scipy
from scipy.optimize import linprog
snapshots["after_import"] = threads()
assert scipy.__version__ == "1.16.3"
source_identities = {
    "/usr/lib/python3/dist-packages/scipy/optimize/_linprog_highs.py":
        "e3dd49b7bf9809018a3346109d681d32961854a67cb4100f0c509d5fdfb5bc63",
    "/usr/lib/python3/dist-packages/scipy/optimize/_highspy/_highs_wrapper.py":
        "c15a943a0985bf716d84b93719d0b2f572e698373655ab0258614b4b2ab67303",
}
for path, expected in source_identities.items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected
options = {
    "threads": 1,
    "presolve": False,
    "disp": True,
    "time_limit": 20.0,
    "primal_feasibility_tolerance": 1e-9,
    "dual_feasibility_tolerance": 1e-9,
}
warnings.simplefilter("always")
snapshots["before_solve"] = threads()
print("HEPTA_HIGHS_THREAD_PROBE_BEFORE=" + json.dumps({
    "native_threads": snapshots, "resource_limits": limits, "options": options,
}, sort_keys=True), flush=True)
wall, cpu = time.monotonic(), time.process_time()
result = linprog([-1.0, -2.0], A_ub=[[1.0, 1.0], [1.0, 3.0]],
                 b_ub=[3.0, 5.0], bounds=(0.0, None),
                 method="highs-ds", options=options)
snapshots["after_solve"] = threads()
record = {
    "schema": "hepta-highs-one-thread-probe.v1",
    "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
    "source_sha256": source_identities, "solver_calls": 1,
    "resource_limits": limits,
    "thread_environment": {name: os.environ.get(name) for name in
        ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
         "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS")},
    "options": options, "native_threads": snapshots,
    "lp": {"c": [-1, -2], "A_ub": [[1, 1], [1, 3]], "b_ub": [3, 5],
           "expected_x": [2, 1], "expected_objective": -4},
    "result": {"success": bool(result.success), "status": int(result.status),
               "message": result.message, "x": result.x.tolist() if result.x is not None else None,
               "objective": float(result.fun) if result.fun is not None else None,
               "iterations": int(result.nit)},
    "wall_seconds": time.monotonic() - wall, "cpu_seconds": time.process_time() - cpu,
    "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    "single_native_thread_observed_before_and_after": all(v == 1 for v in snapshots.values()),
    "scope": "one fresh-process tiny LP; not continuous thread monitoring or a rerun of calibration",
}
print("HEPTA_HIGHS_THREAD_PROBE_RESULT=" + json.dumps(record, sort_keys=True), flush=True)
assert result.success and np.allclose(result.x, [2., 1.], rtol=0, atol=1e-12)
assert abs(result.fun + 4) <= 1e-12
assert record["single_native_thread_observed_before_and_after"]
