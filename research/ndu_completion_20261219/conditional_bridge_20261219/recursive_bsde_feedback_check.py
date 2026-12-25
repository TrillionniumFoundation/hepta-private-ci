"""Independent analytic check: closed-loop Gaussian SDE, linear scalar BSDE.

dX=(kX+d)dt+s dW, X0=e; policy a=(kX+d,s).
f=alpha*Y+beta*Z+c*X+eta*a[0]+h; G=.5*g*X_T**2+q*X_T+r.
This is a local sensitivity check, not a neural experiment or optimality proof.
"""

import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np


NAMES = ("encoder_e", "feedback_k", "feedback_d", "diffusion_s", "driver_c",
         "driver_h", "terminal_g", "terminal_q", "terminal_r", "driver_alpha",
         "driver_beta", "control_driver_eta")


def exp_integral(rate, horizon):
    if abs(rate) < 1e-8:
        total = np.zeros_like(horizon, dtype=np.result_type(rate, horizon, float))
        power = 1.0
        factorial = 1.0
        for order in range(18):
            factorial *= order + 1
            total = total + power * horizon ** (order + 1) / factorial
            power *= rate
        return total
    return np.expm1(rate * horizon) / rate


def gaussian_moments(t, p):
    e, k, d, s, c, h, g, q, r, alpha, beta, eta = p
    mean = e * np.exp(k * t) + (d + beta * s) * exp_integral(k, t)
    variance = s * s * exp_integral(2 * k, t)
    return mean, variance


def objective(p, horizon):
    e, k, d, s, c, h, g, q, r, alpha, beta, eta = p
    mean, variance = gaussian_moments(horizon, p)
    integrated_mean = e * exp_integral(alpha + k, horizon)
    integrated_mean += (d + beta * s) / k * (
        exp_integral(alpha + k, horizon) - exp_integral(alpha, horizon))
    terminal = np.exp(alpha * horizon) * (0.5 * g * (mean * mean + variance) + q * mean + r)
    running = (c + eta * k) * integrated_mean + (h + eta * d) * exp_integral(alpha, horizon)
    return terminal + running


def value_coefficients(t, p, horizon):
    """u(t,x)=.5*A*x*x+B*x+C; hence P=Gamma*(A*X+B)."""
    e, k, d, s, c, h, g, q, r, alpha, beta, eta = p
    tau = horizon - t
    scale = np.exp(k * tau)
    shift = (d + beta * s) * exp_integral(k, tau)
    a = g * np.exp(alpha * tau) * scale * scale
    b = np.exp(alpha * tau) * scale * (g * shift + q)
    b += (c + eta * k) * exp_integral(alpha + k, tau)
    c0 = np.exp(alpha * tau) * (0.5 * g * (shift * shift + s * s * exp_integral(2 * k, tau)) + q * shift + r)
    c0 += (c + eta * k) * (d + beta * s) / k * (
        exp_integral(alpha + k, tau) - exp_integral(alpha, tau))
    c0 += (h + eta * d) * exp_integral(alpha, tau)
    return a, b, c0


def adjoint_gradient(p, horizon):
    e, k, d, s, c, h, g, q, r, alpha, beta, eta = p
    nodes, weights = np.polynomial.legendre.leggauss(64)
    t = 0.5 * horizon * (nodes + 1)
    weights = weights * 0.5 * horizon
    mean, variance = gaussian_moments(t, p)
    a, b, c0 = value_coefficients(t, p, horizon)
    tilt = np.exp(alpha * t)
    ep = tilt * (a * mean + b)
    epx = tilt * (a * (mean * mean + variance) + b * mean)
    eq = tilt * (a * s + beta * (a * mean + b))
    ey = tilt * (0.5 * a * (mean * mean + variance) + b * mean + c0)
    ez = tilt * s * (a * mean + b)
    integrate = lambda value: float(np.dot(weights, value))
    a0, b0, _ = value_coefficients(0.0, p, horizon)
    mt, vt = gaussian_moments(horizon, p)
    terminal_tilt = np.exp(alpha * horizon)
    gradient = np.array([
        a0 * e + b0,
        integrate(epx + eta * tilt * mean),
        integrate(ep + eta * tilt),
        integrate(eq),
        integrate(tilt * mean),
        integrate(tilt),
        0.5 * terminal_tilt * (mt * mt + vt),
        terminal_tilt * mt,
        terminal_tilt,
        integrate(ey),
        integrate(ez),
        integrate(tilt * (k * mean + d)),
    ])
    wrong_sigma_gradient = integrate(tilt * a * s)
    wrong_encoder_gradient = terminal_tilt * (g * mt + q) + c * exp_integral(alpha, horizon)
    return gradient, {
        "omit_beta_from_Q_error": abs(gradient[3] - wrong_sigma_gradient),
        "drop_closed_loop_state_chain_encoder_error": abs(gradient[0] - wrong_encoder_gradient),
    }


def residuals(p, horizon):
    e, k, d, s, c, h, g, q, r, alpha, beta, eta = p
    step = 1e-25
    pde_errors, adjoint_errors = [], []
    for t in horizon * np.array([0.1, 0.4, 0.8]):
        a, b, c0 = value_coefficients(t, p, horizon)
        ac, bc, cc = value_coefficients(t + 1j * step, p, horizon)
        ad, bd, cd = np.imag(ac) / step, np.imag(bc) / step, np.imag(cc) / step
        adjoint_errors.extend([abs(ad + (alpha + 2 * k) * a),
            abs(bd + (alpha + k) * b + a * (d + beta * s) + c + eta * k)])
        for x in (-0.8, 0.4, 1.2):
            y = 0.5 * a * x * x + b * x + c0
            ux = a * x + b
            ut = 0.5 * ad * x * x + bd * x + cd
            value = ut + (k * x + d) * ux + 0.5 * s * s * a
            value += alpha * y + beta * s * ux + c * x + eta * (k * x + d) + h
            pde_errors.append(abs(value))
    at, bt, ct = value_coefficients(horizon, p, horizon)
    return {"pde_max_abs": float(max(pde_errors)),
            "weighted_adjoint_drift_max_abs": float(max(adjoint_errors)),
            "terminal_coeff_max_abs": float(max(abs(at-g), abs(bt-q), abs(ct-r)))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cases = [
        (1.3, [.6, .23, -.4, .7, .27, .15, 1.4, -.2, -.08, .17, -.31, .22]),
        (.8, [-.2, -.35, .3, 1.1, -.45, .2, .8, .35, .07, -.14, .28, -.32]),
        (1.7, [1., .12, -.1, .45, .31, -.12, -.6, .9, .1, .09, -.5, .4]),
        (.9, [-.5, -.21, -.25, .8, .6, .05, 1.1, -.3, -.1, .21, .4, .25]),
    ]
    results = []
    for horizon, values in cases:
        p = np.array(values)
        gradient, diagnostics = adjoint_gradient(p, horizon)
        reference, central = [], []
        for j in range(len(p)):
            shifted = p.astype(complex)
            shifted[j] += 1j * 1e-25
            reference.append(float(np.imag(objective(shifted, horizon)) / 1e-25))
            delta = np.zeros_like(p)
            delta[j] = 1e-6
            central.append(float((objective(p+delta, horizon)-objective(p-delta, horizon)) / 2e-6))
        max_error = float(np.max(np.abs(gradient-reference)))
        central_error = float(np.max(np.abs(gradient-central)))
        residual = residuals(p, horizon)
        assert max_error < 1e-10, (max_error, p)
        assert central_error < 1e-7, (central_error, p)
        assert max(residual.values()) < 1e-10, residual
        assert diagnostics['omit_beta_from_Q_error'] > 1e-3, diagnostics
        assert diagnostics['drop_closed_loop_state_chain_encoder_error'] > 1e-3, diagnostics
        results.append({"horizon": horizon, "parameters": dict(zip(NAMES, values)),
            "objective": float(objective(p, horizon)), "adjoint_gradient": gradient.tolist(),
            "complex_step_gradient": reference, "central_difference_gradient": central,
            "adjoint_vs_complex_step_max_abs": max_error,
            "adjoint_vs_central_max_abs": central_error, "residuals": residual,
            "omission_diagnostics": diagnostics})
    source = Path(__file__).read_bytes()
    report = {"schema": "hepta.recursive_bsde.feedback_analytic_review.v1", "passed": True,
        "python": platform.python_version(), "numpy": np.__version__,
        "source_sha256": hashlib.sha256(source).hexdigest(), "quadrature_nodes": 64,
        "case_count": len(results), "coordinate_count": len(NAMES),
        "gradient_comparisons": len(results)*len(NAMES), "results": results,
        "scope": "Independent local analytic Gaussian/linear-BSDE sensitivity and policy-evaluation PDE check. No model, no cloud, no optimization or global-optimality claim."}
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"passed": True, "gradient_comparisons": report['gradient_comparisons'],
        "complex_step_max_abs": max(x['adjoint_vs_complex_step_max_abs'] for x in results),
        "central_max_abs": max(x['adjoint_vs_central_max_abs'] for x in results),
        "pde_max_abs": max(x['residuals']['pde_max_abs'] for x in results),
        "adjoint_drift_max_abs": max(x['residuals']['weighted_adjoint_drift_max_abs'] for x in results)}, indent=2))


if __name__ == "__main__":
    main()
