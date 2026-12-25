"""A posteriori lower and upper bounds for range targets with protected linear scores."""

import math
import torch


def basis(rows):
    if rows.dtype != torch.float64 or rows.ndim != 2 or not torch.isfinite(rows).all():
        raise ValueError("invalid protection")
    if len(rows) == 0:
        return rows.T.contiguous()
    _, s, v = torch.linalg.svd(rows, full_matrices=False)
    rank = int((s > s[0] * max(rows.shape) * torch.finfo(rows.dtype).eps).sum())
    return v[:rank].T.contiguous()


class Guard:
    def __init__(self, x, columns, lam=0.25):
        if (
            x.dtype != torch.float64
            or not torch.isfinite(x).all()
            or x.ndim != 2
            or x.numel() == 0
        ):
            raise ValueError("invalid keys")
        if not 0 < lam < math.inf or columns.shape[0] != x.shape[1]:
            raise ValueError("profile")
        self.lam = lam
        self.x = x
        if columns.numel():
            free = x - (x @ columns) @ columns.T
        else:
            free = x
        gram = free @ free.T
        system = gram + lam * torch.eye(len(x), dtype=x.dtype, device=x.device)
        self.gain = torch.linalg.solve(system, free).T
        h = free @ self.gain
        self.h = (h + h.T) * 0.5

    def check(self, lo, hi):
        if (
            lo.ndim != 2
            or lo.shape != hi.shape
            or lo.shape[0] != len(self.x)
            or lo.dtype != self.x.dtype
            or hi.dtype != self.x.dtype
        ):
            raise ValueError("residual box")
        if not bool(((lo <= hi) & torch.isfinite(lo) & torch.isfinite(hi)).all()):
            raise ValueError("empty or nonfinite")

    def project(self, lo, hi, maxiter=1024, tol=1e-10):
        """Accelerated projected gradient on the *target* box. Unit step for H< I."""
        self.check(lo, hi)
        z = torch.zeros_like(lo).clamp(lo, hi)
        w = z
        t = 1.0
        for j in range(maxiter + 1):
            if j < 4 or j % 8 == 0 or j == maxiter:
                v = self.h @ z
                gap = 2 * (v * (z - torch.where(v > 0, lo, hi))).sum().item()
                dual = (v * z).sum().item()
                if gap <= tol * max(1.0, dual) or j == maxiter:
                    return z, j, gap
            prev = z
            z = (w - self.h @ w).clamp(lo, hi)
            next_t = (1 + math.sqrt(1 + 4 * t * t)) / 2
            w = z + ((t - 1) / next_t) * (z - prev)
            t = next_t
        raise ValueError("iteration budget")

    def protected(self, lo, hi, **kwargs):
        target, steps, gap = self.project(lo, hi, **kwargs)
        delta = self.gain @ target
        v = self.x @ delta
        energy = self.lam * delta.square().sum() + v.square().sum()
        credit = (v * torch.where(v > 0, lo, hi)).sum()
        # Use zero when the full primal would make an uncertified update.
        fallback = bool(2 * credit < energy)
        if fallback:
            delta = torch.zeros_like(delta)
        return delta, target, steps, gap, fallback

    def evaluate(self, delta, lo, hi, target, actual):
        self.check(lo, hi)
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
            actual.square().sum()
            - (actual - v).square().sum()
            - self.lam * delta.square().sum()
        )
        upper = float((target * (self.h @ target)).sum())
        if abs(exact - realized) > 1e-9 or lower > min(upper, realized) + 1e-9:
            raise ArithmeticError("invalid comparison")
        return dict(
            worst=lower,
            actual=realized,
            upper=upper,
            gap=upper - lower,
            update=float(delta.norm()),
        )
