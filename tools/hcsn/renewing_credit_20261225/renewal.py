"""Last-write supervision with renewing pressure and exact finite-state EM."""

from pathlib import Path
import sys
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import ndtr

BASE = Path(__file__).resolve().parent.parent / "correlated_credit_20261225"
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
from model import ROOT, SharedPressure


class RenewingPressure(SharedPressure):
    def __init__(self, data, **configuration):
        super().__init__(data, **configuration)
        self.X, self.d, self.y = [v.copy() for v in (self.X, self.d, self.y)]
        self.flat = self.X.reshape(-1, self.dim)
        for value in (self.X, self.flat, self.d, self.y, self.match, self.nodes, self.weights):
            value.setflags(write=False)
        self._normal_factor = None
        self._normal_configuration = None

    def terms(self, w, kappa, alpha, moments=True):
        w = np.asarray(w, dtype=float)
        if w.shape != (self.dim,) or not np.isfinite(w).all():
            raise ValueError("finite weight vector required")
        if not np.isfinite([kappa, alpha]).all() or kappa < 0 or not 0 <= alpha <= 1:
            raise ValueError("finite pressure and persistence required")
        mu = self.X @ w
        t = (mu[:, None, :] + kappa*self.nodes[None, :, None])/self.tau
        p, q = ndtr(t), ndtr(-t)
        n, count, steps = p.shape
        post = np.empty((steps+1, n, count, 2))
        post[0, :, :, 1] = self.weights[None, :]*self.match[:, 0, None]
        post[0, :, :, 0] = self.weights[None, :]*(1-self.match[:, 0, None])
        weight = self.weights[None, :, None]
        for j in range(steps):
            incoming = post[j]
            if j:
                incoming = alpha*incoming+(1-alpha)*weight*incoming.sum(1, keepdims=True)
            updated = q[:, :, j, None]*incoming
            write = p[:, :, j]*incoming.sum(2)
            matches = self.match[:, j+1, None]
            updated[:, :, 1] += write*matches
            updated[:, :, 0] += write*(1-matches)
            post[j+1] = updated
        evidence = post[-1, :, :, 1].sum(1)
        if (
            not np.isfinite(evidence).all() or evidence.min() <= 1e-250
            or evidence.max() > 1+1e-12
        ):
            raise ArithmeticError("invalid endpoint evidence")
        if not moments:
            return dict(evidence=evidence, mu=mu)
        phi = self.tau*np.exp(-0.5*t*t)/ROOT
        fields = {name: np.zeros((n, steps)) for name in ["b", "bz", "ez", "ez2"]}
        hold = np.zeros((n, max(steps-1, 0)))
        alpha_score = np.zeros(n)
        future = np.zeros((n, count, 2))
        future[:, :, 1] = 1
        for j in range(steps-1, -1, -1):
            incoming = post[j]
            if j:
                incoming = alpha*incoming+(1-alpha)*weight*incoming.sum(1, keepdims=True)
            matches = self.match[:, j+1, None]
            selected = matches*future[:, :, 1]+(1-matches)*future[:, :, 0]
            before = q[:, :, j, None]*future+p[:, :, j, None]*selected[:, :, None]
            posterior = (incoming*before).sum(2)/evidence[:, None]
            moment = phi[:, :, j]*(
                incoming.sum(2)*selected-(incoming*future).sum(2)
            )/evidence[:, None]
            if np.max(abs(posterior.sum(1)-1)) > 2e-10:
                raise ArithmeticError("pressure posterior normalization")
            fields["b"][:, j] = moment.sum(1)
            fields["bz"][:, j] = moment @ self.nodes
            fields["ez"][:, j] = posterior @ self.nodes
            fields["ez2"][:, j] = posterior @ (self.nodes*self.nodes)
            if j:
                same = (post[j]*before).sum((1, 2))/evidence
                refresh = (
                    post[j].sum(1)*(before*weight).sum(1)
                ).sum(1)/evidence
                hold[:, j-1] = alpha*same
                if np.max(abs(alpha*same+(1-alpha)*refresh-1)) > 2e-10:
                    raise ArithmeticError("renewal posterior normalization")
                alpha_score += same-refresh
                future = alpha*before+(1-alpha)*(before*weight).sum(1, keepdims=True)
        if hold.size and (hold.min() < -1e-12 or hold.max() > 1+1e-10):
            raise ArithmeticError("invalid hold posterior")
        return dict(fields, evidence=evidence, mu=mu, hold=hold, alpha_score=alpha_score)

    def objective(self, w, kappa, alpha, joint_kappa=False):
        observed = self.terms(w, kappa, alpha, moments=False)["evidence"]
        value = -np.log(observed).sum()+.5*self.lam*(w@w)
        if joint_kappa:
            value += .5*self.pressure_lam*kappa*kappa
        return float(value)

    def objective_gradient(self, w, kappa, alpha, joint_kappa=False, joint_alpha=False):
        values = self.terms(w, kappa, alpha)
        objective = -np.log(values["evidence"]).sum()+0.5*self.lam*(w@w)
        gradient = -self.flat.T @ values["b"].ravel()/self.tau**2+self.lam*w
        if joint_kappa:
            objective += 0.5*self.pressure_lam*kappa*kappa
            gradient = np.r_[gradient, -values["bz"].sum()/self.tau**2+self.pressure_lam*kappa]
        if joint_alpha:
            gradient = np.r_[gradient, -values["alpha_score"].sum()]
        return float(objective), gradient

    def em_step(self, w, kappa, alpha, learn_kappa=False, learn_alpha=False):
        values = self.terms(w, kappa, alpha)
        if self._normal_factor is None or self._normal_configuration != (self.lam, self.tau):
            normal = self.flat.T @ self.flat+self.lam*self.tau**2*np.eye(self.dim)
            self._normal_factor = cho_factor(normal, lower=True, check_finite=True)
            self._normal_configuration = (self.lam, self.tau)
        if learn_kappa:
            cross = self.flat.T @ values["ez"].ravel()
            rw = self.flat.T @ (
                values["mu"]+kappa*values["ez"]+values["b"]
            ).ravel()
            rk = (
                values["ez"]*values["mu"]+kappa*values["ez2"]+values["bz"]
            ).sum()
            u, v = cho_solve(self._normal_factor, np.column_stack((rw, cross))).T
            schur = values["ez2"].sum()+self.pressure_lam*self.tau**2-cross@v
            if not np.isfinite(schur) or schur <= 0:
                raise ArithmeticError("positive pressure Schur complement required")
            new_kappa = max(0.0, float((rk-cross@u)/schur))
            new_w = u-v*new_kappa
        else:
            rhs = self.flat.T @ (values["mu"]+values["b"]).ravel()
            new_w = cho_solve(self._normal_factor, rhs)
            new_kappa = float(kappa)
        if learn_alpha:
            if self.steps < 2:
                raise ValueError("persistence requires at least two steps")
            new_alpha = float(np.clip(values["hold"].mean(), 0, 1))
        else:
            new_alpha = float(alpha)
        if not np.isfinite(np.r_[new_w, new_kappa, new_alpha]).all():
            raise ArithmeticError("nonfinite EM update")
        return new_w, new_kappa, new_alpha

    def metrics(self, w, kappa, alpha):
        observed = self.terms(w, kappa, alpha, moments=False)["evidence"]
        positive = np.where(self.y > 0, observed, 1-observed)
        predicted = np.where(positive > .5, 1., -1.)
        return dict(nll=float(-np.log(observed).mean()),
                    accuracy=float((predicted == self.y).mean()))


def sample(rng, n, steps, w, kappa, alpha, tau=.25):
    """Continuous Gaussian refresh generator; returns only observable data."""
    w = np.asarray(w, dtype=float)
    if (
        w.ndim != 1 or w.size == 0 or not np.isfinite(w).all()
        or not np.isfinite([kappa, alpha, tau]).all()
        or kappa < 0 or not 0 <= alpha <= 1 or tau <= 0
        or type(n) is not int or type(steps) is not int or min(n, steps) < 1
    ):
        raise ValueError("invalid generator parameters")
    x = rng.normal(size=(n, steps, len(w)))
    symbols = (2*rng.integers(0, 2, size=(n, steps+1))-1).astype(float)
    pressure, last = rng.normal(size=n), np.zeros(n, dtype=int)
    for j in range(steps):
        if j:
            pressure = np.where(rng.random(n) >= alpha, rng.normal(size=n), pressure)
        score = x[:, j] @ w+kappa*pressure+tau*rng.normal(size=n)
        last = np.where(score > 0, j+1, last)
    return x, symbols, symbols[np.arange(n), last]
