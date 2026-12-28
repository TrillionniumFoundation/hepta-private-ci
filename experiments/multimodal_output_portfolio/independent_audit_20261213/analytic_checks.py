"""Finite mathematical checks, not evidence of multimodal model capability.

The portfolio problem is a strictly concave local quadratic surrogate. Its
exhaustive active-set solver is deliberately limited to small dimensions. The
Doob example distinguishes two different initial-law constraints. The scalar
Gaussian control problem has a known target and is only an analytic oracle.
"""

from dataclasses import asdict, dataclass
from itertools import combinations
import json
import math

import numpy as np
from scipy.integrate import quad
from scipy.optimize import minimize
from scipy.special import logsumexp


@dataclass(frozen=True)
class PortfolioSolution:
    weights: tuple[float, ...]
    cash: float
    objective: float
    budget_multiplier: float
    kkt_residual: float


def portfolio_objective(weights, returns, covariance, gamma):
    w, mu, cov = map(np.asarray, (weights, returns, covariance))
    return float(mu @ w - 0.5 * gamma * (w @ cov @ w))


def portfolio_kkt_residual(weights, returns, covariance, gamma, multiplier):
    """Infinity residual of primal/dual feasibility and complementarity."""
    w = np.asarray(weights, dtype=float)
    grad = np.asarray(returns) - gamma * np.asarray(covariance) @ w
    lower_dual = np.maximum(multiplier - grad, 0.0)
    return float(max(
        0.0, -w.min(), w.sum() - 1.0, -multiplier,
        np.max(np.abs(grad - multiplier + lower_dual)),
        np.max(np.abs(w * lower_dual)),
        abs(multiplier * (1.0 - w.sum())),
    ))


def solve_portfolio_qp(returns, covariance, gamma=1.0):
    """Maximize mu.w - gamma*w.C.w/2 on w>=0, sum(w)<=1.

    Enumerates positive supports and both slack/tight budget possibilities.
    SPD covariance and positive gamma give a unique maximizer; all linear
    systems use solve, never an explicit inverse. Residual cash earns zero.
    """
    mu = np.asarray(returns, dtype=float)
    cov = np.asarray(covariance, dtype=float)
    if mu.ndim != 1 or not 1 <= mu.size <= 10:
        raise ValueError("The finite solver requires 1 to 10 channels")
    if cov.shape != (mu.size, mu.size) or not np.isfinite(cov).all():
        raise ValueError("Covariance shape or finite-value assumption failed")
    if not np.isfinite(mu).all() or not math.isfinite(gamma) or gamma <= 0:
        raise ValueError("Returns must be finite and gamma strictly positive")
    if not np.allclose(cov, cov.T, rtol=0, atol=1e-12):
        raise ValueError("Covariance must be symmetric")
    try:
        np.linalg.cholesky(cov)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Covariance must be positive definite") from exc
    q = gamma * cov
    candidates = [(np.zeros(mu.size), 0.0)]
    for size in range(1, mu.size + 1):
        for support in combinations(range(mu.size), size):
            idx = np.array(support)
            block = q[np.ix_(idx, idx)]
            free = np.linalg.solve(block, mu[idx])
            bordered = np.zeros((size + 1, size + 1))
            bordered[:size, :size] = block
            bordered[:size, size] = bordered[size, :size] = 1.0
            tight = np.linalg.solve(bordered, np.r_[mu[idx], 1.0])
            for selected, multiplier in ((free, 0.0), (tight[:-1], tight[-1])):
                if selected.min() < -1e-10 or selected.sum() > 1 + 1e-10:
                    continue
                if multiplier < -1e-10:
                    continue
                w = np.zeros(mu.size)
                w[idx] = np.maximum(selected, 0.0)
                if w.sum() > 1.0:  # Remove floating-point overshoot only.
                    w /= w.sum()
                candidates.append((w, float(max(multiplier, 0.0))))
    w, multiplier = max(
        candidates, key=lambda pair: portfolio_objective(pair[0], mu, cov, gamma)
    )
    residual = portfolio_kkt_residual(w, mu, cov, gamma, multiplier)
    scale = 1 + np.max(np.abs(mu)) + np.max(np.abs(q))
    if residual > 1e-8 * scale:
        raise ArithmeticError("No numerically certified active-set solution")
    return PortfolioSolution(
        tuple(map(float, w)), float(max(0, 1 - w.sum())),
        portfolio_objective(w, mu, cov, gamma), multiplier, residual,
    )


def initial_law_tilt(initial, transition, rewards, temperature=1.0):
    """Compare global reward tilting with fixed-initial-law conditional tilt."""
    mu, p, reward = map(lambda x: np.asarray(x, dtype=float),
                        (initial, transition, rewards))
    if (mu.ndim != 1 or reward.ndim != 1 or mu.size == 0 or reward.size == 0
            or p.shape != (mu.size, reward.size)):
        raise ValueError("Initial, transition, and reward dimensions disagree")
    if not all(np.isfinite(x).all() for x in (mu, p, reward)):
        raise ValueError("Inputs must be finite")
    if min(mu.min(), p.min()) < 0 or not np.isclose(mu.sum(), 1, rtol=0, atol=1e-12):
        raise ValueError("Initial probabilities are invalid")
    if not np.allclose(p.sum(axis=1), 1, rtol=0, atol=1e-12):
        raise ValueError("Transition rows must sum to one")
    if not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("Temperature must be strictly positive")
    with np.errstate(divide="ignore"):
        log_mu, log_p = np.log(mu), np.log(p)
    log_weight = reward / temperature
    log_h = logsumexp(log_p + log_weight, axis=1)
    log_z = logsumexp(log_mu + log_h)
    conditional = np.exp(log_p + log_weight - log_h[:, None])
    initial_star = np.exp(log_mu + log_h - log_z)
    fixed_terminal = mu @ conditional
    global_terminal = np.exp(
        logsumexp(log_mu[:, None] + log_p, axis=0) + log_weight - log_z
    )
    corrected_terminal = initial_star @ conditional
    mask = mu > 0
    initial_kl = float(np.sum(mu[mask] * (log_z - log_h[mask])))
    fixed_value = float(temperature * (mu @ log_h))
    global_value = float(temperature * log_z)
    return {
        "fixed_initial_terminal": fixed_terminal.tolist(),
        "global_tilt_terminal": global_terminal.tolist(),
        "corrected_initial": initial_star.tolist(),
        "corrected_terminal": corrected_terminal.tolist(),
        "fixed_initial_value": fixed_value,
        "global_value": global_value,
        "value_gap": global_value - fixed_value,
        "initial_kl": initial_kl,
        "value_gap_identity_residual": abs(
            global_value - fixed_value - temperature * initial_kl
        ),
        "terminal_total_variation": float(
            0.5 * np.sum(np.abs(fixed_terminal - global_terminal))
        ),
    }


def gaussian_lq_value(t, x, *, horizon, sigma, kappa, temperature, target):
    """Value for dX=sigma*u*dt+sigma*dW and terminal -kappa*(X-y)^2/2."""
    if not 0 <= t <= horizon or min(sigma, kappa, temperature) <= 0:
        raise ValueError("Require valid time and positive scalar coefficients")
    ratio = kappa * sigma**2 * (horizon - t) / temperature
    return (-0.5 * kappa * (x - target)**2 / (1 + ratio)
            - 0.5 * temperature * math.log1p(ratio))


def gaussian_lq_control(t, x, *, horizon, sigma, kappa, temperature, target):
    """Optimal Brownian-channel control, not the drift sigma*u itself."""
    if not 0 <= t <= horizon or min(sigma, kappa, temperature) <= 0:
        raise ValueError("Require valid time and positive scalar coefficients")
    return -sigma * kappa * (x - target) / (
        temperature + kappa * sigma**2 * (horizon - t)
    )


def gaussian_lq_checks():
    params = dict(horizon=1.5, sigma=0.9, kappa=1.7,
                  temperature=0.8, target=0.6)
    x0, step = -0.4, 1e-4
    residuals = []
    control_errors = []
    for t in np.linspace(0.1, params["horizon"] - 0.1, 9):
        for x in np.linspace(-2, 2, 9):
            v = gaussian_lq_value(t, x, **params)
            vt = (gaussian_lq_value(t + step, x, **params)
                  - gaussian_lq_value(t - step, x, **params)) / (2 * step)
            vx = (gaussian_lq_value(t, x + step, **params)
                  - gaussian_lq_value(t, x - step, **params)) / (2 * step)
            vxx = (gaussian_lq_value(t, x + step, **params) - 2 * v
                   + gaussian_lq_value(t, x - step, **params)) / step**2
            residuals.append(abs(vt + 0.5 * params["sigma"]**2 * vxx
                                 + params["sigma"]**2 * vx**2
                                 / (2 * params["temperature"])))
            control_errors.append(abs(
                gaussian_lq_control(t, x, **params)
                - params["sigma"] * vx / params["temperature"]
            ))
    variance = params["sigma"]**2 * params["horizon"]

    def tilted_density(x):
        return math.exp(-(x-x0)**2 / (2*variance)
                        - params["kappa"]*(x-params["target"])**2
                        / (2*params["temperature"])) / math.sqrt(2*math.pi*variance)

    moments = [quad(lambda x: x**j * tilted_density(x), -np.inf, np.inf,
                    epsabs=1e-11, epsrel=1e-11)[0] for j in range(3)]
    q_mean = moments[1] / moments[0]
    q_variance = moments[2] / moments[0] - q_mean**2
    denominator = params["temperature"] + params["kappa"] * variance
    exact_mean = (params["temperature"] * x0
                  + params["kappa"] * variance * params["target"]) / denominator
    exact_variance = variance * params["temperature"] / denominator
    return {
        "parameters": {**params, "initial_state": x0},
        "derivative_oracle": "central finite differences; 81 interior points",
        "terminal_oracle": "SciPy quadrature of tilted baseline Gaussian",
        "max_hjb_residual": float(max(residuals)),
        "max_control_gradient_error": float(max(control_errors)),
        "value_quadrature_error": abs(gaussian_lq_value(0, x0, **params)
                                      - params["temperature"]*math.log(moments[0])),
        "mean_error": abs(exact_mean - q_mean),
        "variance_error": abs(exact_variance - q_variance),
        "terminal_mean": exact_mean,
        "terminal_variance": exact_variance,
        "scope": "Known scalar quadratic target; no learned multimodal generator",
    }


def run_checks():
    """Return JSON-serializable results, failing if independent oracles disagree."""
    cases = []
    for index in range(30):
        seed = 20261213 + index
        rng = np.random.default_rng(seed)
        n = 2 + index % 5
        matrix = rng.normal(size=(n, n))
        covariance = matrix @ matrix.T / n + 0.1 * np.eye(n)
        mu = rng.uniform(-0.3, 1.4, size=n)
        gamma = float(rng.uniform(0.25, 3.0))
        solution = solve_portfolio_qp(mu, covariance, gamma)
        oracle = minimize(
            lambda w: -portfolio_objective(w, mu, covariance, gamma),
            np.zeros(n), jac=lambda w: gamma * covariance @ w - mu,
            bounds=[(0, 1)] * n,
            constraints=[{"type": "ineq", "fun": lambda w: 1 - w.sum(),
                          "jac": lambda w: -np.ones(n)}],
            method="SLSQP", options={"ftol": 1e-13, "maxiter": 1000},
        )
        difference = abs(solution.objective + float(oracle.fun))
        if not oracle.success or difference > 1e-9 or solution.kkt_residual > 1e-8:
            raise AssertionError(f"Portfolio oracle disagrees at seed {seed}")
        cases.append({"seed": seed, "dimension": n, "gamma": gamma,
                      "solution": asdict(solution), "slsqp_success": bool(oracle.success),
                      "objective_difference": difference,
                      "max_weight_difference": float(np.max(np.abs(
                          np.asarray(solution.weights) - oracle.x)))})
    covariance = np.array([[1, 0.9, 0], [0.9, 1, 0], [0, 0, 1]])
    mu, gamma = np.array([1, 1, 0.8]), 2.0
    full = solve_portfolio_qp(mu, covariance, gamma)
    diagonal = solve_portfolio_qp(mu, np.diag(np.diag(covariance)), gamma)
    diagonal_true_value = portfolio_objective(diagonal.weights, mu, covariance, gamma)
    counterexample = initial_law_tilt(
        [0.5, 0.5], [[0.9, 0.1], [0.1, 0.9]], [math.log(9), 0]
    )
    deterministic = initial_law_tilt(
        [1, 0], [[0.9, 0.1], [0.1, 0.9]], [math.log(9), 0]
    )
    gaussian = gaussian_lq_checks()
    if full.objective - diagonal_true_value <= 0.05:
        raise AssertionError("Correlation counterexample lost its utility gap")
    if counterexample["terminal_total_variation"] <= 0.15:
        raise AssertionError("Random initial-law counterexample did not separate")
    if deterministic["terminal_total_variation"] > 1e-12:
        raise AssertionError("Deterministic initial law should agree")
    if gaussian["max_hjb_residual"] > 1e-6:
        raise AssertionError("Gaussian HJB finite-difference check failed")
    for key in ("value_quadrature_error", "mean_error", "variance_error"):
        if gaussian[key] > 1e-9:
            raise AssertionError(f"Gaussian quadrature failed: {key}")
    return {
        "scope": "Finite mathematical validation only; not a trained or evaluated LLM",
        "portfolio_qp": {
            "case_count": len(cases),
            "oracle": "Independent SciPy SLSQP vs exhaustive active-set linear solves",
            "max_kkt_residual": max(c["solution"]["kkt_residual"] for c in cases),
            "max_objective_difference": max(c["objective_difference"] for c in cases),
            "max_weight_difference": max(c["max_weight_difference"] for c in cases),
            "cases": cases,
        },
        "covariance_counterexample": {
            "returns": mu.tolist(), "covariance": covariance.tolist(), "gamma": gamma,
            "full_covariance": asdict(full), "diagonal_policy": asdict(diagonal),
            "diagonal_policy_true_value": diagonal_true_value,
            "true_objective_gap": full.objective - diagonal_true_value,
            "scope": "Known synthetic covariance; not evidence of learned causal covariance",
        },
        "initial_law_counterexample": counterexample,
        "deterministic_initial_law": deterministic,
        "gaussian_lq": gaussian,
    }


if __name__ == "__main__":
    print(json.dumps(run_checks(), indent=2, allow_nan=False))
