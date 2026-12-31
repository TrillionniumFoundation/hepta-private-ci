"""Run the frozen finite R18 panel and save complete numeric observations."""

import argparse
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import warnings

import numpy as np
import scipy
from scipy.integrate import IntegrationWarning, solve_bvp

from resolvent_reference import PhysicalModel, PositiveResolvent


def independent_bvp(model, q, points):
    m = model
    right = max(points) + 30 / m.alpha
    grid = np.linspace(0, right, 401)
    root = (m.beta - math.sqrt(m.beta**2+4*m.diffusion*m.scale*q))/(2*m.diffusion)
    initial = np.vstack([np.exp(root*grid), root*np.exp(root*grid)])
    def equation(x, y):
        clock = m.scale*(1+m.theta*np.exp(-m.alpha*x))
        return np.vstack([y[1], (m.beta*y[1]+q*clock*y[0])/m.diffusion])
    result = solve_bvp(equation, lambda a, b: np.array([a[0]-1, b[1]-root*b[0]]),
                       grid, initial, tol=2e-10, max_nodes=20000)
    if not result.success:
        raise ArithmeticError(f"independent BVP failed: {result.message}")
    return result.sol(np.array(points))[0], int(result.x.size)


def qualify(protocol):
    rows, kernel_rows, age_rows, stress_rows = [], [], [], []
    for index, values in enumerate(protocol["cases"]):
        m = PhysicalModel(*values[:7])
        q = values[7]
        op = PositiveResolvent(m, q)
        points = protocol["active_sources"]
        reference, nodes = independent_bvp(m, q, points)
        for x, bvp in zip(points, reference, strict=True):
            killed = op.killed_apply(x, lambda y: 1.0)
            predicted = -math.expm1(op.log_laplace(x))/q
            complete = op.apply_active(x, lambda y: 1.0, lambda z: 1.0)
            step = 1e-4
            f = lambda y: op.killed_kernel(x, y)/m.clock(y)
            flux = m.diffusion*(48*f(step)-36*f(2*step)+16*f(3*step)-3*f(4*step))/(12*step)
            rows.append({
                "case": index, "x": x, "parameters": asdict(m), "q": q,
                "laplace": op.laplace(x), "independent_bvp": float(bvp),
                "bvp_nodes": nodes, "independent_bvp_absolute": abs(op.laplace(x)-bvp),
                "killed_integral": killed, "killed_identity": predicted,
                "relative_killed_mass": abs(killed-predicted)/max(predicted, 1e-300),
                "full_integral": complete, "relative_mass": abs(q*complete-1),
                "boundary_flux": flux, "boundary_flux_absolute": abs(flux-op.laplace(x)),
                "special_b": op.b,
            })
            for y in protocol["kernel_targets"]:
                k = op.killed_kernel(x, y)
                full = op.active_kernel(x, y)
                item = {"case": index, "x": x, "y": y, "killed": k, "active": full}
                if m.theta == 0:
                    gamma = math.sqrt(m.beta*m.beta+4*m.diffusion*m.scale*q)
                    reference_kernel = m.scale/gamma*(
                        math.exp((m.beta*(x-y)-gamma*abs(x-y))/(2*m.diffusion))
                        - math.exp((m.beta*(x-y)-gamma*(x+y))/(2*m.diffusion)))
                    item["zero_clock_kernel_absolute"] = abs(k-reference_kernel)
                kernel_rows.append(item)
        for fraction in (0.0, 0.5, 0.9):
            z = fraction*m.refractory
            mass = op.apply_age(z, lambda y: 1.0, lambda t: 1.0)
            readout = op.apply_age(z, lambda y: math.exp(-y), lambda t: t/m.refractory)
            fresh = op.apply_active(m.reset, lambda y: math.exp(-y), lambda t: t/m.refractory)
            age_rows.append({"case": index, "age_fraction": fraction,
                             "relative_mass": abs(q*mass-1), "readout": readout,
                             "fresh_active_readout": fresh, "state_carry_difference": readout-fresh})
    values = protocol["large_distance_parameters"]
    large_model = PhysicalModel(*values[:7])
    large_q = values[7]
    large_op = PositiveResolvent(large_model, large_q)
    if large_model.theta != 0:
        raise ValueError("the independent large-distance reference requires theta=0")
    for x in protocol["large_distances"]:
        killed_mass = large_op.killed_apply(x, lambda y: 1.0)
        killed_exact = -math.expm1(large_op.log_laplace(x))/large_q
        full_mass = large_op.apply_active(x, lambda y: 1.0, lambda z: 1.0)
        for offset in protocol["large_target_offsets"]:
            y = x+offset
            m, gamma = large_model, large_op.gamma
            exact = m.scale/gamma*(
                math.exp((m.beta*(x-y)-gamma*abs(x-y))/(2*m.diffusion))
                - math.exp((m.beta*(x-y)-gamma*(x+y))/(2*m.diffusion)))
            actual = large_op.killed_kernel(x, y)
            stress_rows.append({
                "x": x, "y": y, "killed_kernel": actual, "closed_form_kernel": exact,
                "large_distance_kernel_absolute": abs(actual-exact),
                "killed_mass": killed_mass, "killed_mass_identity": killed_exact,
                "full_mass": full_mass,
                "large_distance_relative_mass": max(
                    abs(killed_mass/killed_exact-1), abs(large_q*full_mass-1)),
            })
    checks = {}
    for key, threshold in protocol["thresholds"].items():
        available = [float(row[key]) for row in rows+kernel_rows+age_rows+stress_rows if key in row]
        checks[key] = {"max": max(available), "threshold": threshold,
                       "pass": max(available) <= threshold, "observations": len(available)}
    checks["positive_kernels"] = {"pass": all(r["killed"] >= 0 and r["active"] >= 0
                                               for r in kernel_rows), "observations": len(kernel_rows)}
    checks["age_state_not_reset"] = {"pass": any(abs(r["state_carry_difference"]) > 1e-4
                                                   for r in age_rows)}
    invalid = []
    for label, fn in [
        ("zero_diffusion", lambda: PhysicalModel(.5, 0, 1, 1, 0, 1, .2)),
        ("theta_boundary", lambda: PhysicalModel(.5, .3, 1, 1, 1, 1, .2)),
        ("nonfinite", lambda: PhysicalModel(.5, .3, 1, math.inf, 0, 1, .2)),
        ("boolean", lambda: PhysicalModel(True, .3, 1, 1, 0, 1, .2)),
        ("nonpositive_q", lambda: PositiveResolvent(op.model, 0)),
        ("negative_distance", lambda: op.killed_kernel(-.1, 1)),
        ("age_at_exit", lambda: op.apply_age(op.model.refractory, lambda y: 1, lambda z: 1)),
    ]:
        try:
            fn()
            invalid.append({"case": label, "rejected": False})
        except ValueError:
            invalid.append({"case": label, "rejected": True})
    checks["invalid_inputs"] = {"pass": all(x["rejected"] for x in invalid), "cases": invalid}
    return {"checks": checks, "rows": rows, "kernel_rows": kernel_rows, "age_rows": age_rows,
            "large_distance_rows": stress_rows,
            "passed": all(x["pass"] for x in checks.values()), "runtime_adopted": False,
            "scope": protocol["scope"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("choose a fresh output name to preserve prior execution evidence")
    here = Path(__file__).resolve().parent
    protocol = json.loads((here/"REFERENCE_PROTOCOL.json").read_text())
    started = time.perf_counter()
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always", IntegrationWarning)
        result = qualify(protocol)
    result["warnings"] = [str(w.message) for w in captured]
    result["checks"]["no_integration_warnings"] = {"pass": not captured}
    result["passed"] = result["passed"] and not captured
    result["wall_seconds"] = time.perf_counter()-started
    result["environment"] = {"python": platform.python_version(), "numpy": np.__version__,
                             "scipy": scipy.__version__, "platform": platform.system(),
                             "machine": platform.machine()}
    result["source_sha256"] = {name: hashlib.sha256((here/name).read_bytes()).hexdigest()
                                for name in ("resolvent_reference.py", "qualify_reference.py",
                                             "REFERENCE_PROTOCOL.json")}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: result[k] for k in ("passed", "checks", "wall_seconds", "warnings")}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
