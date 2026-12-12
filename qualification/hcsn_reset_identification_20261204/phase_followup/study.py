"""Predeclared deterministic phase diagnostic for the original-price bridge."""
import hashlib
import importlib.util
import json
from pathlib import Path
import time
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.special import log_ndtr


HERE = Path(__file__).resolve().parent


def main():
    started = time.perf_counter()
    seal = json.loads((HERE / "SOURCE_SEAL.json").read_text())
    for name, expected in seal["files"].items():
        if hashlib.sha256((HERE.parent / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Source mismatch: {name}")
    spec = importlib.util.spec_from_file_location("phase_bridge", HERE.parent / "hx_reset_bridge/study.py")
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    cell, _ = bridge.smooth_contract(.6, premium=.08)

    def passage_derivatives(x, discount):
        first = second = 0.
        for power, center in cell._terms(discount, cell.params.maturity):
            z = (center - x) / cell.width
            probability = np.exp(power*x + log_ndtr(z))
            density = np.exp(power*x-z*z/2) / np.sqrt(2*np.pi)
            first += power*probability-density/cell.width
            second += power*power*probability-density*(2*power/cell.width+z/cell.width**2)
        return first, second

    def force(x):
        a, loss = bridge.prices(cell, float(x))
        return x + .1*a + .6*loss*loss/(loss*loss+.03**2)

    def derivatives(x):
        equity = cell.equity(float(x))
        eq_first = cell.equity_gradient(float(x))
        eq_second = 2*(cell.params.rate*equity-cell.drift*eq_first-cell.source(float(x)))/cell.variance
        f1, f2 = passage_derivatives(x, 0.)
        g1, g2 = passage_derivatives(x, cell.q)
        loss = bridge.prices(cell, float(x))[1]
        loss1 = (cell.terminal*f1-(cell.recovery_value-cell.amortized)*g1)/cell.face
        loss2 = (cell.terminal*f2-(cell.recovery_value-cell.amortized)*g2)/cell.face
        sat1 = 2*loss*.03**2/(loss*loss+.03**2)**2
        sat2 = 2*.03**2*(.03**2-3*loss*loss)/(loss*loss+.03**2)**3
        return (1+.1*eq_first/cell.boundary+.6*sat1*loss1,
                .1*eq_second/cell.boundary+.6*(sat2*loss1*loss1+sat1*loss2))

    grid = np.linspace(.02, 1.2, 513)
    first = np.array([derivatives(x)[0] for x in grid])
    critical = []
    for left, right, a, b in zip(grid[:-1], grid[1:], first[:-1], first[1:]):
        if a*b < 0:
            z = brentq(lambda x: derivatives(x)[0], left, right, xtol=1e-14)
            curvature = float(derivatives(z)[1])
            critical.append({"x": float(z), "force": float(force(z)), "curvature": curvature,
                             "first_derivative_residual": float(derivatives(z)[0]),
                             "kind": "local_minimum" if curvature > 0 else "local_maximum"})
    difference = {str(h): max(abs(derivatives(x)[1]-(derivatives(x+h)[0]-derivatives(x-h)[0])/(2*h))
                             for x in np.linspace(.02, 1.2, 23)) for h in [1e-5, 5e-6]}
    candidates = [r for r in critical if r["curvature"] > 0 and 0 < r["x"] < .65]
    output = {"source_seal": seal, "diagnostic_only": True,
              "actual_noisy_bridge_modified": False, "critical_points": critical,
              "second_derivative_differences": difference,
              "second_derivative_check_pass": bool(max(difference.values()) < 1e-5),
              "unique_detected_minimum": len(candidates) == 1, "rows": [], "warnings": []}
    if len(candidates) == 1:
        candidate = candidates[0]
        xc, ic, kappa = candidate["x"], candidate["force"], candidate["curvature"]/2
        crossing = bridge.SUPPORT > xc
        mass = float(bridge.TRUTH[crossing].sum())
        output.update(x_c=xc, I_c=ic, kappa=kappa, crossing_reset_mass=mass,
                      reset_support=bridge.SUPPORT.tolist(), weights=bridge.TRUTH.tolist())
        for delta in [1e-2, 1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8]:
            current = ic-delta
            times, gradients, errors = [], [], []
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                for reset in bridge.SUPPORT:
                    split = [xc] if reset > xc else None
                    tau, err = quad(lambda x: 1/(force(x)-current), 0, reset,
                                    points=split, epsabs=1e-9, epsrel=1e-9, limit=400)
                    grad, ge = quad(lambda x: 1/(force(x)-current)**2, 0, reset,
                                    points=split, epsabs=1e-9, epsrel=1e-9, limit=400)
                    times.append(tau); gradients.append(grad); errors.append([err, ge])
            output["warnings"].extend({"delta": delta, "message": str(w.message)} for w in caught)
            cycle = bridge.REFRACTORY+float(bridge.TRUTH@times)
            rate = 1/cycle
            rate_derivative = -float(bridge.TRUTH@gradients)/(cycle*cycle)
            output["rows"].append({"delta": delta, "I": current, "active_times": times,
                "active_time_derivatives": gradients, "quadrature_errors": errors,
                "cycle_mean": cycle, "renewal_rate": rate, "rate_derivative": rate_derivative,
                "crossing_time_asymptotic_ratios": (np.array(times)[crossing]*np.sqrt(kappa*delta)/np.pi).tolist(),
                "rate_asymptotic_ratio": rate*np.pi*mass/np.sqrt(kappa*delta),
                "rate_derivative_asymptotic_ratio": -rate_derivative*2*np.pi*mass*np.sqrt(delta)/np.sqrt(kappa)})
        rows = output["rows"]
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), constrained_layout=True)
        xs = np.linspace(0, .8, 513)
        axes[0].plot(xs, [force(x) for x in xs], color="#28629b", label="Fixed original-price H(x)")
        axes[0].axhline(.48, color="#666666", ls=":", label="Original I=.48")
        axes[0].axhline(ic, color="#bd5d34", ls="--", label=f"Detected critical I={ic:.6f}")
        axes[0].plot(xc, ic, "o", color="#bd5d34")
        axes[0].set(xlabel="Log margin x", ylabel="Force / input", title="A candidate saddle-node bottleneck")
        axes[0].legend(frameon=False, fontsize=8)
        ds = np.array([r["delta"] for r in rows])
        axes[1].loglog(ds, [r["renewal_rate"] for r in rows], "o-", label="Numerical renewal rate")
        axes[1].loglog(ds, np.sqrt(kappa*ds)/(np.pi*mass), "--", label="Local square-root asymptote")
        axes[1].set(xlabel="Distance below critical input", ylabel="Zero-diffusion rate", title="Fixed random reset; no retraining")
        axes[1].legend(frameon=False, fontsize=8)
        for axis in axes:
            axis.spines[["top", "right"]].set_visible(False)
        fig.savefig(HERE / "phase_bottleneck.png", dpi=180)
        plt.close(fig)
    output["wall_seconds_before_result_serialization"] = time.perf_counter()-started
    (HERE / "results.json").write_text(json.dumps(output, indent=2, allow_nan=False)+"\n")
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
