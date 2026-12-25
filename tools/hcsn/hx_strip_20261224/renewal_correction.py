"""An everywhere C1 second-order value approximation for a finite renewal population."""

from dataclasses import dataclass
import math
import torch
from renewal_job import A, U, W, B, K, J, BIAS, GAIN as g, C as c
from renewal_control import propagate

D_S = (9 * ((K + J) / B - 3) - 243) / 64
D_F = 2.0
ROOT = math.sqrt(2 * math.pi)
INV = 1 / math.sqrt(2.0)


@dataclass
class State:
    b: torch.Tensor
    a: torch.Tensor
    cov: tuple
    hb: torch.Tensor
    ha: torch.Tensor


def start(b):
    z = torch.zeros_like(b)
    return State(b, torch.full_like(b, 0.5), (z, z, z), z, z)


def terms(x):
    # Values, then derivatives with the curvature jump removed. All four are C1.
    y = x.clamp_min(0.0)
    z = (-y).exp()
    gap = -torch.expm1(-y)
    call = (gap.square() * (A * (2 + z) + U * (3 + 2 * z + z * z)) + W * (y * z**4 - gap)) / B
    put = (1 + 3 * y) * z**3
    left = torch.exp(2 * x.clamp_max(0.0))
    f = torch.where(x >= 0.0, (0.625 + 0.5 * y) * z * z, 1.0 - 0.375 * left)
    cp = z * (K / 4 - 3 * A * z**2 - (4 * U - W + 4 * W * y) * z**3) / B
    sx = (9 * cp - 243 * y * z**3) / 64
    fx = torch.where(x >= 0.0, -(0.75 + y) * z * z, -0.75 * left)
    return (9 * call + 27 * put) / 64, f, sx - D_S * y, fx - D_F * y


def kernel(x, V):
    # Half the Gaussian change in the square of the positive part.
    sd = V.sqrt()
    low = torch.where(x > 0.0, -x, x)
    z = low / sd
    left = 0.5 * (
        (low.square() + V) * (0.5 * torch.erfc(-INV * z))
        + low * sd * torch.exp(-0.5 * z * z) / ROOT
    )
    return torch.where(x > 0.0, 0.5 * V - left, left)


def step(state, u, n):
    b, a = state.b, state.a
    H = state.cov
    x = BIAS - u - g * b
    eps = (1.0 / 1024) / n
    V = g * g * H[0] + eps * eps
    D = -g * H[1]
    s, f, _, _ = terms(x)
    smooth = zip(terms(x + eps), terms(x - eps), strict=True)
    ds, df, d2s, d2f = [(p - q) / (2 * eps) for p, q in smooth]
    mat = (0.25 - g * (ds + c * a * df), c * f, g * a * df, 0.5 - f)
    cov = propagate(mat, H, a * f * (1 - f) / n, (1 - a) * 0.25 / n)
    h = kernel(x, V)
    bs = 0.5 * V * d2s + D_S * h
    bf = 0.5 * V * d2f + D_F * h
    bj = a * bf + df * D
    bb, ba, ab, aa = mat
    hb = bb * state.hb + ba * state.ha + bs + c * bj
    ha = ab * state.hb + aa * state.ha - bj
    return State(0.25 * b + s + c * a * f, 0.5 + 0.5 * a - a * f, cov, hb, ha)


def objective(y, kind):
    b, a, h, k = y.b, y.a, y.hb, y.ha
    v, w, _ = y.cov
    if kind == "b":
        return b + h
    if kind == "mixed":
        return b * b + 0.3 * a * (1 - b) + (2 * b - 0.3 * a) * h + 0.3 * (1 - b) * k + v - 0.3 * w
    raise ValueError("unknown readout")


def full(x, n, kind="b"):
    # x has an initial boundary in column zero and at least one drive after it.
    if x.dtype != torch.double or x.ndim < 1 or x.shape[-1] < 2 or not torch.isfinite(x).all():
        raise ValueError("expected finite double initial boundary and drives")
    n = torch.as_tensor(n, dtype=x.dtype, device=x.device)
    if (
        not bool(((n > 0) & (n % 2 == 0)).all())
        or torch.broadcast_shapes(n.shape, x.shape[:-1]) != x.shape[:-1]
    ):
        raise ValueError("positive even N matching the batch")
    if not bool(((x[..., 0] >= 0.0) & (x[..., 0] <= 1.0)).all()):
        raise ValueError("initial boundary")
    y = start(x[..., 0])
    for u in x[..., 1:].unbind(-1):
        y = step(y, u, n)
    return objective(y, kind)


@torch.no_grad()
def slopes(x, n, kind, rule):
    # First-order slope transport. These vectors need not be gradients of a score.
    if rule not in ("touch", "moving", "plain"):
        raise ValueError("rule")
    b, a = x[..., 0], torch.full_like(x[..., 0], 0.5)
    v = (torch.zeros_like(b),) * 3
    tape = []
    for u in x[..., 1:].unbind(-1):
        margin = BIAS - u - g * b
        s, f, sx, fx = terms(margin)
        sx = sx + D_S * margin.clamp_min(0.0)
        fx = fx + D_F * margin.clamp_min(0.0)
        sd = g * v[0].clamp_min(0.0).sqrt()
        z = -margin.abs() / sd.clamp_min(1.0e-60)
        smooth = sd * (torch.exp(-0.5 * z * z) / ROOT + z * 0.5 * torch.erfc(-z * INV))
        if rule == "plain":
            smooth = torch.zeros_like(sd)
        if rule == "touch":
            smooth = torch.where(margin.abs() < 1.0e-14, sd / ROOT, 0.0)
        base = (0.25 - g * (sx + c * a * fx), c * f, g * a * fx, 0.5 - f)
        v = propagate(base, v, a * f * (1 - f) / n, (1 - a) * 0.25 / n)
        du = -sx - D_S * smooth - c * a * (fx + D_F * smooth)
        da = a * (fx + D_F * smooth)
        tape.append((du, da, c * f, 0.5 - f))
        b, a = 0.25 * b + s + c * a * f, 0.5 + 0.5 * a - a * f
    left, right = (
        (torch.ones_like(b), torch.zeros_like(a))
        if kind == "b"
        else (2 * b - 0.3 * a, 0.3 * (1 - b))
    )
    grads = []
    for du, da, ba, aa in reversed(tape):
        h = du * left + da * right
        grads.append(h)
        left, right = 0.25 * left + g * h, ba * left + aa * right
    return torch.stack([left, *reversed(grads)], -1)
