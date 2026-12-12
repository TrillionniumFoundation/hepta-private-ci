"""Explain the frozen original-price feedback with an untrained drift diagnostic."""
import hashlib
import importlib.util
import json
from pathlib import Path
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.special import log_ndtr


HERE = Path(__file__).resolve().parent
BRIDGE = HERE.parent / "hx_reset_bridge"


def main():
    started = time.perf_counter()
    seal = json.loads((HERE / "SOURCE_SEAL.json").read_text())
    for relative, expected in seal["files"].items():
        if hashlib.sha256((HERE.parent / relative).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Source identity changed: {relative}")
    spec = importlib.util.spec_from_file_location("diagnostic_bridge", BRIDGE / "study.py")
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    cell, contract_residual = bridge.smooth_contract(.6, premium=.08)

    def channels(x):
        return bridge.prices(cell, float(x))

    def drift(x):
        a, loss = channels(x)
        return .48 - x - .1 * a - .6 * loss**2 / (loss**2 + .03**2)

    def hitting_derivative(x, discount):
        width = cell.width
        value = 0.
        for power, center in cell._terms(discount, cell.params.maturity):
            z = (center - x) / width
            value += power * np.exp(power * x + log_ndtr(z))
            value -= np.exp(power * x - z*z/2) / (width * np.sqrt(2*np.pi))
        return value

    def derivative(x):
        a_prime = cell.equity_gradient(float(x)) / cell.boundary
        debt_prime = (-cell.terminal * hitting_derivative(x, 0.)
                      + (cell.recovery_value - cell.amortized) * hitting_derivative(x, cell.q))
        loss_prime = -debt_prime / cell.face
        loss = channels(x)[1]
        return -1 - .1*a_prime - .6*(2*loss*.03**2/(loss*loss+.03**2)**2)*loss_prime

    x = np.linspace(0, 1.3, 513)
    price = np.array([channels(z) for z in x])
    field = np.array([drift(z) for z in x])
    slope = np.array([derivative(z) for z in x])
    roots = []
    for left, right, a, b in zip(x[:-1], x[1:], field[:-1], field[1:]):
        if a*b < 0:
            z = brentq(drift, left, right, xtol=1e-14)
            d = float(derivative(z))
            roots.append({"x": float(z), "bracket": [float(left), float(right)],
                          "residual": float(drift(z)), "derivative": d,
                          "simple_root_classification": "stable" if d < 0 else "unstable"})
    error = {}
    for step in [1e-5, 5e-6]:
        error[str(step)] = max(abs(derivative(z) - (drift(z+step)-drift(z-step))/(2*step))
                              for z in np.linspace(.02, 1.2, 23))
    support = []
    for z, weight in zip(bridge.SUPPORT, bridge.TRUTH):
        negative = bool(np.max([drift(t) for t in np.linspace(0, z, 513)]) < 0)
        record = {"reset": float(z), "truth_weight": float(weight), "drift": float(drift(z)),
                  "sampled_path_strictly_negative": negative,
                  "relative_to_detected_roots": ["left" if z < r["x"] else "right" for r in roots]}
        if negative:
            active, quadrature_error = quad(lambda t: 1/(-drift(t)), 0, z, epsabs=1e-11)
            record.update(deterministic_active_time=active, quadrature_error=quadrature_error,
                          deterministic_cycle_rate=1/(active+bridge.REFRACTORY))
        else:
            record["deterministic_time_status"] = "No finite wall-reaching time established; do not integrate across an equilibrium."
        support.append(record)
    boundary_loss_prime = -cell.recovery_value / cell.face
    debt_slope_error = abs(-cell.face * boundary_loss_prime
                          - (-cell.terminal*hitting_derivative(0., 0.)
                             + (cell.recovery_value-cell.amortized)*hitting_derivative(0., cell.q)))
    checks = {"finite_channels_field_derivatives": bool(np.isfinite(np.c_[price, field, slope]).all()),
              "contract_residual": bool(contract_residual < 1e-10),
              "analytic_derivative_difference": bool(max(error.values()) < 1e-6),
              "contract_debt_boundary_derivative": bool(debt_slope_error < 1e-10),
              "detected_root_residuals": all(abs(r["residual"]) < 1e-10 for r in roots)}
    np.savez_compressed(HERE / "curves.npz", x=x, prices=price, drift=field, derivative=slope)
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.0), constrained_layout=True)
    axes[0].plot(x, price[:, 0], label="Normalized equity A", color="#28629b")
    axes[0].plot(x, price[:, 1], label="Normalized debt loss L", color="#bd5d34")
    axes[0].set(xlabel="Log margin x", ylabel="Analytic price channel", title="Original-price channels")
    axes[0].legend(frameon=False)
    axes[1].plot(x, field, color="#3f6f46", label="Fixed neural drift b(x)")
    axes[1].axhline(0, color="gray", lw=.8)
    for z in bridge.SUPPORT:
        axes[1].axvline(z, color="#8c65a6", ls=":", lw=1)
        axes[1].text(z, float(field.min())*.95, f"reset {z:.2f}", rotation=90, va="bottom", ha="right", fontsize=8)
    for r in roots:
        axes[1].plot(r["x"], 0, "o", color="#b73d3d" if r["derivative"] > 0 else "#28629b")
    axes[1].set(xlabel="Log margin x", ylabel="Drift with input .48", title="Same frozen feedback; zero noise diagnostic")
    axes[1].legend(frameon=False)
    for axis in axes:
        axis.spines[["top", "right"]].set_visible(False)
    fig.savefig(HERE / "original_price_drift.png", dpi=180)
    plt.close(fig)
    result = {"scope": "Untrained diagnostic of the fixed synthetic bridge; no exhaustive root count certificate.",
              "source_seal": seal, "noise_variance_in_actual_experiment": .008,
              "boundary": cell.boundary, "boundary_drift": float(field[0]),
              "detected_sign_change_roots": roots, "support_diagnostics": support,
              "derivative_max_errors": error, "boundary_debt_slope_error": debt_slope_error,
              "checks": checks, "all_checks_pass": all(checks.values()),
              "wall_seconds": time.perf_counter()-started}
    (HERE / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
