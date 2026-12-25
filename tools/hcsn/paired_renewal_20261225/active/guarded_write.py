"""Bounds for uncertain linear targets, with validated protected-score constraints."""

import math
import torch


def _matrix(value, name, like=None, shape=None):
    if (
        not isinstance(value, torch.Tensor)
        or value.ndim != 2
        or value.dtype != torch.float64
        or (like is not None and value.device != like.device)
        or (shape is not None and value.shape != shape)
        or not bool(torch.isfinite(value).all())
    ):
        raise ValueError("invalid " + name)


def _finite(*values):
    if not all(math.isfinite(float(x)) for x in values):
        raise ArithmeticError("nonfinite solver result")


def _controls(maxiter, tol, require_convergence):
    if type(maxiter) is not int or maxiter < 0:
        raise ValueError("nonnegative integer iteration budget required")
    if isinstance(tol, bool) or not isinstance(tol, (int, float)):
        raise ValueError("invalid tolerance")
    if not math.isfinite(tol) or tol < 0 or type(require_convergence) is not bool:
        raise ValueError("invalid solver controls")


def basis(rows):
    _matrix(rows, "protection")
    if rows.shape[1] == 0:
        raise ValueError("empty feature dimension")
    if len(rows) == 0:
        return rows.T.contiguous()
    _, s, v = torch.linalg.svd(rows, full_matrices=False)
    rank = int((s > s[0] * max(rows.shape) * torch.finfo(rows.dtype).eps).sum())
    return v[:rank].T.contiguous()


class Guard:
    def __init__(self, x, columns, lam=0.25):
        _matrix(x, "keys")
        _matrix(columns, "protection basis", like=x)
        if x.numel() == 0 or columns.shape[0] != x.shape[1]:
            raise ValueError("profile")
        if isinstance(lam, bool) or not isinstance(lam, (int, float)):
            raise ValueError("invalid regularization")
        if not 0 < lam < math.inf or columns.shape[1] > x.shape[1]:
            raise ValueError("profile")
        eps = torch.finfo(x.dtype).eps
        self.roundoff = 64 * eps * max(x.shape[1], 1)
        if columns.numel():
            identity = torch.eye(columns.shape[1], dtype=x.dtype, device=x.device)
            error = torch.linalg.matrix_norm(columns.T @ columns - identity, ord=float("inf"))
            if not math.isfinite(float(error)) or float(error) > self.roundoff:
                raise ValueError("protection columns must be orthonormal")
        # Factorization and validation refer to the same immutable input snapshots.
        self.lam = float(lam)
        self.x = x.detach().clone()
        self.columns = columns.detach().clone()
        if self.columns.numel():
            free = self.x - (self.x @ self.columns) @ self.columns.T
        else:
            free = self.x
        gram = free @ free.T
        system = gram + lam * torch.eye(len(x), dtype=x.dtype, device=x.device)
        _matrix(system, "normal matrix", like=x)
        self.gain = torch.linalg.solve(system, free).T
        h = free @ self.gain
        self.h = (h + h.T) * 0.5
        _matrix(self.gain, "gain", like=x)
        _matrix(self.h, "gain Gram matrix", like=x)
        self.last_solve = None

    def check(self, lo, hi):
        _matrix(lo, "lower box", like=self.x)
        _matrix(hi, "upper box", like=self.x, shape=lo.shape)
        if lo.shape[0] != len(self.x) or lo.shape[1] == 0:
            raise ValueError("residual box")
        if not bool((lo <= hi).all()):
            raise ValueError("empty box")

    def _check_delta(self, delta, outputs):
        _matrix(delta, "update", like=self.x, shape=(self.x.shape[1], outputs))
        if self.columns.numel():
            drift = float((self.columns.T @ delta).abs().max())
            scale = max(1.0, float(delta.norm()))
            _finite(drift, scale)
            if drift > 4 * self.roundoff * scale:
                raise ArithmeticError("protected-subspace drift")

    def project(self, lo, hi, maxiter=1024, tol=1e-10, require_convergence=True):
        """Projected quadratic solve; exhausted budgets are explicit, never success."""
        self.check(lo, hi)
        _controls(maxiter, tol, require_convergence)
        self.last_solve = None
        z = torch.zeros_like(lo).clamp(lo, hi)
        w, t = z, 1.0
        for j in range(maxiter + 1):
            if j < 4 or j % 8 == 0 or j == maxiter:
                v = self.h @ z
                gap = 2 * (v * (z - torch.where(v > 0, lo, hi))).sum().item()
                dual = (v * z).sum().item()
                _finite(gap, dual)
                threshold = tol * max(1.0, dual)
                converged = gap <= threshold
                if converged or j == maxiter:
                    self.last_solve = dict(
                        converged=converged, steps=j, target_gap=gap,
                        upper=dual, threshold=threshold,
                    )
                    if require_convergence and not converged:
                        raise ArithmeticError("iteration budget exhausted before gap tolerance")
                    return z, j, gap
            prev = z
            z = (w - self.h @ w).clamp(lo, hi)
            _matrix(z, "projected target", like=self.x, shape=lo.shape)
            next_t = (1 + math.sqrt(1 + 4 * t * t)) / 2
            w = z + ((t - 1) / next_t) * (z - prev)
            t = next_t
        raise ArithmeticError("iteration budget")

    def protected(self, lo, hi, **kwargs):
        target, steps, _ = self.project(lo, hi, **kwargs)
        delta = self.gain @ target
        self._check_delta(delta, lo.shape[1])
        v = self.x @ delta
        energy = self.lam * delta.square().sum() + v.square().sum()
        credit = (v * torch.where(v > 0, lo, hi)).sum()
        lower = float(2 * credit - energy)
        upper = float((target * (self.h @ target)).sum())
        _finite(lower, upper)
        fallback = lower < 0
        if fallback:
            delta = torch.zeros_like(delta)
            lower = 0.0
        gap = upper - lower
        self.last_solve.update(returned_gap=gap, fallback=fallback)
        return delta, target, steps, gap, fallback

    def evaluate(self, delta, lo, hi, target, actual):
        self.check(lo, hi)
        self._check_delta(delta, lo.shape[1])
        _matrix(target, "chosen target", like=self.x, shape=lo.shape)
        _matrix(actual, "actual target", like=self.x, shape=lo.shape)
        if not bool(
            ((lo <= target) & (target <= hi) & (lo <= actual) & (actual <= hi)).all()
        ):
            raise ArithmeticError("uncovered")
        v = self.x @ delta
        energy = self.lam * delta.square().sum() + v.square().sum()
        worst = torch.where(v > 0, lo, hi)
        lower = float(2 * (worst * v).sum() - energy)
        realized = float(2 * (actual * v).sum() - energy)
        exact = float(
            actual.square().sum() - (actual - v).square().sum()
            - self.lam * delta.square().sum()
        )
        upper = float((target * (self.h @ target)).sum())
        scale = float(1 + actual.square().sum() + energy + abs(upper))
        _finite(lower, realized, exact, upper, scale)
        allowance = max(1e-12, 256 * torch.finfo(self.x.dtype).eps * scale)
        if abs(exact - realized) > allowance or lower > min(upper, realized) + allowance:
            raise ArithmeticError("invalid comparison")
        return dict(
            worst=lower, actual=realized, upper=upper,
            gap=upper - lower, update=float(delta.norm()),
        )
