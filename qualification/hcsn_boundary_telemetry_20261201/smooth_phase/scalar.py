"""Exact-price circular dynamics, C1 tables, and small independent numerical checks.

The circle topology is a new model assumption. This does not change the absorbing
He--Xiong contract into a recurrent process or make integer spike counts smooth.
"""

import hashlib
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.integrate import quad, solve_ivp
from scipy.optimize import brentq
from scipy.special import ndtr

NATIVE = Path(__file__).resolve().parents[2] / "hcsn_stopped_voltage_20261201" / "deep-native-direct"
sys.path.insert(0, str(NATIVE))
from native_graph import BASE_LOSS, C, prices  # noqa: E402

R = 0.8
ALPHA = 0.2
BETA = 0.4
A_R, L_R, DA_R, DL_R = map(float, prices(R, True))
I_CRIT = ALPHA * A_R - BETA * L_R
F_PRIME_R = ALPHA * DA_R - BETA * DL_R + 1 / R
BOTTLENECK = R * F_PRIME_R


def loss_right_derivative():
    """Right derivative: native_graph's stopped extension returns zero at x=0."""
    deriv = []
    for rate in (0.0, C.q):
        value = 0.0
        for power, center in C._terms(rate, C.params.maturity):
            z = center / C.width
            value += power * ndtr(z) - np.exp(-z * z / 2) / (C.width * np.sqrt(2 * np.pi))
        deriv.append(value)
    return (C.terminal * deriv[0] - (C.recovery_value - C.amortized) * deriv[1]) / C.face


DL_ZERO = float(loss_right_derivative())
GAUSS_NODE, GAUSS_WEIGHT = np.polynomial.legendre.leggauss(8)


def prices_right(x, grad=False):
    """Continuation values on [0,R]; correct boundary slope, no extrapolation."""
    x = np.asarray(x, dtype=float)
    if np.any(~np.isfinite(x)) or np.any(x < 0) or np.any(x > R):
        raise ValueError("Circle prices require 0 <= x <= R.")
    result = list(prices(x, grad))
    if grad:
        result[2] = np.where(x == 0, 0.0, result[2])
        result[3] = np.where(x == 0, DL_ZERO, result[3])
    return tuple(result)


class HermitePrices:
    """C1 cubic Hermite approximation; FP64 measured error, not interval proof."""

    def __init__(self, count=1025):
        self.x = np.linspace(0.0, R, count)
        self.step = R / (count - 1)
        a, loss, da, dl = prices_right(self.x, True)
        self.values = np.stack((a, loss), axis=1)
        self.slopes = np.stack((da, dl), axis=1)

    def __call__(self, x, grad=False):
        x = np.asarray(x, dtype=float)
        if np.any(~np.isfinite(x)) or np.any(x < 0) or np.any(x > R):
            raise ValueError("No price-table extrapolation is supported.")
        index = np.minimum((x / self.step).astype(int), len(self.x) - 2)
        t = ((x - self.x[index]) / self.step)[..., None]
        y0, y1 = self.values[index], self.values[index + 1]
        d0, d1 = self.slopes[index], self.slopes[index + 1]
        value = (2 * t**3 - 3 * t**2 + 1) * y0 + (-2 * t**3 + 3 * t**2) * y1
        value += self.step * ((t**3 - 2 * t**2 + t) * d0 + (t**3 - t**2) * d1)
        if not grad:
            return value[..., 0], value[..., 1]
        derivative = ((6 * t**2 - 6 * t) * y0 + (-6 * t**2 + 6 * t) * y1) / self.step
        derivative += (3 * t**2 - 4 * t + 1) * d0 + (3 * t**2 - 2 * t) * d1
        return value[..., 0], value[..., 1], derivative[..., 0], derivative[..., 1]


def margin(phi):
    return R * np.cos(np.asarray(phi) / 2) ** 2


def omega(phi, current, price=prices_right, plain=False):
    phi = np.asarray(phi)
    cosine_sq = np.cos(phi / 2) ** 2
    drive = current
    if not plain:
        a, loss = price(R * cosine_sq)
        drive = current + BETA * loss - ALPHA * a
    return 2 * np.sin(phi / 2) ** 2 + 2 * cosine_sq * drive


def period_scaled(epsilon):
    """Return sqrt(epsilon) times the full period, using a bottleneck transform."""
    if epsilon <= 0:
        raise ValueError("The rotating branch requires positive epsilon.")
    width = 2 * np.sqrt(epsilon / BOTTLENECK)
    limit = np.arctan(np.pi / width)

    def integrand(angle):
        phi = width * np.tan(angle)
        gap = R * np.sin(phi / 2) ** 2
        if gap < 0.05:
            # Integrate the exact price derivatives over a short interval.
            # This avoids subtracting O(1) prices to obtain an O(epsilon) force.
            nodes = R - gap * (GAUSS_NODE + 1) / 2
            _, _, da, dl = prices_right(nodes, True)
            difference = gap * (GAUSS_WEIGHT @ (ALPHA * da - BETA * dl)) / 2
        else:
            a, loss = prices_right(margin(phi))
            difference = ALPHA * (A_R - a) + BETA * (loss - L_R)
        drive = epsilon + difference
        speed = 2 * np.sin(phi / 2) ** 2 + 2 * np.cos(phi / 2) ** 2 * drive
        return np.sqrt(epsilon) * width / (np.cos(angle) ** 2 * speed)

    val, err = quad(integrand, -limit, limit, epsabs=2e-10, epsrel=2e-10, limit=200)
    return float(val), float(err)


def rk4(phi, current, steps, price=prices_right, plain=False):
    phi = np.array(phi, dtype=float, copy=True)
    h = 0.2 / steps
    for _ in range(steps):
        k1 = omega(phi, current, price, plain)
        k2 = omega(phi + h * k1 / 2, current, price, plain)
        k3 = omega(phi + h * k2 / 2, current, price, plain)
        k4 = omega(phi + h * k3, current, price, plain)
        phi += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    return phi


def table_and_step_checks():
    table = HermitePrices()
    grid = np.unique(np.r_[np.linspace(0, R, 65537), 10.0 ** np.arange(-16, -3)])
    exact, approx = prices_right(grid, True), table(grid, True)
    table_check = {name: float(np.max(np.abs(a - b))) for name, a, b in zip(
        ("max_A_error", "max_L_error", "max_A_derivative_error", "max_L_derivative_error"), exact, approx)}
    table_check.update(count=1025, check_points=len(grid), min_A_derivative=float(np.min(approx[2])),
                       max_L_derivative=float(np.max(approx[3])), right_L_derivative=DL_ZERO,
                       certification="FP64 sampled verification; no outward-rounded uniform bound")
    # Independent rule refinement for the short derivative integral in period_scaled.
    difference_by_rule = []
    gaps = np.geomspace(1e-16, 0.05, 32)
    for order in (8, 16):
        node, weight = np.polynomial.legendre.leggauss(order)
        points = R - gaps[:, None] * (node + 1) / 2
        _, _, da, dl = prices_right(points, True)
        difference_by_rule.append(gaps * ((ALPHA * da - BETA * dl) @ weight) / 2)
    table_check["period_force_8_vs_16_node_max_error"] = float(np.max(np.abs(
        difference_by_rule[0] - difference_by_rule[1])))
    phase_grid = np.linspace(-np.pi, np.pi, 33)
    drives = np.r_[np.linspace(-0.2, 1.2, 15), -1e-6, 0.0, 1e-6]
    initial, drive_grid = map(np.ravel, np.meshgrid(phase_grid, drives))
    checks = []
    for plain in (False, True):
        current = drive_grid + (0 if plain else I_CRIT)
        reference = solve_ivp(lambda t, phi: omega(phi, current, plain=plain), (0, 0.2), initial,
                              method="DOP853", rtol=2e-13, atol=2e-14, max_step=0.0125)
        if not reference.success:
            raise ArithmeticError(reference.message)
        exact_solution = reference.y[:, -1]
        row = {"arm": "circle_plain" if plain else "circle_native", "phase_current_pairs": len(initial)}
        for steps in (4, 8):
            numerical = rk4(initial, current, steps, price=table, plain=plain)
            row[f"h_{0.2/steps:g}_phase_max_error"] = float(np.max(np.abs(numerical - exact_solution)))
            row[f"h_{0.2/steps:g}_readout_max_error"] = float(np.max(np.abs(
                (margin(numerical) - margin(exact_solution)) / R)))
        checks.append(row)
    return table_check, checks


def scalar_regimes():
    def f(x):
        a, loss = prices_right(x)
        return ALPHA * a - BETA * loss + 1 - R / x

    current = I_CRIT - 0.05
    root = brentq(lambda x: f(x) - current, 1e-6, R, xtol=1e-14)
    stable = -np.arccos(2 * root / R - 1)
    unstable = -stable
    rest = solve_ivp(lambda t, p: omega(p, current), (0, 80), [-1.0], method="DOP853",
                     rtol=2e-11, atol=2e-12, max_step=0.25)

    def spike(t, state):
        return np.cos(state[0] / 2)

    firing = solve_ivp(lambda t, p: omega(p, I_CRIT + 0.05), (0, 80), [0.0], events=spike,
                       method="DOP853", rtol=2e-11, atol=2e-12, max_step=0.25)
    if not rest.success or not firing.success:
        raise ArithmeticError("Scalar reference integration did not finish.")
    expected = np.pi / np.sqrt(BOTTLENECK)
    asymptotic = []
    for epsilon in 10.0 ** -np.arange(2, 8):
        scaled, error = period_scaled(epsilon)
        asymptotic.append({"epsilon": float(epsilon), "sqrt_epsilon_times_period": scaled,
                           "limit": float(expected), "relative_error": float(abs(scaled / expected - 1)),
                           "quad_estimated_error": error})
    times = firing.t_events[0]
    predicted, _ = period_scaled(0.05)
    return {"rest_current": current, "stable_phase": float(stable), "unstable_phase": float(unstable),
            "rest_final_phase": float(rest.y[0, -1]), "rest_phase_error": float(abs(rest.y[0, -1] - stable)),
            "firing_current": I_CRIT + 0.05, "diagnostic_spike_times": times.tolist(),
            "period_integral": float(predicted / np.sqrt(0.05)),
            "period_ode_max_error": float(np.max(np.abs(np.diff(times) - predicted / np.sqrt(0.05)))),
            "snic_asymptotic": asymptotic}


def coupled_rhs(kappa, tangent=False):
    def rhs(t, state):
        phi = state[:2]
        x = margin(phi)
        a, loss, da, dl = prices_right(x, True)
        cosine, sine = np.cos(phi), np.sin(phi)
        x_phi = -R * sine / 2
        observable = loss / BASE_LOSS - a / (1 + a)
        obs_prime = dl / BASE_LOSS - da / (1 + a) ** 2
        current = I_CRIT + np.array([0.12, 0.09]) + np.array([kappa * observable[1], 0.08 * observable[0]])
        local_drive = current + BETA * loss - ALPHA * a
        field = (1 - cosine) + (1 + cosine) * local_drive
        if not tangent:
            return field
        jac = np.diag(sine * (1 - local_drive) + (1 + cosine) * (BETA * dl - ALPHA * da) * x_phi)
        jac[0, 1] = (1 + cosine[0]) * kappa * obs_prime[1] * x_phi[1]
        jac[1, 0] = (1 + cosine[1]) * 0.08 * obs_prime[0] * x_phi[0]
        forcing = np.array([(1 + cosine[0]) * observable[1], 0.0])
        return np.r_[field, jac @ state[2:] + forcing]
    return rhs


def coupled_endpoint(kappa, tangent=False):
    initial = [-0.9, -0.5, 0.0, 0.0] if tangent else [-0.9, -0.5]
    solution = solve_ivp(coupled_rhs(kappa, tangent), (0, 30), initial, method="DOP853",
                         rtol=2e-12, atol=2e-13, max_step=0.2)
    if not solution.success:
        raise ArithmeticError(solution.message)
    state = solution.y[:, -1]
    x = margin(state[:2])
    a, loss, da, dl = prices_right(x, True)
    readout = 0.4 * x[0] + 0.7 * x[1] + 0.2 * a[0] / (1 + a[0]) + 0.1 * loss[1] / BASE_LOSS
    gradient = np.array([0.4 + 0.2 * da[0] / (1 + a[0]) ** 2, 0.7 + 0.1 * dl[1] / BASE_LOSS])
    sensitivity = float(gradient @ (-R * np.sin(state[:2]) / 2 * state[2:])) if tangent else None
    count = np.floor((state[:2] - np.pi) / (2 * np.pi)).astype(int) + 1
    return {"phase": state[:2], "readout": float(readout), "derivative": sensitivity,
            "count": count.tolist()}


def crossing_gradient_check():
    kappas = np.linspace(-0.2, 0.4, 13)
    endpoints = [coupled_endpoint(kappa) for kappa in kappas]
    bracket = next(i for i in range(len(kappas) - 1) if endpoints[i]["count"][0] != endpoints[i + 1]["count"][0])
    level = min(endpoints[bracket]["count"][0], endpoints[bracket + 1]["count"][0])
    target = np.pi + 2 * np.pi * level
    crossing = brentq(lambda k: coupled_endpoint(k)["phase"][0] - target,
                       kappas[bracket], kappas[bracket + 1], xtol=2e-13)
    central = coupled_endpoint(crossing, True)
    rows = []
    for step in (1e-4, 1e-5, 1e-6):
        left, right = coupled_endpoint(crossing - step), coupled_endpoint(crossing + step)
        tangent_left = coupled_endpoint(crossing - step, True)["derivative"]
        tangent_right = coupled_endpoint(crossing + step, True)["derivative"]
        fd = (right["readout"] - left["readout"]) / (2 * step)
        rows.append({"step": step, "count_left": left["count"], "count_right": right["count"],
                     "readout_left": left["readout"], "readout_right": right["readout"],
                     "readout_jump": right["readout"] - left["readout"], "finite_difference": fd,
                     "tangent_error": abs(fd - central["derivative"]),
                     "tangent_left": tangent_left, "tangent_right": tangent_right,
                     "one_sided_tangent_difference": abs(tangent_right - tangent_left)})
    return {"time": 30, "coupling_root": float(crossing), "target_phase": float(target),
            "endpoint_phase": central["phase"].tolist(), "readout": central["readout"],
            "analytic_tangent": central["derivative"], "checks": rows,
            "selection": "First count-changing bracket on fixed 13-point kappa grid; mathematical stress check, no training data."}


def main():
    start = time.perf_counter()
    table, steps = table_and_step_checks()
    result = {"model": "fixed He-Xiong prices in an explicitly added theta/QIF circle topology",
              "constants": {"R": R, "alpha": ALPHA, "beta": BETA, "I_critical": I_CRIT,
                            "F_prime_R": F_PRIME_R, "R_F_prime_R": BOTTLENECK, "L_zero": BASE_LOSS,
                            "L_right_derivative_zero": DL_ZERO},
              "table": table, "one_token_step_checks": steps, "scalar": scalar_regimes(),
              "coupled_gradient": crossing_gradient_check(),
              "environment": {"python": platform.python_version(), "numpy": np.__version__,
                              "scipy": scipy.__version__, "platform": platform.platform()}}
    result["source_sha256"] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in
                               (Path(__file__), NATIVE / "native_graph.py", NATIVE / "native_contract.py")}
    result["wall_seconds"] = time.perf_counter() - start
    path = Path(__file__).with_name("scalar_results.json")
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
