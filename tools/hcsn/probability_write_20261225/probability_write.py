"""CPU FP64 minimax writes with a complete paired probability target polytope.

Only the uncertain target is constrained to be a probability vector. A resulting
linear prediction is not automatically a probability vector.
"""
import math
from pathlib import Path
import sys
import torch
from polytope import RowWedge, MAX_PAIRS

CONSERVED = Path(__file__).resolve().parent.parent / "conserved_write_20261225"
if str(CONSERVED) not in sys.path:
    sys.path.insert(0, str(CONSERVED))
from conserved_write import ConservedGuard
from guarded_write import _controls, _finite, _matrix


class ProbabilityBox:
    """Residual boxes T; probability constraints apply to base+T=(a,d)."""

    def __init__(self, lo, hi, base):
        _matrix(lo, "lower residual box")
        _matrix(hi, "upper residual box", like=lo, shape=lo.shape)
        _matrix(base, "base prediction", like=lo, shape=lo.shape)
        if (
            lo.device.type != "cpu" or lo.shape[0] == 0
            or lo.shape[1] % 2 or not 2 <= lo.shape[1] <= 2*MAX_PAIRS
            or not bool((lo <= hi).all())
        ):
            raise ValueError("CPU FP64, 1..32 pairs, nonempty residual box required")
        self.lo, self.hi, self.base = [v.detach().clone() for v in (lo, hi, base)]
        self.prefix = lo.shape[1]//2
        self.mass = 1/math.sqrt(2)
        absolute_lo, absolute_hi = self.base+self.lo, self.base+self.hi
        _matrix(absolute_lo, "absolute lower box", like=lo)
        _matrix(absolute_hi, "absolute upper box", like=lo)
        self.rows = tuple(RowWedge(l, u, self.mass) for l, u in zip(
            absolute_lo.tolist(), absolute_hi.tolist()))
        self.sums = self.mass-self.base[:, :self.prefix].sum(1)
        self.allowance = max(row.allowance for row in self.rows)

    def check(self, value):
        _matrix(value, "probability residual", like=self.lo, shape=self.lo.shape)
        if not bool(((self.lo <= value) & (value <= self.hi)).all()):
            raise ArithmeticError("residual outside its box")
        absolute = self.base+value
        _matrix(absolute, "absolute probability coordinates", like=self.lo)
        return max(row.check(v) for row, v in zip(self.rows, absolute.tolist()))

    def _residual(self, absolute):
        # A subtraction may round just outside an original residual interval.
        # Clamp that roundoff, then validate all absolute constraints again.
        value = (torch.tensor(absolute, dtype=self.lo.dtype)-self.base).clamp(self.lo, self.hi)
        self.check(value)
        return value

    def project(self, value):
        _matrix(value, "projection input", like=self.lo, shape=self.lo.shape)
        absolute = self.base+value
        _matrix(absolute, "absolute projection input", like=self.lo)
        return self._residual([r.project(v) for r, v in zip(self.rows, absolute.tolist())])

    def linear(self, value):
        _matrix(value, "linear objective", like=self.lo, shape=self.lo.shape)
        return self._residual([r.linear(v) for r, v in zip(self.rows, value.tolist())])

    def probability_stats(self, value):
        self.check(value)
        a, d = (self.base+value).chunk(2, 1)
        p = torch.cat((a+d, a-d), 1)/math.sqrt(2)
        return dict(min_target_probability=float(p.min()),
                    probability_mass_error=float((p.sum(1)-1).abs().max()))


def solve_domain(guard, domain, maxiter=2048, tol=1e-10, require_convergence=True):
    """The conserved minimax proof applies unchanged to any compact convex set."""
    guard.check(domain.lo, domain.hi)
    _controls(maxiter, tol, require_convergence)
    guard.last_solve = None
    z = domain.project(torch.zeros_like(domain.lo))
    w, momentum = z, 1.
    for step in range(maxiter+1):
        if step < 4 or step % 8 == 0 or step == maxiter:
            v = guard.h@z
            gap = float(2*(v*(z-domain.linear(v))).sum())
            upper = float((v*z).sum())
            _finite(gap, upper)
            threshold = tol*max(1., upper)
            if gap < -1024*torch.finfo(z.dtype).eps*max(1., abs(upper)):
                raise ArithmeticError("negative target gap")
            converged = gap <= threshold
            if converged or step == maxiter:
                progress = dict(converged=converged, steps=step,
                                target_gap=gap, threshold=threshold)
                guard.last_solve = progress
                if require_convergence and not converged:
                    raise ArithmeticError("probability iteration budget exhausted")
                break
        previous = z
        z = domain.project(w-guard.h@w)
        next_momentum = (1+math.sqrt(1+4*momentum*momentum))/2
        w = z+((momentum-1)/next_momentum)*(z-previous)
        momentum = next_momentum
    delta = guard.gain@z
    report = guard.evaluate_set(delta, domain, z)
    fallback = report["worst"] < 0
    if fallback:
        delta = torch.zeros_like(delta)
        report = guard.evaluate_set(delta, domain, z)
    report.update(progress, fallback=fallback)
    if isinstance(domain, ProbabilityBox):
        report.update(domain.probability_stats(z))
    guard.last_solve = report.copy()
    return delta, z, report


class ProbabilityGuard(ConservedGuard):
    def solve(self, lo, hi, base, **controls):
        return solve_domain(self, ProbabilityBox(lo, hi, base), **controls)
