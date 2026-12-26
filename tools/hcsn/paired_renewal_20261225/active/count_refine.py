"""Single-wire firing refinements. Receiver only sees words, model and prior intervals."""

import torch
import numpy as np
from cold_contact import MU, mean
from contact_speech import excess
from count_native_src import N
from packed_check import invoke

PAD = 1.0e-14
GUARD = 1.0e-8


def send(h, state, rest):
    """Map a point into its current box. Root encoding starts at the second pass."""
    if state is None:
        ids = (h * N).round().long()
        return ids + (rest & (h > 0) & (ids == 0)).long()
    lo, hi = state
    a, b = lo.sqrt(), hi.sqrt()
    z = (h.sqrt() - a) / torch.where(b > a, b - a, 1.0)
    return (z.clamp(0.0, 1.0) * N).round().long()


def transport(f, g, t, ids):
    words = ids.numpy().astype("<u2", order="C")
    p = np.empty_like(words)
    out = np.empty_like(words)
    if invoke(f, words, t, p) or invoke(g, p, t, out):
        raise ArithmeticError("wire refusal")
    if not np.array_equal(words, out):
        raise ArithmeticError("wire error")
    return torch.from_numpy(out.astype("<i8")), p


def receive(ids, state, rest):
    center = ids.double() / N
    l = ((ids.double() - 0.5) / N).clamp_min(0.0)
    r = ((ids.double() + 0.5) / N).clamp_max(1.0)
    if state is None:
        if rest:
            l = torch.where(ids == 1, 0.0, l)
            r = torch.where(ids == 0, 0.0, r)
        lo = (l - PAD).clamp_min(0.0)
        hi = torch.where(r == 0, 0.0, (r + PAD).clamp_max(1.0))
        return center, (lo, hi)
    lo, hi = state
    a = lo.sqrt()
    b = hi.sqrt() - a

    def decode(q):
        return (a + b * q).square()

    low = torch.maximum(lo, decode(l) - PAD)
    high = torch.minimum(hi, decode(r) + PAD)
    return torch.maximum(low, torch.minimum(high, decode(center))), (low, high)


def side(cur, past):
    z = torch.nn.functional.pad(past, (2, 0))
    a = z[..., 1:-1]
    S = torch.stack([torch.zeros_like(a), a, z[..., :-2] + a], -1)
    return 10.0 * ((mean(S + cur[..., None]) - mean(S)).mean(-1) / MU - cur)


def features(m, h, other):
    return 6.0 * torch.stack((h - m.r0, other - m.r1), -1).flatten(1)


def box(m, lo, hi):
    low = features(m, lo, side(lo, hi))
    high = features(m, hi, side(hi, lo))
    assert ((low - high) <= 1.0e-12).all()
    return low - 1.0e-12, high + 1.0e-12


def decide(m, center, state):
    """Return first choice and a lower bound for each pairwise logit difference."""
    lo, hi = box(m, *state)
    w, b = m.head.weight, m.head.bias
    cls = m.head(features(m, center, excess(center, 0.0))).argmax(1)
    middle = (lo + hi) * 0.5
    radius = (hi - lo) * 0.5
    gap = []
    for i in range(0, len(cls), 64):
        sl = slice(i, i + 64)
        labels = cls[sl]
        diff = w[labels, None] - w
        at_center = (diff * middle[sl, None]).sum(-1) + b[labels, None] - b
        lower = at_center - (diff.abs() * radius[sl, None]).sum(-1)
        gap.append(lower)
    result = torch.cat(gap)
    result.scatter_(1, cls[:, None], torch.inf)
    ok = result.amin(1) > GUARD
    return cls, ok, result, (lo, hi)
