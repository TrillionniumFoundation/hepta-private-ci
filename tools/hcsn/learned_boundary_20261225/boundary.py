"""Learned distance/boundary and drift for independent first-passage episodes.

The membrane restarts at every window; only the last symbol persists.
Boundary updates optimize the observed likelihood. Only the conditional drift
step uses stopped-path EM; changing a boundary is not an EM step in that model.
"""
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
import sys
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.optimize import brentq
from scipy.special import expit

_FIXED = Path(__file__).resolve().parents[1] / "first_passage_credit_20261225"
_SOURCE = _FIXED / "first_passage.py"
FIXED_SOURCE_SHA256 = "e53528e5a2def00b00d2c39fee5f06e2455a6b1a95a1b61e1691cf87bd6fac83"
if hashlib.sha256(_SOURCE.read_bytes()).hexdigest() != FIXED_SOURCE_SHA256:
    raise RuntimeError("fixed first-passage dependency identity differs")
sys.path.insert(0, str(_FIXED))
from first_passage import kernel, mills, mills_difference

LOG_ROOT = .5 * math.log(2 * math.pi)


def probability_terms(distance, drift, sigma, window):
    """Stable hit/survival values and exact-real x/nu probability derivatives."""
    x, nu, s, t = np.broadcast_arrays(*[
        np.asarray(a, dtype=np.float64) for a in (distance, drift, sigma, window)])
    if not x.size or not all(np.isfinite(a).all() for a in (x, nu, s, t)):
        raise ValueError("nonempty finite inputs required")
    if any(np.any((a < 1e-12) | (a > 1e8)) for a in (x, s, t)):
        raise ValueError("distance/sigma/window outside qualified physical range")
    if np.any(np.abs(nu) > 1e12):
        raise ValueError("drift outside qualified physical range")
    z, u = x / s / np.sqrt(t), nu / s * np.sqrt(t)
    if np.any((z < 1e-8) | (z > 12) | (np.abs(u) > 8)):
        raise ValueError("outside qualified z/u range")
    minus, plus = mills(z - u), mills(z + u)
    log_phi = -.5 * (z + u) ** 2 - LOG_ROOT
    raw_p = log_phi + np.log(minus + plus)
    raw_q = log_phi + np.log(2 * z) + np.log(mills_difference(-u, z))
    smaller = raw_p <= -math.log(2)
    log_p, log_q = np.empty_like(raw_p), np.empty_like(raw_q)
    log_p[smaller] = raw_p[smaller]
    log_q[smaller] = np.log1p(-np.exp(raw_p[smaller]))
    log_q[~smaller] = raw_q[~smaller]
    log_p[~smaller] = np.log1p(-np.exp(raw_q[~smaller]))
    p, q = np.exp(log_p), np.exp(log_q)
    shape = 1 + u * minus
    if np.any(shape <= 0):
        raise ArithmeticError("positive boundary derivative factor required")
    px = -2 * np.exp(log_phi + np.log(shape)) / s / np.sqrt(t)
    pn = -2 * x / s ** 2 * np.exp(log_phi + np.log(minus))
    if (not all(np.isfinite(a).all() for a in (p, q, px, pn, log_p, log_q))
            or np.any(log_p > 0) or np.any(log_q > 0)
            or np.max(np.abs(p + q - 1)) > 2e-14
            or np.any(px >= 0) or np.any(pn >= 0)):
        raise ArithmeticError("probability/shape derivative invariant failed")
    return dict(hit=p, survival=q, log_hit=log_p, log_survival=log_q,
                d_hit_distance=px, d_hit_drift=pn, z=z, u=u)


def invert_log_survival(log_survival, drift, sigma, window):
    """Unique distance for an explicitly supplied survival target, within profile."""
    if (not np.isfinite([log_survival, drift, sigma, window]).all()
            or log_survival >= 0 or not 1e-12 <= sigma <= 1e8
            or not 1e-12 <= window <= 1e8 or abs(drift) > 1e12):
        raise ValueError("finite negative log survival and qualified scales required")
    scale, u = sigma * math.sqrt(window), drift / sigma * math.sqrt(window)
    lo, hi = max(1e-8, 1e-12 / scale), min(12., 1e8 / scale)
    if abs(u) > 8 or not lo < hi:
        raise ValueError("empty qualified inverse domain")
    calls = 0
    def residual(z):
        nonlocal calls
        calls += 1
        return float(probability_terms(z, u, 1., 1.)["log_survival"]) - log_survival
    if residual(lo) > 0 or residual(hi) < 0:
        raise ValueError("target outside reachable qualified survival interval")
    z = brentq(residual, lo, hi, xtol=5e-15, rtol=4*np.finfo(float).eps)
    value = probability_terms(z * scale, drift, sigma, window)
    return dict(distance=z * scale, z=z, log_survival=float(value["log_survival"]),
                dx_dlog_survival=float(-value["survival"] / value["d_hit_distance"]),
                evaluations=calls)


@dataclass(frozen=True)
class Observation:
    features: np.ndarray
    boundary_features: np.ndarray
    sigma: np.ndarray
    window: np.ndarray
    symbols: np.ndarray
    label: np.ndarray


class LearnedBoundaryWrite:
    """Only fixed observed features and final symbols are accepted by the solver."""
    def __init__(self, observation, distance_floor=.15, lam_w=.002, lam_eta=.002):
        x = np.array(observation.features, dtype=np.float64, copy=True)
        a = np.array(observation.boundary_features, dtype=np.float64, copy=True)
        if (x.ndim != 3 or a.ndim != 3 or min(x.shape) < 1 or min(a.shape) < 1
                or a.shape[:2] != x.shape[:2]
                or not np.isfinite(x).all() or not np.isfinite(a).all()):
            raise ValueError("finite matching N x K feature tensors required")
        n, k, d = x.shape
        symbols = np.array(observation.symbols, dtype=np.float64, copy=True)
        label = np.array(observation.label, dtype=np.float64, copy=True)
        if (symbols.shape != (n, k + 1) or label.shape != (n,)
                or not np.isin(symbols, [-1., 1.]).all()
                or not np.isin(label, [-1., 1.]).all()):
            raise ValueError("binary symbols and terminal labels required")
        if (not np.isfinite([distance_floor, lam_w, lam_eta]).all()
                or distance_floor <= 0 or lam_w <= 0 or lam_eta < 0):
            raise ValueError("positive distance floor/drift ridge and nonnegative boundary ridge required")
        fixed = [np.array(np.broadcast_to(np.asarray(v, dtype=np.float64), (n, k)), copy=True)
                 for v in (observation.sigma, observation.window)]
        probability_terms(distance_floor + math.log(2), np.zeros((n, k)), *fixed)
        self.X, self.A, self.sigma, self.window = x, a, *fixed
        self.symbols, self.y = symbols, label
        self.match = (symbols == label[:, None]).astype(np.float64)
        self.n, self.steps, self.dim, self.boundary_dim = n, k, d, a.shape[-1]
        self.distance_floor, self.lam_w, self.lam_eta = float(distance_floor), float(lam_w), float(lam_eta)
        for item in (self.X, self.A, self.sigma, self.window, self.symbols, self.y, self.match):
            item.setflags(write=False)

    def state(self, theta):
        theta = np.asarray(theta, dtype=np.float64)
        if theta.shape != (self.dim + self.boundary_dim,) or not np.isfinite(theta).all():
            raise ValueError("finite drift/boundary parameter vector required")
        w, eta = theta[:self.dim], theta[self.dim:]
        with np.errstate(over="ignore", invalid="ignore"):
            a_eta, drift = self.A @ eta, self.X @ w
            distance = self.distance_floor + np.logaddexp(0, a_eta)
        if not np.isfinite(distance).all() or not np.isfinite(drift).all():
            raise ArithmeticError("non-finite distance or drift")
        return w, eta, distance, drift, expit(a_eta)

    def evaluate(self, theta, gradient=True, moments=False):
        w, eta, distance, drift, chain = self.state(theta)
        v = probability_terms(distance, drift, self.sigma, self.window)
        p, q = v["hit"], v["survival"]
        f = np.empty((self.steps + 1, self.n, 2))
        f[0, :, 1], f[0, :, 0] = self.match[:, 0], 1 - self.match[:, 0]
        for j in range(self.steps):
            current = q[:, j, None] * f[j]
            write = p[:, j] * f[j].sum(1)
            current[:, 1] += write * self.match[:, j + 1]
            current[:, 0] += write * (1 - self.match[:, j + 1])
            f[j + 1] = current
        evidence = f[-1, :, 1]
        if (not np.isfinite(evidence).all() or np.any(evidence < 1e-200)
                or np.any(evidence > 1 + 2e-12)):
            raise ArithmeticError("endpoint evidence outside qualified range")
        with np.errstate(over="ignore", invalid="ignore"):
            nll = -np.log(evidence).mean()
            objective = nll + .5 * self.lam_w * (w @ w) + .5 * self.lam_eta * (eta @ eta)
        if not np.isfinite(objective):
            raise ArithmeticError("non-finite objective")
        result = dict(objective=float(objective), nll=float(nll), evidence=evidence,
                      distance=distance, drift=drift, kernel=v)
        if not gradient and not moments:
            return result
        scale = np.empty((self.n, self.steps))
        es, ed = np.empty_like(scale), np.empty_like(scale)
        stopped = kernel(distance, drift, self.sigma, self.window) if moments else None
        future = np.zeros((self.n, 2))
        future[:, 1] = 1
        for j in range(self.steps - 1, -1, -1):
            m = self.match[:, j + 1]
            chosen = m * future[:, 1] + (1 - m) * future[:, 0]
            h1, h0 = f[j].sum(1) * chosen, (f[j] * future).sum(1)
            if np.max(np.abs((p[:, j] * h1 + q[:, j] * h0) / evidence - 1)) > 3e-11:
                raise ArithmeticError("posterior normalization failed")
            scale[:, j] = -(h1 - h0) / evidence
            if moments:
                es[:, j] = (stopped["hit_time"][:, j] * h1 +
                            self.window[:, j] * q[:, j] * h0) / evidence
                ed[:, j] = (-distance[:, j] * p[:, j] * h1 +
                            stopped["survivor_displacement"][:, j] * h0) / evidence
            future = q[:, j, None] * future + p[:, j, None] * chosen[:, None]
        with np.errstate(over="ignore", invalid="ignore"):
            gw = np.einsum("nkd,nk->d", self.X, scale * v["d_hit_drift"]) / self.n + self.lam_w * w
            ge = np.einsum("nkq,nk->q", self.A, scale * v["d_hit_distance"] * chain) / self.n + self.lam_eta * eta
        grad = np.concatenate((gw, ge))
        if not np.isfinite(grad).all():
            raise ArithmeticError("non-finite joint gradient")
        result["gradient"] = grad
        if moments:
            if (not np.isfinite(es).all() or not np.isfinite(ed).all()
                    or np.any(es <= 0) or np.any(es > self.window * (1 + 3e-11))):
                raise ArithmeticError("invalid posterior stopped moments")
            result.update(expected_time=es, expected_displacement=ed)
        return result

    def objective_gradient(self, theta):
        v = self.evaluate(theta)
        return v["objective"], v["gradient"]

    def objective(self, theta):
        return self.evaluate(theta, gradient=False)["objective"]

    def gem_step(self, theta, lower, upper, max_backtracks=30):
        """Conditional drift EM/GEM, then observed-likelihood boundary descent."""
        theta = np.array(theta, dtype=np.float64, copy=True)
        lower, upper = np.asarray(lower, dtype=float), np.asarray(upper, dtype=float)
        if (lower.shape != theta.shape or upper.shape != theta.shape
                or not np.isfinite(lower).all() or not np.isfinite(upper).all()
                or np.any(lower >= upper) or np.any(theta < lower) or np.any(theta > upper)):
            raise ValueError("finite ordered bounds containing parameters required")
        if not isinstance(max_backtracks, int) or isinstance(max_backtracks, bool) or max_backtracks < 1:
            raise ValueError("positive integer line search budget required")
        start = self.evaluate(theta, moments=True)
        flat = self.X.reshape(-1, self.dim)
        weights = (start["expected_time"] / self.sigma ** 2).ravel() / self.n
        normal = flat.T @ (weights[:, None] * flat) + self.lam_w * np.eye(self.dim)
        rhs = flat.T @ (start["expected_displacement"] / self.sigma ** 2).ravel() / self.n
        proposed = cho_solve(cho_factor(normal, lower=True, check_finite=True), rhs, check_finite=True)
        if not np.isfinite(proposed).all():
            raise ArithmeticError("non-finite conditional EM proposal")
        w = theta[:self.dim]
        direction = np.clip(proposed, lower[:self.dim], upper[:self.dim]) - w
        gw = start["gradient"][:self.dim]
        if gw @ direction >= 0:
            direction = np.clip(w - gw, lower[:self.dim], upper[:self.dim]) - w
        q_before = .5 * w @ normal @ w - rhs @ w
        drift_alpha, drift_backtracks, calls = 0., 0, 1
        for bt in range(max_backtracks):
            alpha = .5 ** bt
            candidate = theta.copy()
            candidate[:self.dim] += alpha * direction
            wc = candidate[:self.dim]
            q_after = .5 * wc @ normal @ wc - rhs @ wc
            trial = self.objective(candidate)
            calls += 1
            if q_after <= q_before and trial <= start["objective"]:
                theta, drift_alpha, drift_backtracks = candidate, alpha, bt
                break
        middle = self.evaluate(theta)
        calls += 1
        eta, ge = theta[self.dim:], middle["gradient"][self.dim:]
        boundary_alpha, boundary_backtracks = 0., 0
        for bt in range(max_backtracks):
            alpha = .5 ** bt
            displacement = np.clip(eta - alpha * ge, lower[self.dim:], upper[self.dim:]) - eta
            candidate = theta.copy()
            candidate[self.dim:] += displacement
            trial = self.objective(candidate)
            calls += 1
            if trial <= middle["objective"] + 1e-4 * (ge @ displacement):
                theta, boundary_alpha, boundary_backtracks = candidate, alpha, bt
                break
        final_value = self.objective(theta)
        calls += 1
        if final_value > start["objective"]:
            raise ArithmeticError("GEM/observed-boundary descent increased objective")
        return theta, dict(before=start["objective"], after=final_value,
                           drift_alpha=drift_alpha, boundary_alpha=boundary_alpha,
                           drift_backtracks=drift_backtracks, boundary_backtracks=boundary_backtracks,
                           objective_calls=calls, unconstrained_em_inside_box=bool(
                               np.all(proposed >= lower[:self.dim]) and np.all(proposed <= upper[:self.dim])))
