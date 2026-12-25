"""Sequence-level residual projection in an orthonormal basis and a non-Euclidean metric."""

from pathlib import Path
import random
import argparse
import json
from time import process_time as cpu
import torch
from torch.nn.functional import one_hot
from nominal_edit import pack, metrics
import restart_native as cell

BETA = (1.0, 0.25, 0.1, 0.03, 0.01, 0.0)
ALPHA = 0.573835
R = 0.57
STEPS = (1, 4, 12, 24)


class Design:
    """Disjoint conditional frame bases plus one intercept. No dense space-time projection."""

    def __init__(self, x):
        self.n, self.t, self.d = x.shape
        self.scale = (self.n * self.t) ** -0.5
        u = x.double().transpose(0, 1).contiguous()
        self.mean = u.mean(1, keepdim=True)
        q, r = torch.linalg.qr(u - self.mean, mode="reduced")
        self.q = q.contiguous()
        self.r = r
        a = q.transpose(0, 1).flatten(1) / self.t**0.5
        pooled = torch.cat([a, a.new_full((self.n, 1), self.n**-0.5)], 1)
        self.gram = pooled.T @ pooled
        self.lam = torch.linalg.eigvalsh(self.gram)
        assert self.lam.min() > 1e-8 and self.lam.max() <= 1.0 + 1e-10
        assert self.q.sum(1).abs().max() < 1e-6

    def down(self, r):
        f = (self.q.transpose(1, 2) @ r.transpose(0, 1)).flatten(0, 1)
        return torch.cat((f, r.sum((0, 1))[None] * self.scale))

    def up(self, v):
        a = v[:-1].view(self.t, self.d, -1)
        return (self.q @ a).transpose(0, 1).contiguous() + self.scale * v[-1]

    def weights(self, v):
        w = torch.linalg.solve_triangular(self.r, v[:-1].view(self.t, self.d, -1), upper=True)
        return w, self.scale * v[-1] - self.mean @ w

    @staticmethod
    def apply(x, weight):
        w, b = weight
        return (x.double().transpose(0, 1) @ w + b).transpose(0, 1).contiguous()

    def factor(self, b):
        # Eigenvalues of the oblique projector times its transpose on the design.
        mu = b + (1.0 - b) * self.lam
        coeff = (b * b + (1 - b * b) * self.lam).sqrt() / mu
        cap = float(coeff.max())
        if b > 0:
            assert cap <= (1.0 + b) / (2 * b**0.5) + 1e-10
        a = (1 - b) * self.gram
        a.diagonal().add_(b)
        l = torch.linalg.cholesky(a)
        return l, cap


def info(y, err, b):
    pooled = err.mean(1, keepdim=True)
    primary = pooled.square().sum() * err.size(1)
    raw = err.square().sum()
    y2 = y.square().sum()
    return [float((primary * (1 - b) + b * raw) / y2), float(primary / y2), float(raw / y2)]


def metric(r, b):
    return b * r + (1 - b) * r.mean(1, keepdim=True)


def message(d, eta):
    if eta == 0:
        return d / ALPHA
    q = cell.logflow(d)
    if eta == 1:
        return q
    u = cell.logflow(q, "read")
    return eta * q + (1 - eta) * u / ALPHA


def run(design, x, target, e, z, h, b, method, factor, cap):
    eta = min(1.0, 0.9 / (cap * R)) if method == "guard" else (0.0 if method == "linear" else 1.0)
    bp = method == "bp"

    def solve(z):
        return torch.cholesky_solve(z, factor)

    def estimate(v):
        inp = design.up(v)
        if bp:
            inp.requires_grad_()
        est = message(inp, eta)
        err = est.detach() - target
        stat = info(target, err, b)
        return inp, est, err, stat

    progress = {}
    t0 = cpu()
    v = target.new_zeros((len(factor), target.shape[-1]))
    # Start at the known zero response. BP also needs its local derivative.
    inp, est, err, stat = estimate(v) if bp else (None, None, -target, [1.0, 1.0, 1.0])
    records = []
    ratios = []
    step = 0.23
    probes = 0
    bound = None
    elapsed = 0.0
    diff = None
    count = 1 if method == "linear" else STEPS[-1]
    for j in range(1, count + 1):
        if bp:
            cot = torch.autograd.grad(est, inp, metric(err, b))[0]
            a = solve(design.down(cot))
            for trial in range(25):
                new = v - step * a
                p, q, r, data = estimate(new)
                probes += 1
                if data[0] <= stat[0] + 1e-12:
                    break
                step *= 0.5
            else:
                raise ArithmeticError("no decrease")
            records.append(step)
            step = min(0.23, 1.25 * step)
        else:
            a = solve(design.down(metric(err, b)))
            new = v - ALPHA * a
            p, q, r, data = estimate(new)
            probes += 1
        mag = float(new.norm())
        size = float((new - v).norm())
        if j == 1:
            bound = 1e4 * mag
        if diff is not None and diff > 1e-8:
            ratios.append(size / diff)
        diff = size
        v, inp, est, err, stat = new, p, q, r, data
        assert torch.isfinite(err).all()
        if j in STEPS or mag > bound:
            w = design.weights(v)
            elapsed += cpu() - t0
            if j == count:
                assert (design.apply(x, w) - inp.detach()).abs().max() < 1e-8
            start = cpu()
            scores = message(design.apply(e, w), eta).mean(1)
            query = cpu() - start
            residual = float(solve(design.down(metric(err, b))).norm() / v.norm())
            progress[str(j)] = dict(
                cpu=elapsed,
                query=query,
                stat=stat,
                drive=mag,
                residual=residual,
                **metrics(scores, z, h),
            )
            t0 = cpu()
        if mag > bound:
            break
    return dict(
        method=method,
        beta=b,
        eta=eta,
        rate=R * eta * cap,
        probes=probes,
        steps=records,
        progress=progress,
        ratios=ratios,
        diverged=mag > bound,
    )


def experiment(root, out, i):
    x, y, _, e, z, h = pack(root, "official" if i == -1 else "fold", max(0, i))
    start = cpu()
    cell.binary()
    cell.constants()
    a = Design(x[:1024])
    lab = 2 * (one_hot(y, 20).double() - 0.05)[:, None].expand(-1, x.shape[1], -1).contiguous()
    for method in ("linear", "bp", "forward", "guard"):
        run(a, x[:1024], lab[:1024], e[:32], z[:32], h[:32], 0.01, method, *a.factor(0.01))
    warm = cpu() - start
    start = cpu()
    mat = Design(x)
    lab = 2 * (one_hot(y, 20).double() - 0.05)[:, None].expand(-1, x.shape[1], -1).contiguous()
    prep = cpu() - start
    meta = {}
    cases = []
    factors = {}
    for b in BETA:
        start = cpu()
        l, cap = mat.factor(b)
        cost = cpu() - start
        factors[b] = (l, cap)
        meta[str(b)] = dict(cost=cost, norm=cap)
        cases.extend((b, k) for k in ("linear", "bp", "forward"))
        if b < 0.1:
            cases.append((b, "guard"))
    random.Random(800123 + i).shuffle(cases)
    rows = []
    for b, method in cases:
        row = run(mat, x, lab, e, z, h, b, method, *factors[b])
        rows.append(row)
        p = list(row["progress"].values())[-1]
        print(
            i,
            b,
            method,
            round(row["rate"], 3),
            row["probes"],
            p["right"],
            [round(v, 5) for v in p["stat"]],
            round(p["cpu"], 5),
            flush=True,
        )
    doc = dict(
        index=i,
        counts=torch.bincount(h, minlength=12).tolist(),
        train=len(x),
        test=len(e),
        warm=warm,
        prep=prep,
        eigen=mat.lam.tolist(),
        meta=meta,
        rows=rows,
    )
    (out / f"restart_pool_{i}.json").write_text(
        json.dumps(doc, separators=(",", ":"), allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("ids", type=int, nargs="+", choices=range(-1, 5))
    args = ap.parse_args()
    for i in args.ids:
        experiment(args.root, args.out, i)
