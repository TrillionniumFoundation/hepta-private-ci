"""FP64 finite map with one differentiable zero-drift matrix per cell/run.

Explicit copy of torch_transport.py at SHA256
fde9becb7781b5d31c922f014c3f4a83128012e753a58dcc447a300e66b1a867.
All state, flux and local mass checks are retained. The time-dependent dense
matrix action alone is replaced by an exact diagonal conjugation. A stricter
factor-exponent domain is required; no clamp, detach or custom backward is used.
Source-only implementation: qualification must precede any numerical claim.
"""

import math

import numpy as np
import torch


PARENT_SOURCE_SHA256 = "fde9becb7781b5d31c922f014c3f4a83128012e753a58dcc447a300e66b1a867"
FACTOR_EXPONENT_LIMIT = 80.0


def profile(config, steps, device):
    if type(steps) is not int or not 1 <= steps <= 4096:
        raise ValueError("bounded positive integer horizon required")
    h = float(config["horizon"]) / steps
    delay = round(float(config["refractory"]) / h)
    if not 1 <= delay <= 64 or abs(delay * h - config["refractory"]) > 1e-10:
        raise ValueError("positive integer refractory delay required")
    nodes, cutoff = config["nodes"], float(config["cutoff"])
    if (type(nodes) is not int or not 16 <= nodes <= 1024 or not math.isfinite(h) or h <= 0
            or not math.isfinite(cutoff) or cutoff <= 0
            or not math.isfinite(float(config["mass_tolerance"])) or config["mass_tolerance"] <= 0):
        raise ValueError("positive finite quadrature and time profile required")
    points, weights = np.polynomial.legendre.leggauss(nodes)
    tensor = lambda value: torch.as_tensor(value, dtype=torch.float64, device=device)
    return {"dt": h, "delay": delay, "nodes": nodes, "cutoff": cutoff, "max_steps": 64,
            "mass_tolerance": float(config["mass_tolerance"]),
            "grid": tensor((points + 1) * cutoff / 2), "weights": tensor(weights * cutoff / 2)}


def kernel(x, y, rate, sigma, h):
    scale = sigma * math.sqrt(h)
    free = torch.exp(-0.5 * ((y - x - rate * h) / scale) ** 2)
    return free * (-torch.expm1(-2 * x * y / (scale * scale))) / (math.sqrt(2 * math.pi) * scale)


def flux(x, rate, sigma, h):
    scale = sigma * math.sqrt(h)
    return (x / (math.sqrt(2 * math.pi) * h * scale)
            * torch.exp(-0.5 * ((x + rate * h) / scale) ** 2))


def _hit(x, rate, sigma, h):
    scale = sigma * math.sqrt(2 * h)
    return (0.5 * torch.erfc((x + rate * h) / scale)
            + 0.5 * torch.exp(-2 * rate * x / sigma ** 2)
            * torch.erfc((x - rate * h) / scale))


def _check_parameters(p, parameters, inputs):
    physical, velocity = parameters["physical"], parameters["velocity"]
    if physical.ndim != 2 or physical.shape[1] != 4 or physical.shape[0] < 1:
        raise ValueError("nonempty population with four physical coordinates required")
    c = physical.shape[0]
    shapes = {"physical": (c, 4), "boundary_weights": (c, c), "flux_weights": (c, c),
              "input_weights": (c, inputs.shape[2]), "bias": (c,), "initial_boundary": (c,),
              "velocity": (c,), "anchors": (c,), "scales": (c,)}
    if set(parameters) != set(shapes):
        raise ValueError("exact named controller/physical tensors required")
    for name, shape in shapes.items():
        value = parameters[name]
        if value.shape != shape or value.dtype != torch.float64 or value.device != inputs.device:
            raise ValueError("FP64 parameters with matching shapes and devices required")
    with torch.no_grad():
        finite = torch.stack([torch.isfinite(value).all() for value in parameters.values()]).all()
        safe = (finite & torch.isfinite(inputs).all() & (physical[:, [0, 1, 3]] > 0).all()
                & (velocity > 0).all() & (parameters["scales"] > 0).all())
        sigma, drift = physical[:, 3], physical[:, 2]
        # The erfc reflection implementation is limited to this explicit arithmetic domain.
        exponent_bound = 2 * (drift.abs() + velocity) * max(p["cutoff"], 1.0) / sigma ** 2
        safe = safe & (exponent_bound < 600).all() & (sigma * math.sqrt(p["dt"]) > 1e-8).all()
        safe = safe & (physical[:, :2] < p["cutoff"]).all()
        if not bool(safe):
            raise ValueError("parameters outside the finite positive reflection domain")


def _check_factorized_domain(p, parameters):
    """Bound each new exponential using the controller's global rate cap."""
    with torch.no_grad():
        physical = parameters["physical"]
        sigma = physical[:, 3]
        variance = sigma.square()
        cap = physical[:, 2].abs() + parameters["velocity"]
        tilt = cap * p["cutoff"] / variance
        damping = 0.5 * p["dt"] * (cap / sigma).square()
        valid = (torch.isfinite(variance).all() & (variance > 0).all()
                 & torch.isfinite(tilt).all() & torch.isfinite(damping).all()
                 & (tilt <= FACTOR_EXPONENT_LIMIT).all()
                 & (damping <= FACTOR_EXPONENT_LIMIT).all())
        if not bool(valid):
            raise ValueError("parameters outside the bounded factor-exponent domain")


def run(p, parameters, inputs, state=None):
    """Return all new J/b values and the complete differentiable terminal state."""
    if (inputs.ndim != 3 or inputs.dtype != torch.float64
            or min(inputs.shape) < 1):
        raise ValueError("nonempty FP64 (batch,time,channels) inputs required")
    _check_parameters(p, parameters, inputs)
    _check_factorized_domain(p, parameters)
    x0, xr, mu, sigma = parameters["physical"].unbind(-1)
    batch, steps, c = inputs.shape[0], inputs.shape[1], len(x0)
    h, d, grid, weights = p["dt"], p["delay"], p["grid"], p["weights"]
    if state is None:
        rho = inputs.new_zeros((batch, c, p["nodes"]))
        queue = inputs.new_zeros((batch, c, d + 1))
        count = inputs.new_zeros((batch, c))
        b = parameters["initial_boundary"].expand(batch, c)
        step0 = 0
    else:
        if set(state) != {"density", "queue", "count", "boundary", "step"}:
            raise ValueError("complete warm state required")
        rho, queue, count, b = (state[k] for k in ("density", "queue", "count", "boundary"))
        step0 = state["step"]
        if (type(step0) is not int or step0 < 1 or rho.shape != (batch, c, p["nodes"])
                or queue.shape != (batch, c, d + 1) or count.shape != (batch, c)
                or b.shape != (batch, c)):
            raise ValueError("synchronized warm state shape/step mismatch")
        if any(t.dtype != inputs.dtype or t.device != inputs.device for t in (rho, queue, count, b)):
            raise ValueError("warm tensors must share input dtype and device")
        with torch.no_grad():
            fixed = max(0, d + 1 - step0)
            valid = torch.stack([torch.isfinite(t).all() for t in (rho, queue, count, b)]).all()
            valid = valid & (rho >= 0).all() & (queue >= 0).all() & (count >= 0).all()
            valid = valid & (queue[..., :fixed] == 0).all()
            if not bool(valid):
                raise ValueError("finite nonnegative warm state with fixed zero padding required")
    if step0 + steps > p["max_steps"]:
        raise ValueError("rollout exceeds the fixed qualification horizon")
    js, bs, diagnostics = [], [], []
    shared_kernel = None
    for n in range(steps):
        global_step = step0 + n
        old_j = queue[..., -1]
        mb = torch.tanh((b - parameters["anchors"]) / parameters["scales"])
        mj = old_j / (1.0 + old_j)
        drive = parameters["bias"] + mb @ parameters["boundary_weights"].T
        drive = drive + mj @ parameters["flux_weights"].T + inputs[:, n] @ parameters["input_weights"].T
        next_b = b + h * parameters["velocity"] * torch.tanh(drive)
        rate = mu - (next_b - b) / h
        mass = rho * weights
        released = h * queue[..., 0] if global_step >= d else torch.zeros_like(count)
        next_j = (mass * flux(grid, rate[..., None], sigma[None, :, None], h)).sum(-1)
        next_j = next_j + released * flux(xr, rate, sigma, h)
        factor_violation = inputs.new_full((), -1.0)
        if global_step == 0:
            next_j = next_j + flux(x0, rate, sigma, h)
            next_rho = kernel(x0[None, :, None], grid, rate[..., None], sigma[None, :, None], h)
        else:
            if shared_kernel is None:
                # (cells,M,M); no batch/time axis and no detach from sigma.
                shared_kernel = kernel(
                    grid[None, :, None], grid[None, None, :],
                    torch.zeros_like(sigma)[:, None, None], sigma[:, None, None], h)
            tilt = rate[..., None] * grid / sigma[None, :, None].square()
            damping = 0.5 * h * (rate / sigma).square()
            weighted = mass * torch.exp(-tilt)
            # (cells,batch,M) @ (cells,M,M) avoids a batch-expanded matrix.
            mixed = torch.bmm(weighted.transpose(0, 1), shared_kernel).transpose(0, 1)
            next_rho = mixed * torch.exp(tilt) * torch.exp(-damping)[..., None]
            with torch.no_grad():
                # Check actual floating rates as well as the global real bound.
                factor_violation = torch.maximum(
                    tilt.detach().abs().max() - FACTOR_EXPONENT_LIMIT,
                    damping.detach().max() - FACTOR_EXPONENT_LIMIT)
        next_rho = next_rho + released[..., None] * kernel(
            xr[None, :, None], grid, rate[..., None], sigma[None, :, None], h)
        with torch.no_grad():
            m, r, a = mass.detach(), released.detach(), rate.detach()
            hg = _hit(grid, a[..., None], sigma.detach()[None, :, None], h)
            hr = _hit(xr.detach(), a, sigma.detach(), h)
            hi = _hit(x0.detach(), a, sigma.detach(), h) if global_step == 0 else 0.0
            incoming = m.sum(-1) + r + float(global_step == 0)
            hit = (m * hg).sum(-1) + r * hr + hi
            survival = (m * (1 - hg)).sum(-1) + r * (1 - hr)
            if global_step == 0:
                survival = survival + 1 - hi
            grid_mass = (next_rho.detach() * weights).sum(-1)
            scale = sigma.detach() * math.sqrt(2 * h)
            tail = (m * (0.5 * torch.erfc((p["cutoff"] - grid - a[..., None] * h)
                                          / scale[None, :, None]))).sum(-1)
            tail = tail + r * 0.5 * torch.erfc((p["cutoff"] - xr.detach() - a * h) / scale)
            if global_step == 0:
                tail = tail + 0.5 * torch.erfc((p["cutoff"] - x0.detach() - a * h) / scale)
            allowance = p["mass_tolerance"] * torch.maximum(torch.ones_like(incoming), incoming)
            defect, partition = survival - grid_mass, incoming - hit - survival
            bad = torch.stack(((partition.abs() - allowance).max(), (-defect - allowance).max(),
                               (defect - tail - allowance).max(), -next_rho.detach().min(),
                               -next_j.detach().min(), -hit.min(), -survival.min(), -tail.min(),
                               factor_violation)).max()
            diagnostics.append(torch.stack((bad, partition.abs().max(), defect.min(), defect.max(), tail.max())))
        count = count + 0.5 * h * (old_j + next_j)
        queue = torch.cat((queue[..., 1:], next_j[..., None]), dim=-1)
        rho, b = next_rho, next_b
        js.append(next_j)
        bs.append(b)
    checks = torch.stack(diagnostics)
    with torch.no_grad():
        state_finite = torch.stack([torch.isfinite(t).all() for t in (rho, queue, count, b)]).all()
        if not bool(state_finite & torch.isfinite(checks).all() & (checks[:, 0].max() <= 0)):
            raise ArithmeticError("batched finite map violates local mass/positivity acceptance")
    return {"intensity": torch.stack(js, dim=1), "boundary": torch.stack(bs, dim=1),
            "state": {"density": rho, "queue": queue, "count": count, "boundary": b,
                      "step": step0 + steps}, "diagnostics": checks}
