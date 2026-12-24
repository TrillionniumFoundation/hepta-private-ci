"""Pairwise scores with one query. Candidate-centering is isolated as a set control."""

import argparse
from pathlib import Path
import json
from time import process_time as tick

import torch
from cross_view import fit, warmup, Cell, Attention
from script_view import create, Position, digest, calibration


def block(z, frame):
    a = z.unflatten(0, (-1, 6))
    return a.transpose(1, 2).flatten(0, 1) if frame else a.flatten(2)


def geometry(a):
    x = a.flatten(0, 1)
    mu = x.mean(0)
    within = (a - a.mean(1, keepdim=True)).flatten(0, 1)
    means = a.mean(1) - mu
    gram = (within.T @ within) / len(x) + (means.T @ means) / len(means)
    torch.testing.assert_close(gram, (x - mu).T @ (x - mu) / len(x), atol=1e-10, rtol=1e-10)
    lam = 0.1 * gram.diagonal().mean()
    assert lam > 0
    gram.diagonal().add_(lam)
    return mu, within, gram


class MomentScore:
    def __init__(self, x, y, frame):
        self.frame = frame
        self.mx, u, A = geometry(block(x, frame))
        self.my, v, B = geometry(block(y, frame))
        C = u.T @ v / len(u)
        self.L = torch.linalg.cholesky(A)
        r = torch.linalg.cholesky(B)
        self.right = torch.cholesky_solve(C.T, r).T
        self.W = torch.cholesky_solve(self.right, self.L)
        self.bx = -(self.W @ self.my)
        self.by = -(self.mx @ self.W)
        self.bias = -self.mx @ self.bx
        self.err = float((A @ self.W @ B - C).norm() / C.norm())
        assert self.err < 1e-9
        self.count = self.W.numel() + self.bx.numel() + self.by.numel() + 1

    def maps(self, x, y):
        a, b = (z.flatten(0, 1) if self.frame else z.flatten(1) for z in (x, y))

        def whiten(v):
            t = torch.linalg.solve_triangular(self.L, v.T, upper=False).T
            return t.reshape(len(x), -1)

        f = whiten(a - self.mx)
        g = whiten((b - self.my) @ self.right.T)
        return f, g

    def check(self, x, y, n):
        f, g = self.maps(x, y)
        a, b = (z if self.frame else z.flatten(1)[:, None] for z in (x, y))
        lhs = f.reshape(-1, n, f.size(1)) @ g.reshape(-1, n, g.size(1)).transpose(1, 2)
        ax = (a @ self.W).flatten(1).unflatten(0, (-1, n))
        rhs = ax @ b.flatten(1).unflatten(0, (-1, n)).transpose(1, 2)
        rhs += (
            (a @ self.bx).sum(1).view(-1, n, 1)
            + (b @ self.by).sum(1).view(-1, 1, n)
            + a.size(1) * self.bias
        )
        diff = float((lhs - rhs).abs().max())
        torch.testing.assert_close(lhs, rhs, atol=1e-8, rtol=1e-10)
        return diff


def centered_time(z):
    return z - z.mean(1, keepdim=True)


def score(x, y, n, mode="dot"):
    a, b = (z.flatten(1).unflatten(0, (-1, n)) for z in (x, y))
    if mode == "neg":
        return -(a[:, :, None] - b[:, None]).square().mean(-1)
    if mode == "candidate":
        b = b - b.mean(1, keepdim=True)
    if mode in ("cos", "candidate"):
        a, b = (t / t.norm(dim=-1, keepdim=True).clamp_min(1e-15) for t in (a, b))
    return a @ b.transpose(1, 2)


def ranks(s, u, n):
    assert s.isfinite().all()
    right = s.diagonal(dim1=1, dim2=2)
    ties = (s == right[:, :, None]).sum(2)
    win = (right == s.max(2).values).double() / ties
    assert (u.view(-1, n) == u[::n, None]).all()
    return [float(win[u[::n] == p].mean()) for p in u.unique()]


def features(net, x):
    if isinstance(net, Cell):
        read = net.base.head
    elif isinstance(net, Attention):
        read = net.head
    else:
        return x.double()
    out = []
    hook = read.register_forward_pre_hook(lambda module, inp: out.append(inp[0].double().clone()))
    try:
        for a in x.split(192):
            net(a)
    finally:
        hook.remove()
    return torch.cat(out)


@torch.no_grad()
def apply(net, x, y, sets, old):
    def predict(z):
        return torch.cat([net(q) for q in z.split(192)]).double()

    ds = [predict(s[0]) for s in sets]
    if [digest(t) for t in ds] != old["predictions"]:
        raise ValueError("unchanged weights failed to replay")
    _, v, b, _, _ = sets[0]
    scale, log = calibration(ds[0], v - b)
    assert scale == old["scale"] and log == old["validation"] and scale > 0
    # y is the same FP32 training residual given to the original encoder.
    start = tick()
    train = features(net, x)
    extraction = tick() - start
    solvers = {}
    stats = {}
    for name, frame in (("shared", True), ("full", False)):
        start = tick()
        op = MomentScore(train, y.double(), frame)
        solvers[name] = op
        stats[name] = dict(seconds=tick() - start, weights=op.count, residual=op.err)
    scores = []
    check = []
    for p, (a, t, mu, people, n) in zip(ds[1:], sets[1:], strict=True):
        z = t - mu
        values = dict(
            original=score(mu + scale * p, t, n, "neg"),
            dot=score(p, z, n),
            cosine=score(p, z, n, "cos"),
            candidate=score(p, z, n, "candidate"),
            temporal=score(centered_time(p), centered_time(z), n),
            temporal_cos=score(centered_time(p), centered_time(z), n, "cos"),
        )
        h = features(net, a)
        for name, op in solvers.items():
            f, g = op.maps(h, z)
            check.append(op.check(h, z, n))
            values[name] = score(f, g, n)
            values[name + "_cos"] = score(f, g, n, "cos")
        scores.append({k: ranks(s, people, n) for k, s in values.items()})
        assert digest(predict(a)) == digest(p)
    return dict(
        scores=scores,
        affine_error=max(check),
        stats=stats,
        extraction=extraction,
        width=train.size(-1),
    )


def run(task, folder):
    torch.set_num_threads(1)
    torch.backends.mha.set_fastpath_enabled(False)
    x, y, sets, meta = create(task)
    data = json.loads(Path(f"script_{task}.json").read_bytes())
    assert all(data[k] == v for k, v in meta.items())
    warmup(x, y)
    out = []
    for row in data["rows"]:
        name, seed = row["method"], row["seed"]
        net = Position(x, y) if name == "position" else fit(name, x, y, seed)[0]
        z = apply(net, x, y, sets, row)
        out.append(dict(method=name, seed=seed, predictions=row["predictions"], **z))
        print(task, name, seed, z["affine_error"], flush=True)
    with (folder / f"single_{task}.json").open("x") as f:
        print(json.dumps(out, separators=(",", ":"), allow_nan=False), file=f)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=("A", "V"))
    p.add_argument("dest", type=Path)
    args = p.parse_args()
    run(args.task, args.dest)
