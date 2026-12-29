"""Bounded manufactured NDU-HJB study; no user data, model, or target inputs.

Two declared risk models, full-rank two-noise stencil, positive bilinear
periodic interpolation. Saved arrays are actual numerical final outputs.
This is a numerical validation of conditional mathematics, not training.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import resource
import sys
import time
import numpy as np

PROFILE = "ndu.multinoise.manufactured.periodic.v2"
PREDECESSOR_SOURCE = {"bytes": 10901, "sha256": "932c29165deb9ed30922311edb5834661bd947a272ae40e4b2d1c1eff308e0c3"}
T = 1.0
BETA = 0.2
KAPPA = 0.1
NU = 0.7
GAMMA = 0.3
AMPLITUDE = 0.2
CENTER = 0.1
M = 2
ROOT_STEPS = 48
GLOBAL_NS = (8, 16, 32, 64)
LOCAL_NS = (8, 16, 32, 64, 128)
ACTIONS = (
    ((0.12, -0.08), ((0.7, 0.2), (0.1, 0.6)), 0.0),
    ((-0.09, 0.11), ((0.5, -0.15), (0.2, 0.8)), 0.04),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def put_json(path, value):
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if path.read_bytes() != data:
        raise OSError("Complete JSON original readback differs")
    return {"path": path.name, "bytes": len(data), "sha256": digest(data)}


def risk(z, kind):
    if kind == "component":
        return np.sum(np.tanh(z) ** 2, axis=0)
    if kind == "radial":
        return np.tanh(np.sqrt(np.sum(z * z, axis=0))) ** 2
    raise ValueError("Fixed risk model")


def exact(t, x, y):
    a = AMPLITUDE * math.exp(-GAMMA * (T - t))
    osc = np.cos(x) + 0.5 * np.sin(y)
    u = CENTER + a * osc
    return u, GAMMA * a * osc, -a * np.sin(x), 0.5 * a * np.cos(y), -a * np.cos(x), -0.5 * a * np.sin(y)


def running(t, x, y, action, kind):
    b, sigma, gap = action
    u, ut, ux, uy, uxx, uyy = exact(t, x, y)
    s = np.asarray(sigma, dtype=np.float64)
    z = np.stack((s[0, 0] * ux + s[1, 0] * uy, s[0, 1] * ux + s[1, 1] * uy))
    generator = b[0] * ux + b[1] * uy + 0.5 * (np.sum(s[0] ** 2) * uxx + np.sum(s[1] ** 2) * uyy)
    # This is a fixed external function of t,x,y,a, not a function of solver Y/Z.
    return -ut - generator + BETA * u + KAPPA * u ** 3 + NU * risk(z, kind) - gap


def inverse(rhs, h, beta=BETA, kappa=KAPPA):
    bound = np.abs(rhs) / (1.0 + beta * h)
    lo, hi = -bound, bound
    for _ in range(ROOT_STEPS):
        mid = (lo + hi) * 0.5
        fmid = (1.0 + beta * h) * mid + kappa * h * (mid * mid * mid)
        choose = fmid < rhs
        lo = np.where(choose, mid, lo)
        hi = np.where(choose, hi, mid)
    root = (lo + hi) * 0.5
    residual = float(np.max(np.abs((1.0 + beta * h) * root + kappa * h * root ** 3 - rhs)))
    return root, residual, float(np.max(hi - lo))


def step_from_children(children, ell, h, kind, nu=NU):
    z = np.stack([(children[2 * j] - children[2 * j + 1]) / (2.0 * math.sqrt(M * h)) for j in range(M)])
    rhs = sum(children) / (2.0 * M) + h * ell - nu * h * risk(z, kind)
    return inverse(rhs, h)


def periodic(values, shift, dx):
    rx, ry = shift[0] / dx, shift[1] / dx
    ix, iy = math.floor(rx), math.floor(ry)
    wx, wy = rx - ix, ry - iy
    if not (0.0 <= wx < 1.0 and 0.0 <= wy < 1.0):
        raise ValueError("Nonnegative interpolation weights")
    return ((1.0 - wx) * (1.0 - wy) * np.roll(values, (-ix, -iy), (0, 1))
            + wx * (1.0 - wy) * np.roll(values, (-ix - 1, -iy), (0, 1))
            + (1.0 - wx) * wy * np.roll(values, (-ix, -iy - 1), (0, 1))
            + wx * wy * np.roll(values, (-ix - 1, -iy - 1), (0, 1)))


def children_at(values, x, y, t, h, action, dx=None):
    b, sigma, _ = action
    out = []
    for j in range(M):
        for sign in (1, -1):
            shift = (b[0] * h + sign * sigma[0][j] * math.sqrt(M * h),
                     b[1] * h + sign * sigma[1][j] * math.sqrt(M * h))
            out.append(exact(t + h, x + shift[0], y + shift[1])[0] if values is None else periodic(values, shift, dx))
    return tuple(out)


def local_errors(kind):
    points = np.arange(64, dtype=np.float64) * (2.0 * math.pi / 64)
    x, y = np.meshgrid(points, points, indexing="ij")
    t = 0.25
    truth = exact(t, x, y)[0]
    rows = []
    for n in LOCAL_NS:
        h = T / n
        returned = []
        residuals = []
        for a in ACTIONS:
            r, residual, width = step_from_children(children_at(None, x, y, t, h, a), running(t, x, y, a, kind), h, kind)
            returned.append(r)
            residuals.append((residual, width))
        got = np.maximum.reduce(returned)
        error = float(np.max(np.abs(got - truth)))
        rows.append({"n": n, "h": h, "linf_one_step_error": error, "root_residual_max": max(r[0] for r in residuals), "root_bracket_width_max": max(r[1] for r in residuals)})
    for i in range(1, len(rows)):
        rows[i]["coarse_fine_ratio"] = rows[i - 1]["linf_one_step_error"] / rows[i]["linf_one_step_error"]
    return rows


def global_run(kind, n, out):
    h, size = T / n, 4 * n
    dx = 2.0 * math.pi / size
    coords = np.arange(size, dtype=np.float64) * dx
    x, y = np.meshgrid(coords, coords, indexing="ij")
    values = exact(T, x, y)[0]
    max_residual = 0.0
    max_width = 0.0
    min_value, max_value = float(values.min()), float(values.max())
    action1_cells_total = 0
    started = time.monotonic()
    for k in range(n - 1, -1, -1):
        t = k * h
        roots = []
        for a in ACTIONS:
            root, residual, width = step_from_children(children_at(values, x, y, t, h, a, dx), running(t, x, y, a, kind), h, kind)
            max_residual = max(max_residual, residual)
            max_width = max(max_width, width)
            roots.append(root)
        action1_cells_total += int(np.count_nonzero(roots[1] > roots[0]))
        values = np.maximum(roots[0], roots[1])
        if not np.isfinite(values).all():
            raise ValueError("Nonfinite numerical return")
        min_value, max_value = min(min_value, float(values.min())), max(max_value, float(values.max()))
    truth = exact(0.0, x, y)[0]
    error = values - truth
    name = f"final_{kind}_{n}.npz"
    path = out / name
    with path.open("xb") as f:
        np.savez(f, numerical=np.asarray(values, dtype="<f8"), reference=np.asarray(truth, dtype="<f8"), coordinates=np.asarray(coords, dtype="<f8"))
        f.flush()
        os.fsync(f.fileno())
    data = path.read_bytes()
    return {"kind": kind, "n": n, "grid_side": size, "h": h, "dx": dx,
            "linf_error": float(np.max(np.abs(error))), "rms_error": float(np.sqrt(np.mean(error * error))),
            "cfl_left": NU * NU * M * h, "cfl_right": 27.0 / 16.0,
            "root_residual_max": max_residual, "root_bracket_width_max": max_width,
            "value_min": min_value, "value_max": max_value,
            "action1_cells_total": action1_cells_total, "seconds": time.monotonic() - started,
            "saved_arrays": {"path": name, "bytes": len(data), "sha256": digest(data)},
            "space_and_time_refined_together": True}


def outside_step_example(kind):
    h = 1.0
    rstar = math.atanh(1.0 / math.sqrt(3.0))
    c = (np.asarray(math.sqrt(M * h) * rstar), np.asarray(-math.sqrt(M * h) * rstar), np.asarray(0.0), np.asarray(0.0))
    baseline, _, _ = step_from_children(c, np.asarray(0.0), h, kind, nu=1.0)
    edited = (c[0] + 1e-5, *c[1:])
    changed, _, _ = step_from_children(edited, np.asarray(0.0), h, kind, nu=1.0)
    return {"kind": kind, "h": h, "nu": 1.0, "cfl_left": 2.0, "cfl_right": 27.0 / 16.0,
            "increased_child": 0, "child_increment": 1e-5, "root_change": float(changed - baseline),
            "negative_change_demonstrates_failure": bool(changed < baseline)}


def main():
    if len(sys.argv) != 2:
        raise ValueError("One explicitly owned new output directory")
    out = Path(sys.argv[1]).resolve()
    out.mkdir(exist_ok=False)
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (220, 230))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 * 1024, 64 * 1024 * 1024))
    plan = {"profile": PROFILE, "risk_models": ["component", "radial"], "global_n": GLOBAL_NS, "local_n": LOCAL_NS,
            "grid_side": "4*n", "root_bisections": ROOT_STEPS, "actions": ACTIONS,
            "beta": BETA, "kappa": KAPPA, "nu": NU, "m": M,
            "target_or_model_inputs": 0, "predecessor_source": PREDECESSOR_SOURCE,
            "CPU_soft_hard_seconds": [220, 230], "external_normal_wall_cap_seconds": 240,
            "limits_are_upper_bounds_not_completion_guarantees": True,
            "planned_scalar_bisection_updates": {"global": 920125440, "local": 3932160, "outside": 192, "total": 924057792},
            "each_risk_kind_has_its_own_fixed_external_forcing": True, "source_file": {"bytes": Path(__file__).stat().st_size, "sha256": digest(Path(__file__).read_bytes())},
            "predeclared_checks": ["all finite and original files retained", "root residual <=1e-12", "finest global Linf < coarsest Linf /4", "last local ratio in[3,5]", "outside-CFL increased child decreases root"]}
    rows, local_rows, negative = [], {}, []
    completed_return_files, pending_original = [], None
    stage = "plan"

    def retain_completed(name, value):
        nonlocal pending_original
        # An already-returned value is retained before a subsequent numerical entry.
        pending_original = {"path": name, "value": value}
        receipt = put_json(out / name, value)
        completed_return_files.append(receipt)
        pending_original = None
        return receipt

    try:
        put_json(out / "PLAN.json", plan)
        for kind in ("component", "radial"):
            stage = "local:" + kind
            local_rows[kind] = local_errors(kind)
            retain_completed(f"LOCAL_{kind}.original.json", local_rows[kind])
            stage = "outside:" + kind
            outside = outside_step_example(kind)
            negative.append(outside)
            retain_completed(f"OUTSIDE_{kind}.original.json", outside)
            for n in GLOBAL_NS:
                stage = f"global:{kind}:{n}"
                row = global_run(kind, n, out)
                rows.append(row)
                retain_completed(f"ROW_{kind}_{n}.json", row)
                print(json.dumps({"completed": [kind, n], "linf": row["linf_error"], "seconds": row["seconds"]}), flush=True)
        stage = "final_checks"
        if len(completed_return_files) != 12 or pending_original is not None:
            raise RuntimeError("All twelve original local/outside/global returns required")
        checks = []
        for kind in ("component", "radial"):
            r = [x for x in rows if x["kind"] == kind]
            checks.extend([{"name": kind + ":global_refinement", "passed": r[-1]["linf_error"] < r[0]["linf_error"] / 4.0},
                           {"name": kind + ":local_second_order", "passed": 3.0 <= local_rows[kind][-1]["coarse_fine_ratio"] <= 5.0}])
        checks.extend([{"name": "root_residuals", "passed": max([r["root_residual_max"] for r in rows] + [r["root_residual_max"] for rs in local_rows.values() for r in rs]) <= 1e-12},
                       {"name": "outside_CFL_not_monotone", "passed": all(x["negative_change_demonstrates_failure"] for x in negative)}])
        result = {"profile": PROFILE, "passed": all(x["passed"] for x in checks), "checks": checks,
                  "global": rows, "local": local_rows, "outside_CFL": negative,
                  "completed_return_files": completed_return_files,
                  "predecessor_source": PREDECESSOR_SOURCE,
                  "F64_root_width_and_residual_are_not_directed_real_enclosures": True,
                  "wall_seconds": time.monotonic() - started, "peak_rss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "numpy_version": np.__version__, "python_version": sys.version,
                  "model_target_encoder_native_calls": 0,
                  "scope": "Manufactured bounded periodic PDE; actual F64 finite results, no general IEEE proof or model quality claim."}
        put_json(out / "RESULT.json", result)
        print(json.dumps({"complete": True, "passed": result["passed"], "rows": len(rows), "seconds": result["wall_seconds"]}), flush=True)
        if not result["passed"]:
            raise RuntimeError("Predeclared numerical check failed; complete results retained")
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "stage": stage,
                   "complete_global_rows": len(rows), "complete_local_kinds": sorted(local_rows),
                   "complete_outside_returns": len(negative), "global": rows, "local": local_rows,
                   "outside_CFL": negative, "completed_return_files": completed_return_files,
                   "pending_original": pending_original, "prefix_not_relabelled_success": True,
                   "normal_terminal_and_file_readback_separately_required": True}
        try:
            put_json(out / "FAILURE.json", failure)
        except BaseException as retention_error:
            error.add_note("Additional failure-original retention error: " + repr(retention_error))
        raise


if __name__ == "__main__":
    main()
