"""Two unsigned words, no side channel. Restricted to the cold active teacher contract."""

from collections import Counter
import math
import torch
from quotes import Q0, DQ, boundary
from abandonment import RHO, rate
from amount_pair import gain, signed

QL, QH = 0.083, 0.097
XL, XH = 0.04, 0.18
PAD = 1.0e-12
SAFE = 1.0e-9


def val(z):
    return torch.as_tensor(z, dtype=torch.float64)


def multiple(q):
    return gain(boundary(q), 8)


def payable(h, s):
    v = rate(h)
    flux = v + s * (RHO / (2 * math.pi)) * torch.sin((2 * math.pi) * v)
    return boundary(Q0 + DQ * (flux - 0.5))


def inv(f, y, l, h, n=44):
    left = torch.full_like(y, float(l))
    right = torch.full_like(y, float(h))
    for _ in range(n):
        mid = (left + right) / 2
        step = f(mid) < y
        left = torch.where(step, mid, left)
        right = torch.where(step, right, mid)
    return (left + right) / 2


def cubic_pos(a, l, h, n):
    u = ((a - l) * (n / (h - l))).clamp(0, n)
    i = u.floor().long().clamp(1, n - 2)
    f = u - i
    w = torch.stack(
        (
            -f * (f - 1) * (f - 2) / 6,
            (f + 1) * (f - 1) * (f - 2) / 2,
            -(f + 1) * f * (f - 2) / 2,
            (f + 1) * f * (f - 1) / 6,
        ),
        -1,
    )
    return i.unsqueeze(-1) + torch.arange(-1, 3), w


class Cold:
    def __init__(self, fast=True):
        self.fast = fast
        self.count = Counter()
        self.a = signed(val(XH), val(QL))
        self.b = signed(val(XL), val(QH))
        self.r = multiple(val(QH))
        self.s = multiple(val(QL))
        assert 0 < self.a < self.b < 1 and 0 < self.r < self.s
        self.p1 = (payable(self.a, 1) - PAD, payable(self.b, 1) + PAD)
        self.p2 = (
            payable(self.r * self.a, -1) - PAD,
            payable(self.s * self.b, -1) + PAD,
        )
        self.axes = {}
        self.size = 0
        if fast:
            # Tables seed bracket proposals only. Validate both ends with the original formula.
            for label in ("up", "down", "mult"):
                fn, l, h = self.axis(label)
                lo, hi = fn(l), fn(h)
                target = torch.linspace(lo, hi, 257, dtype=torch.float64)
                table = inv(fn, target, l, h)
                self.axes[label] = lo, hi, table
                self.size += table.numel() * table.element_size()
            self.grid = 64
            q = torch.linspace(QL, QH, self.grid + 1, dtype=torch.float64)
            a = torch.linspace(self.a, self.b, self.grid + 1, dtype=torch.float64)
            q, h = torch.meshgrid(q, a, indexing="ij")
            self.dist = inv(lambda x: -signed(x, q), -h, 0.005, 0.25)
            assert bool(((self.dist > 0.0051) & (self.dist < 0.2499)).all())
            self.size += self.dist.numel() * self.dist.element_size()

    def axis(self, label):
        if label == "up":
            return lambda z: payable(z, 1), self.a, self.b
        if label == "down":
            return lambda z: payable(z, -1), self.r * self.a, self.s * self.b
        if label == "mult":
            return lambda z: -multiple(z), val(QL), val(QH)
        raise ValueError("axis")

    def checked(self, fn, target, guess, l, h, label):
        # Inputs have already been intersected with the axis range.
        z = guess.clamp(l, h)
        lo = (z - SAFE).clamp_min(l)
        hi = (z + SAFE).clamp_max(h)
        issue = ((fn(lo) > target) & (lo > l)) | ((fn(hi) < target) & (hi < h))
        self.count[label] += int(issue.sum())
        if bool(issue.any()):
            answer = inv(fn, target, l, h)
            lo = torch.where(issue, (answer - SAFE).clamp_min(l), lo)
            hi = torch.where(issue, (answer + SAFE).clamp_max(h), hi)
            if bool(
                (((fn(lo) > target) & (lo > l)) | ((fn(hi) < target) & (hi < h))).any()
            ):
                raise ArithmeticError(label)
        return lo, hi

    def bracket(self, label, y):
        fn, l, h = self.axis(label)
        if self.fast:
            a, b, v = self.axes[label]
            idx, w = cubic_pos(y, a, b, 256)
            guess = (v[idx] * w).sum(-1)
        else:
            guess = inv(fn, y, l, h)
        return self.checked(fn, y, guess, l, h, label)

    def distance(self, h, q):
        fn = lambda x: -signed(x, q)
        if self.fast:
            i, s = cubic_pos(q, QL, QH, self.grid)
            j, t = cubic_pos(h, self.a, self.b, self.grid)
            m = self.dist[i.unsqueeze(-1), j.unsqueeze(-2)]
            guess = ((m * t.unsqueeze(-2)).sum(-1) * s).sum(-1)
        else:
            guess = inv(fn, -h, XL, XH)
        return self.checked(fn, -h, guess, val(XL), val(XH), "x")

    @staticmethod
    def code(point, ends, n):
        l, h = ends
        if not bool(((l <= point) & (point <= h)).all()):
            raise ValueError("input outside price interval")
        return ((point - l) / (h - l) * n).floor().long().clamp(0, n - 1)

    def cell(self, label, word, ends, n):
        l, h = ends
        scale = (h - l) / n
        low = l + word * scale
        target = torch.stack([low - PAD, low + scale + PAD])
        lo, hi = self.bracket(label, target)
        return lo[0], hi[1]

    def secondary(self, first, conditional):
        if not conditional:
            return self.p2
        a, b = first
        # The secondary alphabet uses only the first integer and static model constants.
        return payable(self.r * a, -1) - PAD, payable(self.s * b, -1) + PAD

    @staticmethod
    def levels(bits):
        if type(bits) != int or bits not in (12, 16, 20):
            raise ValueError("bits")
        return 1 << bits

    def encode(self, prices, bits, conditional):
        if (
            prices.dtype != torch.float64
            or prices.shape[-1] != 2
            or prices.numel() == 0
        ):
            raise ValueError("bad prices")
        n = self.levels(bits)
        u, v = prices.unbind(-1)
        first = self.code(u, self.p1, n)
        second = (
            self.secondary(self.cell("up", first, self.p1, n), True)
            if conditional
            else self.p2
        )
        return torch.stack([first, self.code(v, second, n)], -1)

    def decode(self, words, bits, conditional):
        n = self.levels(bits)
        if (
            words.ndim == 0
            or words.shape[-1] != 2
            or words.dtype != torch.long
            or words.numel() == 0
            or not bool(((words >= 0) & (words < n)).all())
        ):
            raise ValueError("words")
        i, j = words.unbind(-1)
        a, b = self.cell("up", i, self.p1, n)
        c, d = self.cell("down", j, self.secondary((a, b), conditional), n)
        m = (c / b).clamp_min(self.r)
        M = (d / a).clamp_max(self.s)
        if not bool((m <= M).all()):
            raise ValueError("ratio")
        qlo, qhi = self.bracket("mult", -torch.stack([M, m]))
        l, r = qlo[0], qhi[1]
        low = torch.maximum(a, c / M)
        high = torch.minimum(b, d / m)
        xl, xh = self.distance(torch.stack([high, low]), torch.stack([l, r]))
        if not bool(((low <= high + PAD) & (xl[0] <= xh[1] + PAD)).all()):
            raise ValueError("no intersection")
        return xl[0] - PAD, xh[1] + PAD, l - PAD, r + PAD
