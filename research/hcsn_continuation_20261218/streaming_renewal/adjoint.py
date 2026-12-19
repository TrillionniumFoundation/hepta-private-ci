"""First-order VJP including all differentiable warm checkpoint state."""

import math

import numpy as np

from .transition import ChunkTape
from aggregate_renewal.manual import _atom_vjp
from moving_boundary import killed_kernel
from renewal_transport import affine_hit_density
from renewal_vjp.manual import _flux_partials, _kernel_partials


def vjp(tape, intensity_bar=None, terminal=None):
    """Return parameter, new-boundary and incoming-state cotangents.

    Checkpoints preserve forward state. To differentiate a prefix, retain or
    reconstruct its tape and pass the suffix's state cotangent into its VJP.
    All physical gradients from the chunks must then be summed. Fixed delay,
    quadrature, acceptance gates and checkpoint bytes are not differentiated.
    """
    if not isinstance(tape, ChunkTape):
        raise TypeError("recorded ChunkTape required")
    model, p = tape.model, tape.model.profile
    q, dt, k = p.quadrature, p.dt, len(tape.intensity)
    upstream = np.zeros(k) if intensity_bar is None else np.array(intensity_bar, dtype=float)
    terminal = {} if terminal is None else dict(terminal)
    if (set(terminal) - {"density", "queue", "count", "boundary"}
            or upstream.shape != (k,) or not np.isfinite(upstream).all()):
        raise ValueError("finite intensity cotangents and known terminal fields required")
    bar_density = np.array(terminal.get("density", np.zeros(p.nodes)), dtype=float, copy=True)
    bar_queue = np.array(terminal.get("queue", np.zeros(q.delay_steps + 1)), dtype=float, copy=True)
    count_bar = terminal.get("count", 0.0)
    boundary_bar = terminal.get("boundary", 0.0)
    if (bar_density.shape != (p.nodes,) or bar_queue.shape != (q.delay_steps + 1,)
            or not np.isfinite(bar_density).all() or not np.isfinite(bar_queue).all()
            or np.ndim(count_bar) != 0 or not math.isfinite(float(count_bar))
            or np.ndim(boundary_bar) != 0 or not math.isfinite(float(boundary_bar))):
        raise ValueError("finite terminal-state cotangents with exact shapes required")
    count_bar = float(count_bar)
    boundary_gradient = np.zeros(k + 1)
    boundary_gradient[-1] = float(boundary_bar)
    physical = np.zeros(4)  # initial_margin, reset_margin, drift, sigma
    recent_history = np.concatenate((tape.initial.queue, tape.intensity))
    rates = model.drift - np.diff(tape.boundary) / dt
    for index in range(k - 1, -1, -1):
        step = tape.initial.step + index
        rate = rates[index]
        lam = float(upstream[index] + bar_queue[-1] + 0.5 * dt * count_bar)
        previous_queue_bar = np.zeros_like(bar_queue)
        previous_queue_bar[1:] += bar_queue[:-1]
        previous_queue_bar[-1] += 0.5 * dt * count_bar
        mass = tape.density[index] * q.weights
        bar_mass = np.zeros(p.nodes)
        da = ds = 0.0
        if step == 0:
            a0, s0, x0 = _atom_vjp(model.initial_margin, rate, model.sigma, dt,
                                   q.grid, lam, bar_density)
            da, ds = float(a0), float(s0)
            physical[0] += x0
        else:
            if lam != 0:
                flux = affine_hit_density(q.grid, rate, model.sigma, dt)
                fa, fs, _ = _flux_partials(q.grid, rate, model.sigma, dt)
                bar_mass += lam * flux
                da += lam * float(mass @ fa)
                ds += lam * float(mass @ fs)
            if np.any(bar_density):
                kernel, ka, ks, _ = _kernel_partials(
                    q.grid[:, None], q.grid[None, :], rate, model.sigma, dt)
                bar_mass += bar_density @ kernel.T
                da += float((mass @ ka) @ bar_density)
                ds += float((mass @ ks) @ bar_density)
                del kernel, ka, ks
        if step >= q.delay_steps:
            released = dt * recent_history[index]
            release_bar = lam * float(affine_hit_density(model.reset_margin, rate, model.sigma, dt))
            if np.any(bar_density):
                release_bar += float(bar_density @ killed_kernel(
                    model.reset_margin, q.grid, rate, model.sigma, dt))
            previous_queue_bar[0] += dt * release_bar
            if released != 0:
                ar, sr, xr = _atom_vjp(model.reset_margin, rate, model.sigma, dt,
                                       q.grid, released * lam, released * bar_density)
                da += ar
                ds += sr
                physical[1] += xr
        physical[2] += da
        physical[3] += ds
        boundary_gradient[index] += da / dt
        boundary_gradient[index + 1] -= da / dt
        bar_density = bar_mass * q.weights
        bar_queue = previous_queue_bar
    # Fixed zero padding is not a trainable incoming state.
    fixed_prefix = max(0, q.delay_steps + 1 - tape.initial.step)
    bar_queue[:fixed_prefix] = 0.0
    if tape.initial.step == 0:
        bar_density.fill(0.0)
    if not all(np.isfinite(x).all() for x in (physical, boundary_gradient, bar_density, bar_queue)):
        raise ArithmeticError("stream VJP left finite arithmetic")
    return {
        "physical": dict(zip(("initial_margin", "reset_margin", "drift", "sigma"),
                             map(float, physical))),
        "boundary": boundary_gradient[1:],
        "state": {"density": bar_density, "queue": bar_queue,
                  "count": count_bar if tape.initial.step else 0.0,
                  "boundary": float(boundary_gradient[0])},
        "scope": "first-order accepted uncorrected finite map, including warm state",
    }
