"""Frozen discrete moving-boundary law and full reverse-chain qualification."""
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import time
import warnings

import numpy as np
import scipy
from scipy.linalg import solve_banded


HERE = Path(__file__).resolve().parent
BETA = .004/1.3
HORIZON, BOUNDARY_LOSS = 3., .01
BASE_THETA = np.array([
    -1., 1.5, 3., -2.,
    12., -6., 9., 15., 3., -12., -9., 6., 12., 6., -3., 9.,
    1., -.5, 1.5, -2., .25, 1., .5, 1.25, -1., 1.5, -.75, 2.,
    .15, -.10, .20, .05, .25, -.40, .70, 1.10, -2., 3., -2., 4.])
PARAMETER_BLOCKS = {
    "input_bias": [0, 2], "input_amplitude": [2, 4],
    "dimensionless_direct_weights": [4, 16],
    "dimensionless_boundary_weights": [16, 28],
    "physical_boundary_level_weights": [28, 32],
    "dimensionless_boundary_bias": [32, 34], "boundary_decay": [34, 36],
    "initial_scaled_log_boundary": [36, 38], "initial_forced_input": [38, 40]}


def load_fixed_dynamics():
    source = HERE.parent/"dynamic_flux_qualification"/"study.py"
    spec = importlib.util.spec_from_file_location("fixed_dynamic_qualification", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def boundary_target(t):
    return np.array([.5, -.25])+np.sin(t)*np.array([.2, .15])


def parameters(theta):
    if theta.shape != (40,) or not np.isfinite(theta).all():
        raise ValueError("Require forty finite physical-coordinate parameters")
    if np.any(theta[34:36] <= 0):
        raise ValueError("Boundary decay must stay positive")
    return (theta[:2], theta[2:4], theta[4:16].reshape(2, 6),
            theta[16:28].reshape(2, 6), theta[28:32].reshape(2, 2),
            theta[32:34], theta[34:36])


def forward(theta, geo, base, dt=.01, save_tape=False, save_history=False):
    bias, amplitude, direct, boundary, level, boundary_bias, decay = parameters(theta)
    if np.max(dt*decay) >= 1:
        raise ValueError("Fixed explicit boundary-filter step requires dt*gamma<1")
    active, age, initial_active_u, initial_age_u = base.initial_state(geo, dt, theta[38:40])
    scaled_boundary = theta[36:38].copy()
    steps = int(round(HORIZON/dt))
    output, boundary_path, velocity_path, inputs, events, tape = [], [], [], [], [], []
    active_history, age_history = [], []
    loss, mass_error, coordinate_error = 0., 0., 0.
    minimum_state = min(float(active.min()), float(age.min()))
    minimum_rate = float("inf")
    for n in range(steps):
        t = n*dt
        y = base.observe(active, age, geo)
        wave = np.sin(2*np.pi*t/1.7)
        step = np.array([4., -3.]) if n >= round(1.3/dt) else np.zeros(2)
        drive = bias+amplitude*wave+step
        velocity = -decay*scaled_boundary+boundary_bias+boundary@y.ravel()
        u = drive+direct@y.ravel()+(np.eye(2)-level)@scaled_boundary+velocity
        # Independent evaluation of the physical-coordinate identity, not an alternate dynamics.
        physical_ell, physical_ell_dot = BETA*scaled_boundary, BETA*velocity
        physical_input = (.48-BETA*drive-BETA*direct@y.ravel()
                          +level@physical_ell-physical_ell-physical_ell_dot)
        coordinate_error = max(coordinate_error, float(np.max(abs(physical_input-(.48-BETA*u)))))
        loss += .5*dt*(np.sum((y-base.target(t))**2)
                        +BOUNDARY_LOSS*np.sum((scaled_boundary-boundary_target(t))**2))
        next_active, next_age, event, cells = [], [], [], []
        for i in range(2):
            up, down, up_u, down_u = base.rates(u[i], geo)
            v = solve_banded((1, 1), base.bands(up, down, dt), active[i])
            e = dt*down[0]*v[0]
            next_active.append(v+geo["reset"]*age[i, 0])
            next_age.append(np.r_[age[i, 1:], e])
            event.append(e)
            minimum_rate = min(minimum_rate, float(up.min()), float(down.min()))
            if save_tape:
                cells.append((v, up, down, up_u, down_u))
        if save_tape:
            tape.append((y, wave, scaled_boundary.copy(), cells))
        if save_history:
            active_history.append(active.copy())
            age_history.append(age.copy())
        output.append(y)
        boundary_path.append(scaled_boundary.copy())
        velocity_path.append(velocity)
        inputs.append(u)
        events.append(event)
        active, age = np.array(next_active), np.array(next_age)
        scaled_boundary = scaled_boundary+dt*velocity
        mass_error = max(mass_error, float(np.max(abs(active.sum(axis=1)+age.sum(axis=1)-1))))
        minimum_state = min(minimum_state, float(active.min()), float(age.min()))
    output.append(base.observe(active, age, geo))
    boundary_path.append(scaled_boundary.copy())
    if save_history:
        active_history.append(active.copy())
        age_history.append(age.copy())
    loss += .5*(np.sum((output[-1]-base.target(HORIZON))**2)
                +BOUNDARY_LOSS*np.sum((scaled_boundary-boundary_target(HORIZON))**2))
    return {"loss": float(loss), "output": np.array(output),
            "scaled_log_boundary": np.array(boundary_path),
            "scaled_log_boundary_velocity": np.array(velocity_path),
            "input": np.array(inputs), "event": np.array(events),
            "final_active": active, "final_age": age,
            "active_history": np.array(active_history), "age_history": np.array(age_history),
            "initial_active_u": initial_active_u, "initial_age_u": initial_age_u,
            "tape": tape, "mass_error": mass_error, "minimum_state": minimum_state,
            "minimum_rate": minimum_rate, "coordinate_identity_error": coordinate_error}


def adjoint(theta, geo, base, run, dt=.01, omit_wall_velocity=False,
            omit_level_state_credit=False):
    _, _, direct, boundary, level, _, decay = parameters(theta)
    active_bar, age_bar = np.zeros_like(run["final_active"]), np.zeros_like(run["final_age"])
    base.add_output_cotangent(active_bar, age_bar, run["output"][-1]-base.target(HORIZON), geo)
    scaled_boundary_bar = BOUNDARY_LOSS*(run["scaled_log_boundary"][-1]-boundary_target(HORIZON))
    gradient = np.zeros(40)
    for n in range(len(run["tape"])-1, -1, -1):
        y, wave, scaled_boundary, cells = run["tape"][n]
        old_active_bar, old_age_bar = np.zeros_like(active_bar), np.zeros_like(age_bar)
        u_bar = np.zeros(2)
        for i, (v, up, down, up_u, down_u) in enumerate(cells):
            event_bar = age_bar[i, -1]
            v_bar = active_bar[i].copy()
            v_bar[0] += dt*down[0]*event_bar
            old_active_bar[i] = solve_banded((1, 1), base.bands(up, down, dt, transpose=True), v_bar)
            old_age_bar[i, 0] = geo["reset"]@active_bar[i]
            old_age_bar[i, 1:] = age_bar[i, :-1]
            u_bar[i] = dt*(old_active_bar[i]@base.killed_apply(v, up_u, down_u)
                           +event_bar*down_u[0]*v[0])
        velocity_bar = dt*scaled_boundary_bar
        if not omit_wall_velocity:
            velocity_bar = velocity_bar+u_bar
        old_boundary_bar = scaled_boundary_bar-decay*velocity_bar
        if not omit_level_state_credit:
            old_boundary_bar += (np.eye(2)-level).T@u_bar
        old_boundary_bar += dt*BOUNDARY_LOSS*(scaled_boundary-boundary_target(n*dt))
        gradient[:2] += u_bar
        gradient[2:4] += wave*u_bar
        gradient[4:16] += np.outer(u_bar, y.ravel()).ravel()
        gradient[16:28] += np.outer(velocity_bar, y.ravel()).ravel()
        gradient[28:32] -= np.outer(u_bar, scaled_boundary).ravel()
        gradient[32:34] += velocity_bar
        gradient[34:36] -= velocity_bar*scaled_boundary
        output_bar = dt*(y-base.target(n*dt))
        output_bar += (direct.T@u_bar+boundary.T@velocity_bar).reshape(2, 3)
        base.add_output_cotangent(old_active_bar, old_age_bar, output_bar, geo)
        active_bar, age_bar, scaled_boundary_bar = old_active_bar, old_age_bar, old_boundary_bar
    gradient[36:38] = scaled_boundary_bar
    gradient[38:40] = np.sum(active_bar*run["initial_active_u"], axis=1)
    gradient[38:40] += np.sum(age_bar*run["initial_age_u"], axis=1)
    return gradient


def main():
    started = time.perf_counter()
    if (HERE/"results.json").exists() or (HERE/"arrays.npz").exists():
        raise FileExistsError("Scientific output already exists; no overwrite or silent retry")
    seal = json.loads((HERE/"SOURCE_SEAL.json").read_text())
    for relative, expected in seal["sha256"].items():
        if hashlib.sha256((HERE/relative).read_bytes()).hexdigest() != expected:
            raise ArithmeticError("Source identity mismatch: "+relative)
    base = load_fixed_dynamics()
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        geo = base.geometry()
        primary = forward(BASE_THETA, geo, base, save_tape=True, save_history=True)
        gradients = np.array([
            adjoint(BASE_THETA, geo, base, primary),
            adjoint(BASE_THETA, geo, base, primary, omit_wall_velocity=True),
            adjoint(BASE_THETA, geo, base, primary, omit_level_state_credit=True)])
        finite_differences, fd_losses = [], []
        for step in [1e-3, 1e-4, 1e-5]:
            vector, losses = [], []
            for j in range(len(BASE_THETA)):
                direction = np.zeros_like(BASE_THETA)
                direction[j] = step
                plus = forward(BASE_THETA+direction, geo, base)["loss"]
                minus = forward(BASE_THETA-direction, geo, base)["loss"]
                vector.append((plus-minus)/(2*step))
                losses.append([plus, minus])
            finite_differences.append(vector)
            fd_losses.append(losses)
        finite_differences = np.array(finite_differences)
        refined = [primary, forward(BASE_THETA, geo, base, .005),
                   forward(BASE_THETA, geo, base, .0025)]
        refinement = []
        for left, right in [(0, 1), (1, 2), (0, 2)]:
            a, b = refined[left], refined[right]
            record = {"left_dt": .01/2**left, "right_dt": .01/2**right,
                      "count_max_abs": float(np.max(abs(a["event"].sum(axis=0)-b["event"].sum(axis=0)))),
                      "loss_abs": abs(a["loss"]-b["loss"])}
            for key in ["output", "scaled_log_boundary"]:
                record[key+"_common_max_abs"] = float(np.max(abs(a[key][::2**left]-b[key][::2**right])))
            refinement.append(record)
    arrays = {"theta": BASE_THETA, "gradient_full_omitvelocity_omitlevel": gradients,
              "fd_steps": np.array([1e-3, 1e-4, 1e-5]), "fd_gradients": finite_differences,
              "fd_losses": np.array(fd_losses), "x": geo["x"], "force": geo["force"],
              "reward": geo["reward"], "reset": geo["reset"],
              "primary_active_history": primary["active_history"],
              "primary_age_history": primary["age_history"]}
    for index, run in enumerate(refined):
        for key in ["output", "scaled_log_boundary", "scaled_log_boundary_velocity", "input",
                    "event", "final_active", "final_age", "initial_active_u", "initial_age_u"]:
            arrays[f"grid{index}_{key}"] = run[key]
    np.savez_compressed(HERE/"arrays.npz", **arrays)
    error = abs(gradients[0]-finite_differences[1])
    negative_errors = np.max(abs(gradients[1:]-finite_differences[1]), axis=1)
    motion = float(np.max(abs(BETA*(primary["scaled_log_boundary"]-BASE_THETA[36:38]))))
    all_output = np.concatenate([run["output"].reshape(-1) for run in refined])
    all_boundary = np.concatenate([np.exp(BETA*run["scaled_log_boundary"]).reshape(-1) for run in refined])
    gates = {
        "mass_conservation": max(run["mass_error"] for run in refined) <= 1e-10,
        "state_and_rate_nonnegative": min(run["minimum_state"] for run in refined) >= -1e-13
            and min(run["minimum_rate"] for run in refined) >= 0,
        "bounded_observations": bool(np.isfinite(all_output).all()
                                     and np.min(all_output) >= -1e-13 and np.max(all_output) <= 1+1e-13),
        "strictly_positive_finite_boundary": bool(np.isfinite(all_boundary).all() and np.min(all_boundary) > 0),
        "physical_coordinate_identity": max(run["coordinate_identity_error"] for run in refined) <= 5e-15,
        "nontrivial_boundary_motion": motion >= 1e-4,
        "all_forty_gradients": bool(np.max(error) <= 1e-6),
        "missing_velocity_detected": bool(negative_errors[0] >= 1e-7),
        "missing_level_state_credit_detected": bool(negative_errors[1] >= 1e-7)}
    results = {
        "model": "AC boundary controller with implicit positive relative diffusion and delayed reset",
        "cpu": True, "training_steps": 0, "parameter_blocks": PARAMETER_BLOCKS,
        "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
        "source_seal": seal, "beta": BETA, "horizon": HORIZON, "active_nodes": 104,
        "physical_model": {"direct_J": "-beta * dimensionless_direct_weights",
                           "boundary_K": "beta * dimensionless_boundary_weights",
                           "log_boundary": "beta * scaled_log_boundary",
                           "physical_leak": 1., "physical_rest_anchor": 0., "boundary_reference": 0.},
        "primary_loss": primary["loss"], "gates": gates, "all_primary_gates_pass": bool(all(gates.values())),
        "primary_gradient_max_abs_error": float(np.max(error)),
        "gradient_max_abs_errors_by_fd_step": np.max(abs(finite_differences-gradients[0]), axis=1).tolist(),
        "negative_control_max_abs_errors": negative_errors.tolist(),
        "physical_log_boundary_max_motion": motion,
        "physical_log_boundary_max_speed": float(BETA*np.max(abs(primary["scaled_log_boundary_velocity"]))),
        "physical_boundary_range": [float(all_boundary.min()), float(all_boundary.max())],
        "coordinate_identity_max_abs_error": max(run["coordinate_identity_error"] for run in refined),
        "mass_error": max(run["mass_error"] for run in refined),
        "minimum_state": min(run["minimum_state"] for run in refined),
        "minimum_rate": min(run["minimum_rate"] for run in refined),
        "input_range": [float(min(run["input"].min() for run in refined)),
                        float(max(run["input"].max() for run in refined))],
        "refinement": refinement, "refined_losses": [run["loss"] for run in refined],
        "minimum_raw_equity": geo["minimum_raw_equity"],
        "reward_rounding_clip_count": geo["reward_rounding_clip_count"],
        "warnings": [{"category": w.category.__name__, "message": str(w.message)} for w in captured],
        "arrays_sha256": hashlib.sha256((HERE/"arrays.npz").read_bytes()).hexdigest(),
        "arrays_bytes": (HERE/"arrays.npz").stat().st_size,
        "main_seconds_excludes_imports_and_final_json": time.perf_counter()-started,
        "continuous_physics_or_task_advantage_certified": False}
    (HERE/"results.json").write_text(json.dumps(results, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"all_primary_gates_pass": results["all_primary_gates_pass"],
                      "gates": gates, "gradient_error": results["primary_gradient_max_abs_error"],
                      "seconds": results["main_seconds_excludes_imports_and_final_json"]}), flush=True)


if __name__ == "__main__":
    main()
