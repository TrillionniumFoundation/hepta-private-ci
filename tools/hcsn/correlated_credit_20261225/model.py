"""Terminal supervision with one shared Gaussian pressure and analytic EM.

The latent Gaussian quadrature is an explicit positive discrete approximation.
No hidden writes, latent pressure samples, or true weights enter a fitted update.
"""

import numpy as np
from numpy.polynomial.hermite import hermgauss
from scipy.special import ndtr

ROOT = np.sqrt(2.0 * np.pi)


def validate(data):
    X, d, y = (np.asarray(a, dtype=np.float64) for a in data)
    if X.ndim != 3 or min(X.shape) < 1:
        raise ValueError("X must have shape (samples, steps, features)")
    n, steps, _ = X.shape
    if d.shape != (n, steps + 1) or y.shape != (n,):
        raise ValueError("symbol shapes")
    if not all(np.isfinite(a).all() for a in (X, d, y)):
        raise ValueError("nonfinite observations")
    if not np.isin(d, [-1.0, 1.0]).all() or not np.isin(y, [-1.0, 1.0]).all():
        raise ValueError("symbols must be minus or plus one")
    if not (d == y[:, None]).any(axis=1).all():
        raise ValueError("impossible observed symbol")
    return X, d, y


def sample(rng, n, steps, w, kappa, tau=0.25):
    """Return observed inputs, symbols, and endpoint only."""
    X = rng.normal(size=(n, steps, len(w)))
    d = (2 * rng.integers(0, 2, size=(n, steps + 1)) - 1).astype(float)
    pressure = rng.normal(size=(n, 1))
    writes = X @ w + kappa * pressure + tau * rng.normal(size=(n, steps)) > 0
    last = np.where(writes, np.arange(1, steps + 1), 0).max(axis=1)
    return X, d, d[np.arange(n), last]


class SharedPressure:
    def __init__(self, data, nodes=64, tau=0.25, lam=None, pressure_lam=1.0):
        self.X, self.d, self.y = validate(data)
        self.n, self.steps, self.dim = self.X.shape
        if not isinstance(nodes, int) or nodes < 1 or nodes > 256:
            raise ValueError("quadrature nodes")
        if not np.isfinite(tau) or tau <= 0:
            raise ValueError("positive noise scale required")
        self.tau = float(tau)
        self.lam = float(self.dim if lam is None else lam)
        self.pressure_lam = float(pressure_lam)
        if min(self.lam, self.pressure_lam) < 0 or not np.isfinite(
            [self.lam, self.pressure_lam]
        ).all():
            raise ValueError("nonnegative finite prior precisions")
        z, weights = hermgauss(nodes)
        self.nodes, self.weights = np.sqrt(2) * z, weights / np.sqrt(np.pi)
        self.flat = self.X.reshape(-1, self.dim)
        self.match = (self.d == self.y[:, None]).astype(float)

    def terms(self, w, kappa):
        w = np.asarray(w, dtype=float)
        if w.shape != (self.dim,) or not np.isfinite(w).all():
            raise ValueError("finite weight vector required")
        if not np.isfinite(kappa) or kappa < 0:
            raise ValueError("nonnegative finite pressure scale required")
        mu = self.X @ w
        t = (mu[:, None, :] + kappa * self.nodes[None, :, None]) / self.tau
        p, q = ndtr(t), ndtr(-t)
        prefix = np.empty((self.n, len(self.nodes), self.steps + 1))
        prefix[:, :, 0] = self.match[:, None, 0]
        for j in range(self.steps):
            prefix[:, :, j + 1] = (
                p[:, :, j] * self.match[:, None, j + 1]
                + q[:, :, j] * prefix[:, :, j]
            )
        tail = np.ones_like(q)
        tail[:, :, :-1] = np.cumprod(q[:, :, 1:][:, :, ::-1], axis=2)[:, :, ::-1]
        evidence = prefix[:, :, -1] @ self.weights
        if (
            not np.isfinite(evidence).all()
            or evidence.min() <= 1e-250
            or evidence.max() > 1 + 1e-12
        ):
            raise ArithmeticError("invalid integrated evidence")
        un_e = prefix[:, :, 1:] * tail
        un_b = (
            self.tau * np.exp(-0.5 * t * t) / ROOT
            * (self.match[:, None, 1:] - prefix[:, :, :-1]) * tail
        )
        weighted = self.weights[None, :, None] / evidence[:, None, None]

        def integrate(value, power=0):
            return np.sum(
                weighted * value * self.nodes[None, :, None] ** power, axis=1
            )

        e, b = integrate(un_e), integrate(un_b)
        if e.min() < -1e-12 or e.max() > 1 + 1e-10:
            raise ArithmeticError("suffix exposure outside unit interval")
        return {
            "evidence": evidence, "mu": mu, "e": e, "b": b,
            "ez": integrate(un_e, 1), "ez2": integrate(un_e, 2),
            "bz": integrate(un_b, 1),
        }

    def objective_gradient(self, w, kappa, joint=False):
        t = self.terms(w, kappa)
        objective = -np.log(t["evidence"]).sum() + 0.5 * self.lam * (w @ w)
        grad = -self.flat.T @ t["b"].ravel() / self.tau**2 + self.lam * w
        if joint:
            objective += 0.5 * self.pressure_lam * kappa**2
            gk = -t["bz"].sum() / self.tau**2 + self.pressure_lam * kappa
            grad = np.r_[grad, gk]
        return float(objective), grad

    def em_step(self, w, kappa, joint=False, mode="suffix"):
        if mode not in ("suffix", "full"):
            raise ValueError("EM mode")
        t = self.terms(w, kappa)
        e, b = t["e"], t["b"]
        if mode == "full" and joint:
            raise ValueError("joint update uses the suffix augmentation")
        if mode == "full":
            e = np.ones_like(e)
        H = self.flat.T @ (e.ravel()[:, None] * self.flat)
        H += self.lam * self.tau**2 * np.eye(self.dim)
        if not joint:
            rhs = self.flat.T @ (e * t["mu"] + b).ravel()
            return np.linalg.solve(H, rhs), float(kappa)
        cross = self.flat.T @ t["ez"].ravel()
        joint_H = np.empty((self.dim + 1, self.dim + 1))
        joint_H[:-1, :-1] = H
        joint_H[:-1, -1] = joint_H[-1, :-1] = cross
        joint_H[-1, -1] = t["ez2"].sum() + self.pressure_lam * self.tau**2
        rw = self.flat.T @ (e * t["mu"] + kappa * t["ez"] + b).ravel()
        rk = (t["ez"] * t["mu"] + kappa * t["ez2"] + t["bz"]).sum()
        answer = np.linalg.solve(joint_H, np.r_[rw, rk])
        if answer[-1] < 0:
            return np.linalg.solve(H, rw), 0.0
        if not np.isfinite(answer).all():
            raise ArithmeticError("nonfinite EM update")
        return answer[:-1], float(answer[-1])

    def metrics(self, w, kappa):
        observed = self.terms(w, kappa)["evidence"]
        # Binary endpoint: probability of the other symbol is the complement.
        # NLL uses the observed tail directly to avoid subtractive cancellation.
        positive = np.where(self.y > 0, observed, 1 - observed)
        predicted = np.where(positive > 0.5, 1.0, -1.0)
        return {
            "nll": float(-np.log(observed).mean()),
            "accuracy": float((predicted == self.y).mean()),
        }
