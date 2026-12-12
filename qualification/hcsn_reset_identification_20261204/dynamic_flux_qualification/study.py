"""Qualification of a fixed positive delayed recurrence and its full adjoint."""
import hashlib
import importlib.util
import json
import platform
from pathlib import Path
import time
import warnings

import numpy as np
import scipy
from scipy.linalg import solve_banded


HERE = Path(__file__).resolve().parent
TOP, DIFFUSION, REFRACTORY, REFERENCE = 1.3, .004, .05, .48
HORIZON, STEP_TIME = 3., 1.3
BASE_THETA = np.array([-1., 1.5, 3., -2., 12., -6., 9., 15., 3., -12.,
                       -9., 6., 12., 6., -3., 9., -2., 4.])
TARGET = np.array([[.02, .23, .30], [.025, .20, .40]])
TARGET_WAVE = np.array([[.004, .01, -.02], [-.003, -.01, .015]])


def bernoulli_with_derivative(value):
    small = abs(value) < 1e-3
    out, derivative = np.empty_like(value), np.empty_like(value)
    z = value[small]
    out[small] = 1-z/2+z*z/12-z**4/720+z**6/30240
    derivative[small] = -.5+z/6-z**3/180+z**5/5040
    z = value[~small]
    denominator = np.expm1(z)
    out[~small] = z/denominator
    derivative[~small] = (denominator-z*(denominator+1))/denominator**2
    return out, derivative


def geometry(count=104):
    source = HERE.parent / "hx_reset_bridge" / "study.py"
    spec = importlib.util.spec_from_file_location("fixed_bridge", source)
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    cell, error = bridge.smooth_contract(.6, premium=.08)
    dx = TOP/count
    x = dx*np.arange(1, count+1)
    price = np.array([bridge.prices(cell, float(v)) for v in x])
    equity, loss = price[:, 0], price[:, 1]
    if equity.min() < -1e-10:
        raise ArithmeticError("original equity exceeds declared roundoff bound")
    clipped = np.maximum(equity, 0.)
    reward = np.column_stack([clipped/(1+clipped), loss**2/(loss**2+.03**2)])
    force = x+.1*equity+.6*loss**2/(loss**2+.03**2)
    indices = np.rint(bridge.SUPPORT/dx).astype(int)-1
    if np.max(abs(x[indices]-bridge.SUPPORT)) > 1e-12:
        raise ArithmeticError("reset locations not represented exactly")
    reset = np.zeros(count)
    reset[indices] = bridge.TRUTH
    return {"x": x, "dx": dx, "force": force, "reward": reward, "reset": reset,
            "minimum_raw_equity": float(equity.min()),
            "reward_rounding_clip_count": int(np.count_nonzero(equity < 0)),
            "contract_error": float(error)}


def rates(u, geo):
    dx = geo["dx"]
    pe = (REFERENCE-DIFFUSION/TOP*u-geo["force"])*dx/DIFFUSION
    positive, positive_prime = bernoulli_with_derivative(pe)
    negative, negative_prime = bernoulli_with_derivative(-pe)
    scale = DIFFUSION/dx**2
    up, down = scale*negative, scale*positive
    up_u = scale*negative_prime*dx/TOP
    down_u = -scale*positive_prime*dx/TOP
    up[-1], up_u[-1] = 0., 0.
    return up, down, up_u, down_u


def bands(up, down, scale, identity=1., transpose=False):
    matrix = np.zeros((3, len(up)))
    matrix[1] = identity+scale*(up+down)
    matrix[0, 1:] = -scale*(up[:-1] if transpose else down[1:])
    matrix[2, :-1] = -scale*(down[1:] if transpose else up[:-1])
    return matrix


def killed_apply(state, up, down):
    result = -(up+down)*state
    result[:-1] += down[1:]*state[1:]
    result[1:] += up[:-1]*state[:-1]
    return result


def initial_state(geo, dt, u_initial):
    delay = int(round(REFRACTORY/dt))
    if abs(delay*dt-REFRACTORY) > 1e-13:
        raise ValueError("nonintegral fixed refractory queue")
    active, age, active_u, age_u = [], [], [], []
    for u in u_initial:
        up, down, up_u, down_u = rates(u, geo)
        matrix = bands(up, down, 1., identity=0.)
        occupation = solve_banded((1, 1), matrix, geo["reset"])
        occupation_u = solve_banded((1, 1), matrix,
                                    killed_apply(occupation, up_u, down_u))
        rate = 1/(occupation.sum()+REFRACTORY+dt)
        rate_u = -rate**2*occupation_u.sum()
        active.append(rate*(occupation+dt*geo["reset"]))
        active_u.append(rate_u*(occupation+dt*geo["reset"])+rate*occupation_u)
        age.append(np.full(delay, dt*rate))
        age_u.append(np.full(delay, dt*rate_u))
    return tuple(np.array(v) for v in (active, age, active_u, age_u))


def observe(active, age, geo):
    return np.column_stack([age.sum(axis=1), active@geo["reward"]])


def target(t):
    return TARGET+np.sin(t)*TARGET_WAVE


def forward(theta, geo, dt=.01, save_tape=False):
    bias, amplitude, weights = theta[:2], theta[2:4], theta[4:16].reshape(2, 2, 3)
    active, age, initial_active_u, initial_age_u = initial_state(geo, dt, theta[16:])
    steps = int(round(HORIZON/dt))
    output, inputs, events, tape = [], [], [], []
    loss, mass_error = 0., 0.
    minimum_state = min(float(active.min()), float(age.min()))
    minimum_rate = float("inf")
    for n in range(steps):
        t = n*dt
        y = observe(active, age, geo)
        wave = np.sin(2*np.pi*t/1.7)
        step = np.array([4., -3.]) if n >= round(STEP_TIME/dt) else np.zeros(2)
        u = bias+amplitude*wave+step+np.einsum("ijc,jc->i", weights, y)
        loss += .5*dt*np.sum((y-target(t))**2)
        next_active, next_age, event, cell_tape = [], [], [], []
        for i in range(2):
            up, down, up_u, down_u = rates(u[i], geo)
            v = solve_banded((1, 1), bands(up, down, dt), active[i])
            e = dt*down[0]*v[0]
            next_active.append(v+geo["reset"]*age[i, 0])
            next_age.append(np.r_[age[i, 1:], e])
            event.append(e)
            minimum_rate = min(minimum_rate, float(up.min()), float(down.min()))
            if save_tape:
                cell_tape.append((v, up, down, up_u, down_u))
        if save_tape:
            tape.append((y, wave, cell_tape))
        output.append(y)
        inputs.append(u)
        events.append(event)
        active, age = np.array(next_active), np.array(next_age)
        mass_error = max(mass_error, float(np.max(abs(active.sum(axis=1)+age.sum(axis=1)-1))))
        minimum_state = min(minimum_state, float(active.min()), float(age.min()))
    output.append(observe(active, age, geo))
    loss += .5*np.sum((output[-1]-target(HORIZON))**2)
    return {"loss": float(loss), "output": np.array(output), "input": np.array(inputs),
            "event": np.array(events), "final_active": active, "final_age": age,
            "initial_active_u": initial_active_u, "initial_age_u": initial_age_u,
            "tape": tape, "mass_error": mass_error, "minimum_state": minimum_state,
            "minimum_rate": minimum_rate}


def add_output_cotangent(active_bar, age_bar, output_bar, geo):
    active_bar += output_bar[:, 1:]@geo["reward"].T
    age_bar += output_bar[:, 0, None]


def adjoint(theta, geo, run, dt=.01, stop_feedback=False, stop_initial=False):
    weights = theta[4:16].reshape(2, 2, 3)
    active_bar = np.zeros_like(run["final_active"])
    age_bar = np.zeros_like(run["final_age"])
    add_output_cotangent(active_bar, age_bar, run["output"][-1]-target(HORIZON), geo)
    gradient = np.zeros_like(theta)
    for n in range(len(run["tape"])-1, -1, -1):
        y, wave, cells = run["tape"][n]
        old_active_bar, old_age_bar = np.zeros_like(active_bar), np.zeros_like(age_bar)
        u_bar = np.zeros(2)
        for i, (v, up, down, up_u, down_u) in enumerate(cells):
            event_bar = age_bar[i, -1]
            v_bar = active_bar[i].copy()
            v_bar[0] += dt*down[0]*event_bar
            old_active_bar[i] = solve_banded((1, 1), bands(up, down, dt, transpose=True), v_bar)
            old_age_bar[i, 0] = geo["reset"]@active_bar[i]
            old_age_bar[i, 1:] = age_bar[i, :-1]
            u_bar[i] = dt*(old_active_bar[i]@killed_apply(v, up_u, down_u)
                           +event_bar*down_u[0]*v[0])
        gradient[:2] += u_bar
        gradient[2:4] += u_bar*wave
        gradient[4:16] += np.einsum("i,jc->ijc", u_bar, y).ravel()
        output_bar = dt*(y-target(n*dt))
        if not stop_feedback:
            output_bar += np.einsum("i,ijc->jc", u_bar, weights)
        add_output_cotangent(old_active_bar, old_age_bar, output_bar, geo)
        active_bar, age_bar = old_active_bar, old_age_bar
    if not stop_initial:
        gradient[16:] = np.sum(active_bar*run["initial_active_u"], axis=1)
        gradient[16:] += np.sum(age_bar*run["initial_age_u"], axis=1)
    return gradient


def stationary_check(geo, dt):
    active, age, _, _ = initial_state(geo, dt, BASE_THETA[16:])
    original_active, original_age = active.copy(), age.copy()
    for _ in range(100):
        for i, u in enumerate(BASE_THETA[16:]):
            up, down, _, _ = rates(u, geo)
            v = solve_banded((1, 1), bands(up, down, dt), active[i])
            e = dt*down[0]*v[0]
            active[i] = v+geo["reset"]*age[i, 0]
            age[i] = np.r_[age[i, 1:], e]
    return float(max(np.max(abs(active-original_active)), np.max(abs(age-original_age))))


def main():
    start = time.perf_counter()
    seal = json.loads((HERE/"SOURCE_SEAL.json").read_text())
    for relative, expected in seal["sha256"].items():
        if hashlib.sha256((HERE/relative).read_bytes()).hexdigest() != expected:
            raise ArithmeticError("source identity mismatch: "+relative)
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        geo = geometry()
        rate_error = 0.
        for u in [-10., -2., 0., 4., 10.]:
            plus, minus, analytic = rates(u+1e-5, geo), rates(u-1e-5, geo), rates(u, geo)
            for j in range(2):
                rate_error = max(rate_error, float(np.max(abs((plus[j]-minus[j])/2e-5-analytic[j+2]))))
        invariant_error = stationary_check(geo, .01)
        primary = forward(BASE_THETA, geo, save_tape=True)
        gradients = np.array([adjoint(BASE_THETA, geo, primary),
                              adjoint(BASE_THETA, geo, primary, stop_feedback=True),
                              adjoint(BASE_THETA, geo, primary, stop_initial=True)])
        finite_differences, fd_losses = [], []
        for step in [1e-3, 1e-4, 1e-5]:
            vector, losses = [], []
            for j in range(len(BASE_THETA)):
                direction = np.zeros_like(BASE_THETA)
                direction[j] = step
                plus = forward(BASE_THETA+direction, geo)["loss"]
                minus = forward(BASE_THETA-direction, geo)["loss"]
                vector.append((plus-minus)/(2*step))
                losses.append([plus, minus])
            finite_differences.append(vector)
            fd_losses.append(losses)
        finite_differences = np.array(finite_differences)
        refined = [primary, forward(BASE_THETA, geo, .005), forward(BASE_THETA, geo, .0025)]
        refinement = []
        for left, right in [(0, 1), (1, 2), (0, 2)]:
            a, b = refined[left], refined[right]
            refinement.append({"left_dt": .01/2**left, "right_dt": .01/2**right,
                               "common_output_max_abs": float(np.max(abs(a["output"][::2**left]-b["output"][::2**right]))),
                               "count_max_abs": float(np.max(abs(a["event"].sum(axis=0)-b["event"].sum(axis=0)))),
                               "loss_abs": abs(a["loss"]-b["loss"])})
    arrays = {"theta": BASE_THETA, "gradient_full_stopfeedback_stopinitial": gradients,
              "fd_steps": np.array([1e-3, 1e-4, 1e-5]), "fd_gradients": finite_differences,
              "fd_losses": np.array(fd_losses), "x": geo["x"], "force": geo["force"],
              "reward": geo["reward"], "reset": geo["reset"]}
    for index, run in enumerate(refined):
        for key in ["output", "input", "event", "final_active", "final_age", "initial_active_u", "initial_age_u"]:
            arrays[f"grid{index}_{key}"] = run[key]
    np.savez_compressed(HERE/"arrays.npz", **arrays)
    raw = (HERE/"arrays.npz").read_bytes()
    tolerance = 1e-7+1e-4*abs(finite_differences[1])
    fd_error = abs(gradients[0]-finite_differences[1])
    gates = {"mass": primary["mass_error"] <= 1e-10,
             "positivity": primary["minimum_state"] >= -1e-12,
             "nonnegative_rates": primary["minimum_rate"] >= 0.,
             "bounded_finite_outputs": bool(np.all(np.isfinite(primary["output"])) and primary["output"].min() >= -1e-12 and primary["output"].max() <= 1+1e-12),
             "stationary_initialization": invariant_error <= 1e-11,
             "rate_derivatives": rate_error <= 1e-7,
             "full_recurrent_gradient": bool(np.all(fd_error <= tolerance))}
    report = {"device": "cpu", "dtype": "float64", "training_steps": 0,
              "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
              "source_seal": seal, "source_seal_sha256": hashlib.sha256((HERE/"SOURCE_SEAL.json").read_bytes()).hexdigest(),
              "theta": BASE_THETA.tolist(), "main_loss": primary["loss"],
              "mass_error": primary["mass_error"], "minimum_state": primary["minimum_state"],
              "minimum_rate": primary["minimum_rate"], "rate_derivative_max_abs": rate_error,
              "stationary_max_abs": invariant_error, "gradient_full": gradients[0].tolist(),
              "fd_gradient_primary": finite_differences[1].tolist(),
              "primary_gradient_max_abs": float(fd_error.max()),
              "primary_gradient_max_tolerance_fraction": float(np.max(fd_error/tolerance)),
              "fd_max_abs_by_step": np.max(abs(finite_differences-gradients[0]), axis=1).tolist(),
              "stop_feedback_gradient_max_abs_error": float(np.max(abs(gradients[1]-finite_differences[1]))),
              "stop_initial_gradient_max_abs_error": float(np.max(abs(gradients[2]-finite_differences[1]))),
              "refinement": refinement, "grid_diagnostics": [{k:r[k] for k in ["loss", "mass_error", "minimum_state", "minimum_rate"]} for r in refined],
              "raw_equity_minimum": geo["minimum_raw_equity"], "reward_clip_count": geo["reward_rounding_clip_count"],
              "contract_error": geo["contract_error"], "warnings": [str(w.message) for w in captured],
              "arrays_bytes": len(raw), "arrays_sha256": hashlib.sha256(raw).hexdigest(),
              "gates": gates, "all_primary_gates_pass": all(gates.values()),
              "main_seconds_before_results_json": time.perf_counter()-start}
    (HERE/"results.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k:report[k] for k in ["gates", "primary_gradient_max_abs", "main_seconds_before_results_json"]}, allow_nan=False))


if __name__ == "__main__":
    main()

