"""Minimize the edit amplitude along one certified LayerNorm ray."""

import torch


def solve(a, p, c, s, n):
    """Return exact-coefficient and conservative amplitudes.

    Row inequalities: a + p*t + c*sqrt(1+2*s*t+n*t*t) >= 0.
    The known direction must satisfy p + min(0,c)*sqrt(n) >= |a|-min(0,c).
    """
    if (
        a.ndim != 2
        or a.dtype != torch.float64
        or p.shape != (a.shape[1],)
        or c.shape != p.shape
        or s.shape != (a.shape[0], 1)
    ):
        raise ValueError("shape")
    if not (
        n > 0
        and (s.square() < n).all()
        and (p > 0).all()
        and (p + c.clamp_max(0) * (1 + n.sqrt()) - a.abs() >= -1e-10).all()
    ):
        raise ValueError("uncertified ray")
    if not bool(
        torch.isfinite(a).all() and torch.isfinite(p).all() and torch.isfinite(c).all()
    ):
        raise ValueError("nonfinite")
    # For nonpositive coefficients, take the intersection of feasible suffixes.
    neg = c < 0
    x, y, b = a[:, neg], p[neg], c[neg]
    left = torch.zeros_like(s)
    if y.numel():
        A = y.square() - b.square() * n
        B = x * y - s * b.square()
        C = x.square() - b.square()
        if not bool((A > 0).all()):
            raise ArithmeticError("derivative")
        root = (B.square() - A * C).clamp_min(0).sqrt()
        pick = torch.where(B >= 0, -C / (B + root), (-B + root) / A)
        bound = torch.where(x + b < 0, pick, 0.0)
        left = bound.amax(-1, keepdim=True).clamp_min(0)
    if (c == 0).any():
        left = torch.maximum(left, (-a[:, c == 0] / p[c == 0]).amax(-1, keepdim=True))
    free = c > 0
    x, y, b = a[:, free], p[free], c[free]
    exact = left.clone()
    conservative = left.clone()
    jumps = torch.zeros_like(s, dtype=torch.long)
    if y.numel():
        conservative = torch.maximum(left, (-x / y).amax(-1, keepdim=True))
        A = y.square() - b.square() * n
        # A positive coefficient can remove an interval, even when zero is feasible.
        for _ in range(1 + y.numel()):
            l = x + exact * y
            size = 1 + exact * (2 * s + n * exact)
            bad = l + b * size.sqrt() < -1e-11
            if not bool(bad.any()):
                break
            B = l * y - b.square() * (s + n * exact)
            C = l.square() - b.square() * size
            root = (B.square() - C * A).clamp_min(0).sqrt()
            # Exit at the zero with decreasing squared polynomial.
            step = torch.where(B < 0, C / (root - B), (-B - root) / A)
            delta = torch.where(bad, step, 0.0).amax(-1, keepdim=True)
            jumps += (delta > 0).long()
            exact += delta
        else:
            raise ArithmeticError("no progress")
    if not bool(
        (
            (0 <= exact) & (exact <= conservative + 1e-9) & (conservative <= 1 + 1e-9)
        ).all()
    ):
        raise ArithmeticError("ordering")

    def check(u):
        return (a + p * u + c * (1 + 2 * s * u + n * u.square()).sqrt()).amin(
            -1, keepdim=True
        )

    gap = check(exact)
    if not bool((gap >= -1e-9).all() and (check(conservative) >= -1e-9).all()):
        raise ArithmeticError("residual")
    return (
        exact,
        conservative,
        dict(
            jumps=jumps.sum().item(),
            rounds=jumps.max().item(),
            min=float(gap.min()),
            largest=float(gap.max()),
        ),
    )


def closed(bank, hidden, target, v, margin=0.251):
    """Form all rivals directly from the normalized head and one pre-norm state."""
    h = hidden.double()
    z = h - h.mean(-1, keepdim=True)
    r = (z.square().sum(-1, keepdim=True) + bank.width * bank.eps).sqrt()
    u = z / r
    w = v.double() - v.double().mean()
    keep = torch.arange(len(bank.bias)) != target
    scores = u @ bank.projected.T
    a = (scores[:, target, None] - scores)[:, keep]
    gamma = bank.projected @ w
    p = (gamma[target] - gamma)[keep]
    c = (bank.bias[target] - bank.bias - margin)[keep] / bank.width**0.5
    t, q, meta = solve(a, p, c, u @ w[:, None], w.square().sum())
    meta["positive"] = int((c > 0).sum())
    return t[:, 0], q[:, 0], meta


def diagnostic():
    # a=-.3, p=1.1, w=(1.1,5), u=(-.3,-.95), e^2=.0075.
    # This is admissible in any centered space with at least two dimensions.
    dtype = torch.float64
    t = torch.tensor([0, 0.18, 1], dtype=dtype)
    s, n = -0.33 - 4.75, 26.21
    curve = -0.3 + 1.1 * t + 0.5 * (1 + 2 * s * t + n * t * t).sqrt()
    assert curve[0] > 0 and curve[1] < 0 and curve[-1] > 0
    out = []
    for base in [0.0, 0.1, 0.18, 0.23, 0.35]:
        data = [[-0.3, -base]]
        x, p, c, a, w = [
            torch.tensor(v, dtype=dtype)
            for v in (data, [1.1, 1.0], [0.5, 0.0], [[s]], n)
        ]
        direct, safe, stats = solve(x, p, c, a, w)
        out.append(dict(floor=base, exact=direct.item(), upper=safe.item(), **stats))
    assert out[0]["exact"] == 0 and 0.18 < out[2]["exact"] < 0.273
    return dict(curve=curve.tolist(), trials=out)
