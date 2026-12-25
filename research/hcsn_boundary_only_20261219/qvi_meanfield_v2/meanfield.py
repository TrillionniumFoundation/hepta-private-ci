"""Fixed-absolute-reset Brownian renewal with true QVI center feedback.

This new companion implements the continuous model's history equations by
node collocation and Gaussian product quadrature. It does not reuse the
designed margin-grid rates. Discretization and quadrature errors remain.
"""

from functools import lru_cache
import hashlib
import importlib.util
import math
from pathlib import Path

import numpy as np
from scipy.special import log_ndtr, ndtr

from nonlinear import damped_newton


class DomainError(ValueError):
    """Model or numerical iterate leaves the declared positive-gap domain."""


_LAYER = None


def layer():
    global _LAYER
    if _LAYER is None:
        path = Path(__file__).resolve().parent.parent / "qvi_boundary_layer.py"
        if hashlib.sha256(path.read_bytes()).hexdigest() != "5b5305d000ced35988733901c4f42bf2aa0e2198377fe12eee3d29d768d5eed8":
            raise DomainError("Frozen QVI layer changed")
        spec = importlib.util.spec_from_file_location("_hcsn_true_meanfield_qvi", path)
        _LAYER = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_LAYER)
    return _LAYER


def boundary(centers, physics):
    """Vectorized positive-gap stationary QVI root with analytic first slope.

    Sixty bracket halvings evaluate the same monotone scalar equation as the
    inherited reference. Diagnostics are computed, not directed-rounding bounds.
    """
    p, g = layer()._physics(physics)
    c = np.asarray(centers, dtype=float)
    lam, q, epsilon = g["lambda"], g["q"], g["epsilon"]
    delta = epsilon * (1 + lam * (p["reset_level"] - c + p["drift"] / p["discount"])) + lam * p["discount"] * p["event_cost"] / p["reward_slope"]
    if not np.isfinite(delta).all() or np.any(delta <= 0):
        raise DomainError("This mean-field solver requires positive reset gap")
    lower = delta.copy()
    upper = np.minimum(delta + q, delta / epsilon)
    for _ in range(60):
        middle = (lower + upper) / 2
        surplus = np.expm1(-middle) + middle
        residual = epsilon * middle + q * surplus - delta
        lower = np.where(residual <= 0, middle, lower)
        upper = np.where(residual > 0, middle, upper)
    y = (lower + upper) / 2
    b = p["reset_level"] - y / lam
    slope = epsilon / (epsilon - q * np.expm1(-y))
    if not np.isfinite(b).all() or not np.isfinite(slope).all():
        raise DomainError("Nonfinite QVI boundary")
    return b, slope


def center_basis(times, knots):
    """Integral weights for continuous piecewise-linear center velocities."""
    t = np.asarray(times, dtype=float).reshape(-1)
    basis = np.zeros((len(t), len(knots)))
    for j, (left, right) in enumerate(zip(knots[:-1], knots[1:])):
        width = right - left
        age = np.minimum(np.maximum(t - left, 0.), width)
        basis[:, j] += age - age * age / (2 * width)
        basis[:, j + 1] += age * age / (2 * width)
    return basis


def interpolation_basis(times, knots):
    t = np.asarray(times, dtype=float).reshape(-1)
    index = np.clip(np.searchsorted(knots, t, side="right") - 1, 0, len(knots) - 2)
    fraction = (t - knots[index]) / (knots[index + 1] - knots[index])
    basis = np.zeros((len(t), len(knots)))
    basis[np.arange(len(t)), index] = 1 - fraction
    basis[np.arange(len(t)), index + 1] = fraction
    return basis


@lru_cache(maxsize=8)
def _gauss(order):
    return np.polynomial.legendre.leggauss(order)


def age_rule(terminal, knots, order):
    """Age=u² product integration, retaining exact non-grid-aligned delay."""
    cuts = np.unique(np.r_[0., knots[(knots > 0) & (knots < terminal)], terminal])
    nodes, weights = _gauss(order)
    lower = np.sqrt(np.maximum(0., terminal - cuts[1:]))
    upper = np.sqrt(terminal - cuts[:-1])
    u = ((upper + lower)[:, None] + (upper - lower)[:, None] * nodes) / 2
    w = (upper - lower)[:, None] * weights / 2
    return u.ravel(), w.ravel()


def gaussian_channels(mean, deviation, decay, gain):
    """Positive-half-line mass/Call/Risk and exact derivatives in the mean.

    Risk's density-at-zero derivative term is retained. These ordinary binary64
    formulas are admitted only when their computed outputs remain finite.
    """
    m, sd = np.broadcast_arrays(np.asarray(mean, float), np.asarray(deviation, float))
    if np.any(sd <= 0) or not np.isfinite(m).all() or not np.isfinite(sd).all():
        raise DomainError("Positive finite Gaussian deviations are required")
    alpha = m / sd
    mass = ndtr(alpha)
    phi = np.exp(-alpha * alpha / 2) / math.sqrt(2 * math.pi)
    tilted = np.exp(-decay * m + .5 * decay * decay * sd * sd + log_ndtr(alpha - decay * sd))
    first = (m - decay * sd * sd) * tilted + sd * phi
    call = gain / decay * (tilted - mass + decay * (m * mass + sd * phi))
    risk = tilted + decay * first
    values = np.stack((mass, call, risk), axis=-1)
    derivative = np.stack((phi / sd, gain * (mass - tilted),
                           phi / sd - decay * decay * first), axis=-1)
    if not np.isfinite(values).all() or not np.isfinite(derivative).all():
        raise DomainError("Gaussian channels exceed the numerical domain")
    return values, derivative


def point_channels(gap, decay, gain):
    if gap <= 0:
        raise DomainError("The true mean-field domain requires positive active gaps")
    y = decay * gap
    return np.array([1., gain / decay * (math.expm1(-y) + y), (1 + y) * math.exp(-y)])


def history(terminal, knots, flux, velocities, initial_center, initial_position,
            physics, order):
    """Flux RHS and full-law channels with analytic nodal-history Jacobians."""
    p, g = layer()._physics(physics)
    mu, sigma, delay, H = p["drift"], p["diffusion"], p["refractory"], p["reset_level"]
    lam, gain = g["lambda"], p["reward_slope"] / p["discount"]
    beta_t = center_basis([terminal], knots)[0]
    center_t = initial_center + beta_t @ velocities
    b_array, slope_array = boundary(np.array([center_t]), p)
    bt, bt_jac = b_array[0], slope_array[0] * beta_t
    if min(initial_position - float(boundary(np.array([initial_center]), p)[0][0]), H - bt) <= 0:
        raise DomainError("Initial and reset gaps must remain positive")
    norm = 1 / (sigma * math.sqrt(2 * math.pi))
    distance = initial_position - bt + mu * terminal
    exponential = math.exp(-distance * distance / (2 * sigma * sigma * terminal))
    initial = norm * distance / terminal ** 1.5 * exponential
    source_derivative = norm / terminal ** 1.5 * exponential * (1 - distance * distance / (sigma * sigma * terminal))
    rhs, rhs_j, rhs_v = initial, np.zeros(len(knots)), -source_derivative * bt_jac
    weak, weak_m = gaussian_channels(distance, sigma * math.sqrt(terminal), lam, gain)
    moments, moments_j = weak.copy(), np.zeros((3, len(knots)))
    moments_v = -weak_m[:, None] * bt_jac[None, :]

    u, weights = age_rule(terminal, knots, order)
    age, s = u * u, terminal - u * u
    ib = interpolation_basis(s, knots)
    source_flux = ib @ flux
    cb = center_basis(s, knots)
    bs, bs_slope = boundary(initial_center + cb @ velocities, p)
    bs_jac = bs_slope[:, None] * cb
    displacement = bt - bs - mu * age
    exponent = np.exp(-displacement * displacement / (2 * sigma * sigma * age))
    kernel = 2 * norm * displacement / age * exponent
    derivative = 2 * norm / age * exponent * (1 - displacement * displacement / (sigma * sigma * age))
    rhs += float(weights @ (kernel * source_flux))
    rhs_j += (weights * kernel) @ ib
    rhs_v += (weights * derivative * source_flux) @ (bt_jac[None, :] - bs_jac)
    weak, weak_m = gaussian_channels(-displacement, sigma * u, lam, gain)
    quadrature = 2 * u * weights
    moments -= (quadrature * source_flux) @ weak
    moments_j -= (quadrature[:, None] * weak).T @ ib
    moments_v -= np.einsum("s,sc,sk->ck", quadrature * source_flux, weak_m,
                           bs_jac - bt_jac[None, :])

    limit = terminal - delay
    if limit > 0:
        u, weights = age_rule(limit, knots, order)
        age, s = u * u, limit - u * u
        ib = interpolation_basis(s, knots)
        source_flux = ib @ flux
        # H is absolute and fixed. No b(s+r) term appears here.
        distance = H - bt + mu * age
        exponent = np.exp(-distance * distance / (2 * sigma * sigma * age))
        kernel = 2 * norm * distance / age * exponent
        derivative = 2 * norm / age * exponent * (1 - distance * distance / (sigma * sigma * age))
        rhs += float(weights @ (kernel * source_flux))
        rhs_j += (weights * kernel) @ ib
        rhs_v -= float((weights * derivative) @ source_flux) * bt_jac
        weak, weak_m = gaussian_channels(distance, sigma * u, lam, gain)
        quadrature = 2 * u * weights
        moments += (quadrature * source_flux) @ weak
        moments_j += (quadrature[:, None] * weak).T @ ib
        moments_v -= ((quadrature * source_flux) @ weak_m)[:, None] * bt_jac[None, :]
    arrays = (rhs, rhs_j, rhs_v, moments, moments_j, moments_v, bt, bt_jac)
    if not all(np.isfinite(value).all() for value in arrays):
        raise DomainError("Nonfinite history evaluation")
    return {"flux_rhs": rhs, "flux_jacobian": rhs_j, "velocity_jacobian": rhs_v,
            "moments": moments, "moment_flux_jacobian": moments_j,
            "moment_velocity_jacobian": moments_v, "boundary": bt,
            "boundary_velocity_jacobian": bt_jac, "center": center_t}


def parameter_vector(config):
    return np.r_[config["bias"], config["call_weights"], config["risk_weights"], np.asarray(config["W"]).ravel()]


def with_parameters(config, theta):
    p = dict(config)
    n = len(config["physics"])
    theta = np.asarray(theta, float)
    if theta.shape != (3 * n + n * n,) or not np.isfinite(theta).all():
        raise DomainError("Invalid controller parameter vector")
    p["bias"], p["call_weights"], p["risk_weights"] = theta[:n].copy(), theta[n:2*n].copy(), theta[2*n:3*n].copy()
    p["W"] = theta[3*n:].reshape(n, n).copy()
    return p


def solve(config, intervals, order=12, sensitivities=False):
    """Sequential collocation and analytic residual derivatives at solved roots.

    Sensitivities differentiate the solved finite quadrature system through
    each node's implicit function; they are not a continuum-gradient bound.
    """
    if (isinstance(intervals, (bool, np.bool_)) or not isinstance(intervals, (int, np.integer))
            or intervals < 2 or isinstance(order, (bool, np.bool_))
            or not isinstance(order, (int, np.integer)) or order < 2):
        raise DomainError("Integer interval and quadrature orders of at least two are required")
    count = len(config["physics"])
    p = with_parameters(config, parameter_vector(config))
    horizon, limits = float(p["horizon"]), np.asarray(p["speed_limits"], float)
    centers0, initial = np.asarray(p["initial_centers"], float), np.asarray(p["initial_positions"], float)
    if (count < 1 or intervals < 2 or order < 2 or horizon <= 0 or
            limits.shape != (count,) or centers0.shape != (count,) or initial.shape != (count,) or
            not np.isfinite(np.r_[horizon, limits, centers0, initial]).all() or np.any(limits <= 0) or
            np.any(p["call_weights"] < 0) or np.any(p["risk_weights"] < 0)):
        raise DomainError("Invalid mean-field configuration")
    for name, default in (("input_amplitudes", np.zeros(count)),
                          ("input_frequencies", np.ones(count)),
                          ("input_phases", np.zeros(count))):
        value = np.asarray(p.get(name, default), dtype=float)
        if value.shape != (count,) or not np.isfinite(value).all():
            raise DomainError(name + " must be a finite cell-sized vector")
        p[name] = value.copy()
    physics = [layer()._physics(value)[0] for value in p["physics"]]
    b0 = np.array([float(boundary(np.array([c]), physical)[0][0]) for c, physical in zip(centers0, physics)])
    lower_gaps = np.array([physical["reset_level"] - float(boundary(np.array([c + L * horizon]), physical)[0][0])
                           for c, L, physical in zip(centers0, limits, physics)])
    if np.any(initial <= b0) or np.any(lower_gaps <= 0):
        raise DomainError("The uniform positive reset-gap hypothesis fails")
    times = np.linspace(0., horizon, intervals + 1)
    flux, velocity = np.zeros((count, intervals + 1)), np.zeros((count, intervals + 1))
    boundaries, centers = np.zeros_like(flux), np.zeros_like(flux)
    moments = np.zeros((count, intervals + 1, 3))
    boundaries[:, 0], centers[:, 0] = b0, centers0
    for i, physical in enumerate(physics):
        _, g = layer()._physics(physical)
        moments[i, 0] = point_channels(initial[i] - b0[i], g["lambda"], physical["reward_slope"] / physical["discount"])
    dimension = 3 * count + count * count
    dj, dv = np.zeros((count, intervals + 1, dimension)), np.zeros((count, intervals + 1, dimension))
    db = np.zeros_like(dj)
    dm = np.zeros((count, intervals + 1, 3, dimension))

    def external(time):
        return np.asarray(p.get("input_amplitudes", np.zeros(count))) * np.sin(
            np.asarray(p.get("input_frequencies", np.ones(count))) * time + np.asarray(p.get("input_phases", np.zeros(count))))

    def direct_drive_jacobian(observations, boundary_values):
        answer = np.zeros((count, dimension))
        for i in range(count):
            answer[i, i] = 1.
            answer[i, count + i] = -observations[i, 1]
            answer[i, 2 * count + i] = observations[i, 2]
            answer[i, 3 * count + i * count:3 * count + (i + 1) * count] = boundary_values
        return answer

    initial_drive = p["bias"] - p["call_weights"] * moments[:, 0, 1] + p["risk_weights"] * moments[:, 0, 2] + p["W"] @ b0 + external(0.)
    velocity[:, 0] = limits * np.tanh(initial_drive)
    dv[:, 0] = (limits * (1 - np.tanh(initial_drive) ** 2))[:, None] * direct_drive_jacobian(moments[:, 0], b0)
    records, evaluation_count = [], 0
    for node in range(1, intervals + 1):
        knots = times[:node + 1]

        def residual_and_jacobian(values):
            nonlocal evaluation_count
            evaluation_count += 1
            flux[:, node], velocity[:, node] = values[:count], values[count:]
            metrics = [history(times[node], knots, flux[i, :node + 1], velocity[i, :node + 1],
                               centers0[i], initial[i], physics[i], order) for i in range(count)]
            boundary_values = np.array([m["boundary"] for m in metrics])
            observations = np.array([m["moments"] for m in metrics])
            drive = p["bias"] - p["call_weights"] * observations[:, 1] + p["risk_weights"] * observations[:, 2] + p["W"] @ boundary_values + external(times[node])
            control = limits * np.tanh(drive)
            slope = limits * (1 - np.tanh(drive) ** 2)
            residual = np.r_[values[:count] - [m["flux_rhs"] for m in metrics], values[count:] - control]
            jac_j, jac_v = np.zeros((2 * count, count, node + 1)), np.zeros((2 * count, count, node + 1))
            for i, m in enumerate(metrics):
                jac_j[i, i] = -m["flux_jacobian"]
                jac_j[i, i, node] += 1.
                jac_v[i, i] = -m["velocity_jacobian"]
                jac_j[count + i, i] = -slope[i] * (-p["call_weights"][i] * m["moment_flux_jacobian"][1] + p["risk_weights"][i] * m["moment_flux_jacobian"][2])
                jac_v[count + i, i] = -slope[i] * (-p["call_weights"][i] * m["moment_velocity_jacobian"][1] + p["risk_weights"][i] * m["moment_velocity_jacobian"][2])
                jac_v[count + i, i, node] += 1.
                for j, other in enumerate(metrics):
                    jac_v[count + i, j] -= slope[i] * p["W"][i, j] * other["boundary_velocity_jacobian"]
            current = np.column_stack((jac_j[:, :, node], jac_v[:, :, node]))
            return residual, current, jac_j, jac_v, slope, observations, boundary_values, metrics

        cached = [None, None]

        def evaluate(values):
            if cached[0] is None or not np.array_equal(cached[0], values):
                cached[0], cached[1] = values.copy(), residual_and_jacobian(values)
            return cached[1]

        def feasible(values):
            return (np.isfinite(values).all() and np.min(values[:count]) >= -1e-11
                    and np.all(np.abs(values[count:]) <= limits + 1e-11))

        result = damped_newton(evaluate, np.r_[flux[:, node - 1], velocity[:, node - 1]],
                               feasible, domain_errors=(DomainError, FloatingPointError))
        residual, jacobian, jac_j, jac_v, slope, observations, boundary_values, metrics = evaluate(result.x)
        defect = float(np.max(np.abs(residual)))
        valid = (np.isfinite(result.x).all() and defect <= 2e-10 and
                 np.min(flux[:, node]) >= -1e-11 and np.all(np.abs(velocity[:, node]) <= limits + 1e-11))
        records.append({"node": node, "residual": residual.tolist(), "maximum_residual": defect,
                        "solver_success": bool(result.success), "function_evaluations": int(result.nfev),
                        "jacobian_condition": float(np.linalg.cond(jacobian)), "admitted": bool(valid),
                        "nonlinear_solver": {"method": "damped_newton", "termination": result.message,
                                             "target_residual": result.target_residual,
                                             "iterations": result.records}})
        if not valid:
            failure = DomainError("Implicit mean-field node failed admission")
            failure.partial_trace = {"node": node, "records": records, "flux": flux[:, :node + 1], "velocity": velocity[:, :node + 1]}
            raise failure
        moments[:, node], boundaries[:, node] = observations, boundary_values
        centers[:, node] = np.array([m["center"] for m in metrics])
        if sensitivities:
            past = np.einsum("rik,ikp->rp", jac_j[:, :, :node], dj[:, :node]) + np.einsum("rik,ikp->rp", jac_v[:, :, :node], dv[:, :node])
            direct = np.zeros((2 * count, dimension))
            direct[count:] = -slope[:, None] * direct_drive_jacobian(observations, boundary_values)
            tangent = np.linalg.solve(jacobian, -past - direct)
            dj[:, node], dv[:, node] = tangent[:count], tangent[count:]
            for i, m in enumerate(metrics):
                db[i, node] = m["boundary_velocity_jacobian"] @ dv[i, :node + 1]
                dm[i, node] = m["moment_flux_jacobian"] @ dj[i, :node + 1] + m["moment_velocity_jacobian"] @ dv[i, :node + 1]
    refractory = np.zeros_like(flux)
    for i, physical in enumerate(physics):
        for node, terminal in enumerate(times[1:], 1):
            left = max(0., terminal - physical["refractory"])
            cuts = np.r_[left, times[(times > left) & (times < terminal)], terminal]
            refractory[i, node] = np.trapezoid(np.interp(cuts, times, flux[i]), cuts)
    return {"times": times, "flux": flux, "velocity": velocity, "centers": centers,
            "boundaries": boundaries, "moments": moments, "refractory_mass": refractory,
            "mass_residual": moments[:, :, 0] + refractory - 1., "records": records,
            "flux_jacobian": dj if sensitivities else None,
            "velocity_jacobian": dv if sensitivities else None,
            "boundary_jacobian": db if sensitivities else None,
            "moment_jacobian": dm if sensitivities else None,
            "uniform_reset_gap_lower": lower_gaps, "history_evaluations": evaluation_count,
            "scope": "Finite collocation of fixed-mu/sigma/absolute-H Brownian QVI feedback; no continuum error bound"}


def fixed_boundary_flux(times, initial_gap, reset_gap, physics):
    """Exact finite first-passage renewal sum for a constant boundary."""
    t = np.asarray(times, dtype=float)
    mu, sigma, delay = physics["drift"], physics["diffusion"], physics["refractory"]
    answer = np.zeros_like(t)
    for k in range(math.floor(float(t.max(initial=0.)) / delay) + 1):
        age, gap = t - k * delay, initial_gap + k * reset_gap
        valid = age > 0
        answer[valid] += gap / (sigma * np.sqrt(2 * np.pi * age[valid] ** 3)) * np.exp(-(gap + mu * age[valid]) ** 2 / (2 * sigma * sigma * age[valid]))
    return answer
