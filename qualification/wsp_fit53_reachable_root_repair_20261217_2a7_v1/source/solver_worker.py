#!/usr/bin/env python3
"""One fixed SLSQP call; parent enforces 60s, global supervisor CPU/RSS caps."""
import argparse
import json
import os
import resource
import sys
import time
from pathlib import Path
import numpy as np
import scipy
from scipy.optimize import minimize
from joint_curvature_compiler import (
    load_problem, numerical_functions, write_json, canonical,
)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--directory", required=True)
    ap.add_argument("--profile", required=True)
    a = ap.parse_args()
    out = Path(a.directory)
    # One process, all BLAS threads fixed to one by the frozen supervisor.
    began, cpu = time.monotonic(), time.process_time()
    from tensor_io import active_profile
    profile = active_profile()
    expected = json.loads(Path(a.profile).read_bytes())
    if profile != expected:
        raise ValueError("worker numerical profile differs from frozen preflight")
    write_json(out/"SOLVER_NUMERIC_PROFILE.json", profile)
    p = load_problem(out)
    f, jac, con, cjac = numerical_functions(p)
    ncall = {"callback": 0}
    with (out / "SOLVER_STARTED.json").open("x") as stream:
        json.dump({"pid": os.getpid(), "solver_calls": 1,
                   "scipy": scipy.__version__, "numpy": np.__version__,
                   "method": "SLSQP", "maxiter": 200, "ftol": 1e-12,
                   "jacobian": "explicit analytic", "warm_start": "fixed initial robust; no preceding iterate restart"},
                  stream, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    log = (out / "ITERATIONS.jsonl").open("x")
    def callback(x):
        ncall["callback"] += 1
        row = {"iteration": ncall["callback"], "objective": f(x),
               "min_numeric_constraint": float(np.min(con(x))),
               "wall_seconds": time.monotonic() - began}
        log.write(canonical(row).decode() + "\n")
        log.flush()
        os.fsync(log.fileno())
        # This is a partial diagnostic only, not a candidate or a second solve.
        with (out / "LAST_ITERATE.npz").open("wb") as handle:
            np.savez_compressed(handle, x=np.asarray(x), theta=p["reference"] + x)
    try:
        r = minimize(f, np.zeros(196), jac=jac, method="SLSQP",
                     constraints=[{"type": "ineq", "fun": con, "jac": cjac}],
                     callback=callback,
                     options={"maxiter": 200, "ftol": 1e-12, "disp": False})
        multipliers = getattr(r, "multipliers", np.empty(0))
        with (out / "SOLVER_OUTPUT.npz").open("xb") as handle:
            np.savez_compressed(handle, x=np.asarray(r.x),
                                theta=p["reference"] + r.x,
                                multipliers=np.asarray(multipliers),
                                reference=p["reference"], parent=p["parent"])
        report = {
            "success": bool(r.success), "status": int(r.status), "message": str(r.message),
            "iterations": int(r.nit), "function_evaluations": int(r.nfev),
            "jacobian_evaluations": int(r.njev), "solver_calls": 1,
            "objective_numeric": float(r.fun),
            "min_numeric_constraint": float(np.min(con(r.x))),
            "wall_seconds": time.monotonic()-began,
            "cpu_seconds": time.process_time()-cpu,
            "maxrss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "multipliers_count": len(multipliers),
            "multipliers_role": "QP approximations; any nonnegative subset needs exact validation",
        }
        write_json(out / "SOLVER_RESULT.json", report)
        print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
    finally:
        log.close()

if __name__ == "__main__":
    main()
