"""Independent full-logit checks; never imports the fitting evaluator."""
import math
import numpy as np
from scipy.special import logsumexp


def statistics(logits, labels, budget, phase):
    budget.charge(phase, True)
    values = np.asarray(logits, dtype=np.float64)
    rows = np.arange(len(labels))
    targets = values[rows, labels]
    rivals = values.copy()
    rivals[rows, labels] = -np.inf
    losses = np.logaddexp(0.0, logsumexp(rivals, axis=1) - targets)
    partition = logsumexp(values, axis=1)
    p = np.exp(values - partition[:, None])
    return {"loss": float(losses.sum()), "losses": losses, "probabilities": p,
            "partition": partition, "path_probability": math.exp(-float(losses.sum())),
            "top1": np.argmax(values, axis=1)}


def check(z32, q, labels, v, multiplier, alpha, budget, name,
          domain="dense", amplitudes=None):
    z = z32.astype(np.float64)
    f64 = statistics(z + v, labels, budget, name + "_independent_f64")
    installed = (z + v).astype(np.float32)
    f32 = statistics(installed, labels, budget, name + "_independent_f32")
    rows = np.arange(len(q))
    gradient = f64["probabilities"].copy()
    gradient[rows, labels] -= 1
    residual = v / np.sqrt(q)[:, None] + multiplier * np.sqrt(q)[:, None] * gradient
    energy = float(np.sum(v * v / (2 * q[:, None])))
    penalty = float(np.sum(residual * residual) / 2)
    full_lower = energy + multiplier * (f64["loss"] - alpha) - penalty
    if domain in ("scalar", "gauge"):
        a = np.asarray(amplitudes, dtype=np.float64)
        factor = 1.0 if domain == "scalar" else 1 - 1 / z.shape[1]
        b = a * np.sqrt(factor / q)
        projected = b + multiplier * np.sqrt(q / factor) * gradient[rows, labels]
        domain_energy = float(np.sum(b * b) / 2)
        domain_lower = domain_energy + multiplier * (f64["loss"] - alpha) - float(np.sum(projected * projected) / 2)
        stationarity = float(np.max(np.abs(projected)))
        representation_energy_error = abs(energy - domain_energy)
    else:
        domain_lower, stationarity = full_lower, float(np.max(np.abs(residual)))
        representation_energy_error = 0.0
    gap = energy - domain_lower
    relative = gap / max(abs(energy), 1e-30)
    checks = {
        "finite": bool(np.isfinite(installed).all() and np.isfinite(v).all()
                       and all(math.isfinite(x) for x in (energy, gap, stationarity))),
        "strict_f64_loss": f64["loss"] <= alpha,
        "strict_f64_path": f64["path_probability"] >= 0.951,
        "strict_f32_path": f32["path_probability"] >= 0.951,
        "stationarity": stationarity <= 1e-7,
        "relative_gap": -1e-10 <= relative <= 1e-6,
        "representation_energy": representation_energy_error <= 1e-10 * max(1.0, energy),
    }
    return {"name": name, "domain": domain, "energy": energy,
            "floating_domain_lower": domain_lower, "floating_full_dense_lower": full_lower,
            "floating_gap": gap, "floating_relative_gap": relative,
            "stationarity": stationarity,
            "representation_energy_error": representation_energy_error,
            "f64_loss": f64["loss"], "f64_path": f64["path_probability"],
            "f32_loss": f32["loss"], "f32_path": f32["path_probability"],
            "f64_per_step_loss": f64["losses"].tolist(),
            "f32_per_step_loss": f32["losses"].tolist(),
            "f64_top1": f64["top1"].tolist(), "f32_top1": f32["top1"].tolist(),
            "max_row_sum": float(np.max(np.abs(np.sum(v, axis=1)))),
            "max_oscillation": float(np.max(np.ptp(v, axis=1))),
            "checks": checks, "all_checks": all(checks.values()),
            "strict_real_arithmetic_proof": False}


def directed_storage(z32, v, labels, scalar_only=False):
    """One deterministic outward F32 storage step; no search or model call."""
    z = z32.astype(np.float64)
    requested = z + v
    rows = np.arange(len(labels))
    lower = np.nextafter(requested, -np.inf)
    upper = np.nextafter(requested[rows, labels], np.inf)
    if scalar_only:
        installed = z32.copy()
    else:
        installed = lower.astype(np.float32)
        mask = installed.astype(np.float64) > lower
        installed[mask] = np.nextafter(installed[mask], np.float32(-np.inf))
    target = upper.astype(np.float32)
    mask = target.astype(np.float64) < upper
    target[mask] = np.nextafter(target[mask], np.float32(np.inf))
    installed[rows, labels] = target
    if not np.isfinite(installed).all():
        raise FloatingPointError("directed output storage overflow")
    effective = installed.astype(np.float64) - z
    reconstructed = (z + effective).astype(np.float32)
    if not np.array_equal(reconstructed.view(np.uint32), installed.view(np.uint32)):
        raise ArithmeticError("directed F32 storage roundtrip failed")
    return effective, {"step_count": 1, "scalar_only": scalar_only,
        "maximum_delta_from_ideal": float(np.max(np.abs(effective - v))),
        "roundtrip_bitwise": True, "searches": 0}
