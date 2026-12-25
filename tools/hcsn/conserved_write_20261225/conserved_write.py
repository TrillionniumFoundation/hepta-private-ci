"""Minimax writes for a target box with a known row sum on its first k columns."""

import math
from pathlib import Path
import sys
import torch

ACTIVE = Path(__file__).resolve().parent.parent / "paired_renewal_20261225" / "active"
if str(ACTIVE) not in sys.path:
    sys.path.insert(0, str(ACTIVE))
from guarded_write import Guard, _controls, _finite, _matrix


def _row_sum(values):
    """Sum with an error scale from the candidate values, never its box bounds."""
    total = values.sum(1)
    magnitude = values.abs().sum(1)
    if not bool(torch.isfinite(total).all() & torch.isfinite(magnitude).all()):
        raise ArithmeticError("nonfinite conservation arithmetic")
    eps = torch.finfo(values.dtype).eps
    allowance = 64 * eps * max(1, values.shape[1]) * (1 + magnitude)
    # Recompute cancellation-prone sums; a large box must not hide a unit error.
    cancelled = magnitude > 16 * (1 + total.abs())
    if bool(cancelled.any()):
        exact = [math.fsum(row) for row in values[cancelled].detach().cpu().tolist()]
        total[cancelled] = torch.tensor(exact, dtype=values.dtype, device=values.device)
        allowance[cancelled] = 64 * eps * (1 + total[cancelled].abs())
    if not bool(torch.isfinite(total).all() & torch.isfinite(allowance).all()):
        raise ArithmeticError("unresolved conservation arithmetic")
    return total, allowance


class SumBox:
    """A compact convex set; all constraints are in residual-target coordinates."""

    def __init__(self, lo, hi, sums, prefix):
        _matrix(lo, "lower box")
        _matrix(hi, "upper box", like=lo, shape=lo.shape)
        if lo.numel() == 0 or type(prefix) is not int or not 1 <= prefix <= lo.shape[1]:
            raise ValueError("invalid conserved prefix")
        if (
            not isinstance(sums, torch.Tensor) or sums.shape != (lo.shape[0],)
            or sums.dtype != lo.dtype or sums.device != lo.device
            or not bool(torch.isfinite(sums).all())
        ):
            raise ValueError("invalid row sums")
        if not bool((lo <= hi).all()):
            raise ValueError("empty box")
        self.lo, self.hi, self.sums = [x.detach().clone() for x in (lo, hi, sums)]
        self.prefix = prefix
        self.lower_mass, _ = _row_sum(lo[:, :prefix])
        self.upper_mass, _ = _row_sum(hi[:, :prefix])
        if not bool(
            torch.isfinite(self.lower_mass).all() & torch.isfinite(self.upper_mass).all()
            & (sums >= self.lower_mass).all() & (sums <= self.upper_mass).all()
        ):
            raise ValueError("empty conserved set")

    def _mass_state(self, value):
        total, allowance = _row_sum(value[:, :self.prefix])
        allowance = allowance + 64 * torch.finfo(value.dtype).eps * self.sums.abs()
        return self.sums - total, allowance

    def check(self, value):
        _matrix(value, "conserved target", like=self.lo, shape=self.lo.shape)
        residual, allowance = self._mass_state(value)
        if not bool(((self.lo <= value) & (value <= self.hi)).all()) or bool((residual.abs() > allowance).any()):
            raise ArithmeticError("target violates conserved set")
        return float(residual.abs().max())

    def _finish(self, value):
        # Repair only floating-point summation residuals, within existing box slack.
        k = self.prefix
        value = value.clamp(self.lo, self.hi)
        residual, allowance = self._mass_state(value)
        if bool((residual.abs() > allowance).any()):
            raise ArithmeticError("mass repair would exceed candidate roundoff")
        for _ in range(2):
            part = value[:, :k].clone()
            residual, _ = self._mass_state(value)
            room = torch.where(
                residual[:, None] >= 0, self.hi[:, :k] - part, part - self.lo[:, :k]
            )
            index = room.argmax(1, keepdim=True)
            part.scatter_add_(1, index, residual[:, None])
            value[:, :k] = part.clamp(self.lo[:, :k], self.hi[:, :k])
        self.check(value)
        return value

    def project(self, value):
        """Euclidean projection by finite piecewise-linear water filling."""
        _matrix(value, "projection input", like=self.lo, shape=self.lo.shape)
        k = self.prefix
        y, lo, hi = value[:, :k], self.lo[:, :k], self.hi[:, :k]
        events = torch.cat([y - hi, y - lo], 1).sort(1).values
        _matrix(events, "water-fill breakpoints", like=self.lo)
        mass = (y[:, None, :] - events[:, :, None]).clamp(lo[:, None, :], hi[:, None, :]).sum(2)
        index = (mass > self.sums[:, None]).sum(1).clamp(1, 2 * k - 1)
        row = torch.arange(len(y), device=y.device)
        left, right = events[row, index - 1], events[row, index]
        # Breakpoints identify the active affine segment. Interpolating between
        # huge endpoints would erase a small multiplier such as -1/2.
        middle = left * 0.5 + right * 0.5
        shifted = y - middle[:, None]
        free = (shifted > lo) & (shifted < hi)
        fixed = torch.where(shifted <= lo, lo, hi)
        terms = torch.where(free, y, fixed)
        total, _ = _row_sum(terms)
        count = free.sum(1)
        multiplier = torch.where(count > 0, (total - self.sums) / count.clamp_min(1), middle)
        part = (y - multiplier[:, None]).clamp(lo, hi)
        part = torch.where((self.sums == self.lower_mass)[:, None], lo, part)
        part = torch.where((self.sums == self.upper_mass)[:, None], hi, part)
        out = value.clamp(self.lo, self.hi)
        out[:, :k] = part
        return self._finish(out)

    def linear(self, value):
        """Exact real-arithmetic linear oracle: fill cheapest coordinates first."""
        _matrix(value, "linear objective", like=self.lo, shape=self.lo.shape)
        k = self.prefix
        order = value[:, :k].argsort(dim=1, stable=True)
        low = self.lo[:, :k].gather(1, order)
        capacity = (self.hi[:, :k] - self.lo[:, :k]).gather(1, order)
        before = capacity.cumsum(1) - capacity
        remaining = (self.sums - self.lower_mass)[:, None]
        fill = torch.minimum((remaining - before).clamp_min(0), capacity)
        out = torch.where(value > 0, self.lo, self.hi).clone()
        out[:, :k].scatter_(1, order, low + fill)
        # A tied linear objective is constant over the conserved prefix. Use a
        # minimum-norm point instead of an extreme cancelling vertex.
        tied = (value[:, :k] == value[:, :1]).all(1)
        if bool(tied.any()):
            interior = self.project(torch.zeros_like(value))
            out[:, :k] = torch.where(tied[:, None], interior[:, :k], out[:, :k])
        return self._finish(out)


class ConservedGuard(Guard):
    def evaluate_set(self, delta, domain, target, actual=None):
        self.check(domain.lo, domain.hi)
        self._check_delta(delta, domain.lo.shape[1])
        conservation = domain.check(target)
        v = self.x @ delta
        energy = self.lam * delta.square().sum() + v.square().sum()
        worst = domain.linear(v)
        lower = float(2 * (worst * v).sum() - energy)
        upper = float((target * (self.h @ target)).sum())
        drift = float((self.columns.T @ delta).abs().max()) if self.columns.numel() else 0.0
        report = dict(
            worst=lower, upper=upper, gap=upper - lower, update=float(delta.norm()),
            protection_error=drift, conservation_error=conservation,
        )
        if actual is not None:
            domain.check(actual)
            report["actual"] = float(2 * (actual * v).sum() - energy)
        _finite(*report.values())
        allowance = 1024 * torch.finfo(self.x.dtype).eps * max(1.0, abs(lower), abs(upper))
        if lower > upper + allowance or (actual is not None and lower > report["actual"] + allowance):
            raise ArithmeticError("invalid conserved comparison")
        return report

    def solve(self, lo, hi, sums, prefix, maxiter=2048, tol=1e-10, require_convergence=True):
        self.check(lo, hi)
        _controls(maxiter, tol, require_convergence)
        domain = SumBox(lo, hi, sums, prefix)
        self.last_solve = None
        z = domain.project(torch.zeros_like(lo))
        w, momentum = z, 1.0
        for step in range(maxiter + 1):
            if step < 4 or step % 8 == 0 or step == maxiter:
                v = self.h @ z
                gap = float(2 * (v * (z - domain.linear(v))).sum())
                upper = float((v * z).sum())
                _finite(gap, upper)
                threshold = tol * max(1.0, upper)
                converged = gap <= threshold
                if converged or step == maxiter:
                    self.last_solve = dict(
                        converged=converged, steps=step, target_gap=gap,
                        threshold=threshold,
                    )
                    if require_convergence and not converged:
                        raise ArithmeticError("conserved iteration budget exhausted")
                    break
            previous = z
            z = domain.project(w - self.h @ w)
            next_momentum = (1 + math.sqrt(1 + 4 * momentum * momentum)) / 2
            w = z + ((momentum - 1) / next_momentum) * (z - previous)
            momentum = next_momentum
        delta = self.gain @ z
        report = self.evaluate_set(delta, domain, z)
        fallback = report["worst"] < 0
        if fallback:
            delta = torch.zeros_like(delta)
            report = self.evaluate_set(delta, domain, z)
        report.update(self.last_solve, fallback=fallback)
        self.last_solve = report.copy()
        return delta, z, report
