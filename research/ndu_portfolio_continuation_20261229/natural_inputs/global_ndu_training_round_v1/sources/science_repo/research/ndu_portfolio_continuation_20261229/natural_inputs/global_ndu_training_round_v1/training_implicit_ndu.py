"""First-order implicit differentiation for one frozen joint-moment NDU backup.

CPU float64 training fork: explicit 128-atom capacity; original64 source retained.
Residual diagnostics are not outward-rounded bounds.
"""
from dataclasses import dataclass, field
import math
from fractions import Fraction
import torch
from torch.autograd.function import once_differentiable


@dataclass(frozen=True)
class Profile:
    delta: float
    rho: float
    lam: float
    beta: float
    bound: float
    rate_bound: float

    def __post_init__(self):
        values = (self.delta, self.rho, self.lam, self.beta,
                  self.bound, self.rate_bound)
        if any(type(v) is not float or not math.isfinite(v) for v in values):
            raise ValueError("profile requires finite Python floats")
        exact = tuple(Fraction.from_float(v) for v in values)
        delta, rho, lam, beta, bound, rate_bound = exact
        if not (0.001 <= self.delta <= 4.0 and
                0.0 <= self.lam < self.rho <= 1.0 and
                rho - lam >= Fraction(1, 1000000) and
                0.001 <= self.bound <= 4.0 and
                0.0 <= self.beta and beta * bound <= 1 and
                0 <= rate_bound <= (rho - lam) * bound):
            raise ValueError("unsupported invariant monotone profile")


@dataclass
class Trace:
    maximum_calls: int = 4096
    records: list = field(default_factory=list)

    def begin(self, phase):
        if (type(self.maximum_calls) is not int or
                not 1 <= self.maximum_calls <= 4096 or
                len(self.records) >= self.maximum_calls):
            raise RuntimeError("bounded diagnostic trace exhausted")
        row = dict(phase=phase, status="STARTED", scalar_iterations=0)
        self.records.append(row)
        return row


def _tensor(tensor, shape, name):
    if (not isinstance(tensor, torch.Tensor) or tensor.device.type != "cpu" or
            tensor.dtype != torch.float64 or tuple(tensor.shape) != shape or
            not bool(torch.isfinite(tensor).all())):
        raise ValueError(name + " requires finite CPU float64 tensor")


def _inputs(y, logits, rate, profile):
    if type(profile) is not Profile:
        raise ValueError("immutable Profile required")
    if (not isinstance(y, torch.Tensor) or y.ndim != 1 or
            not 1 <= y.numel() <= 128):
        raise ValueError("one to one-hundred-twenty-eight joint atoms required")
    _tensor(y, (y.numel(),), "continuation")
    _tensor(logits, tuple(y.shape), "logits")
    _tensor(rate, (), "rate")
    if (bool((y < -profile.bound).any()) or bool((y > 0).any()) or
            bool((logits.abs() > 32).any()) or
            float(rate) < -profile.rate_bound or float(rate) > 0):
        raise ValueError("tensor outside declared support or rate domain")


def _h(u, profile):
    log_cosh = torch.log1p(2.0 * torch.sinh(0.5 * u).square())
    return (1.0 + profile.delta * profile.rho) * u + profile.delta * profile.lam * log_cosh

class _ImplicitNDU(torch.autograd.Function):
    @staticmethod
    def forward(ctx, y, logits, rate, profile, trace):
        if trace is not None and type(trace) is not Trace:
            raise ValueError("Trace or None required")
        row = trace.begin("forward") if trace is not None else None
        try:
            _inputs(y, logits, rate, profile)
            p = torch.softmax(logits, dim=0)
            mean = torch.sum(p * y)
            variance = torch.sum(p * (y - mean).square())
            scale = torch.sqrt(1.0 + variance / profile.delta)
            rhs = mean - profile.beta * profile.delta * (scale - 1.0) + profile.delta * rate
            low, high = y.new_tensor(-profile.bound), y.new_tensor(0.0)
            if float(_h(low, profile) - rhs) > 2e-12 or float(rhs - _h(high, profile)) > 2e-12:
                raise ArithmeticError("implicit root outside invariant bracket")
            for _ in range(80):
                middle = 0.5 * (low + high)
                if bool(_h(middle, profile) < rhs):
                    low = middle
                else:
                    high = middle
                if row is not None:
                    row["scalar_iterations"] += 1
            value = 0.5 * (low + high)
            residual = float(torch.abs(_h(value, profile) - rhs))
            if not math.isfinite(residual) or residual > 2e-12:
                raise ArithmeticError("implicit root residual diagnostic failed")
            ctx.save_for_backward(y, p, mean, scale, value)
            ctx.profile, ctx.trace = profile, trace
            if row is not None:
                row.update(status="SUCCEEDED", atoms=y.numel(), residual=residual)
            return value
        except Exception as error:
            if row is not None:
                row.update(status="FAILED", error_type=type(error).__name__)
            raise

    @staticmethod
    @once_differentiable
    def backward(ctx, upstream):
        profile, trace = ctx.profile, ctx.trace
        row = trace.begin("backward") if trace is not None else None
        try:
            _tensor(upstream, (), "upstream derivative")
            y, p, mean, scale, value = ctx.saved_tensors
            denominator = (1.0 + profile.delta * profile.rho +
                           profile.delta * profile.lam * torch.tanh(value))
            continuation = p * (1.0 - profile.beta * (y - mean) / scale) / denominator
            tangent = (y - 0.5 * profile.beta * (y - mean).square() / scale) / denominator
            logits = p * (tangent - torch.sum(p * tangent))
            rate = profile.delta / denominator
            gradients = (upstream * continuation, upstream * logits, upstream * rate)
            if any(not bool(torch.isfinite(item).all()) for item in gradients):
                raise ArithmeticError("non-finite input gradient")
            if row is not None:
                row.update(status="SUCCEEDED", atoms=y.numel(),
                           continuation_mass=float(continuation.sum()),
                           logit_gradient_sum=float(logits.sum()))
            return (*gradients, None, None)
        except Exception as error:
            if row is not None:
                row.update(status="FAILED", error_type=type(error).__name__)
            raise


def ndu_backup(y, logits, rate, profile, trace=None):
    """Return a scalar NDU value; support only first-order input derivatives."""
    return _ImplicitNDU.apply(y, logits, rate, profile, trace)
