"""Exact finite orientation search in real arithmetic. Compare two FP64 evaluations."""

from pathlib import Path
import sys
from hashlib import sha256
import torch
from torch.nn import functional as F
import numpy as np
from orbit_write import columns, scale, gram, dense, ARMS
from time_rank import Task
from shd_reversible import inputs, WIDTH
from time_rank_run import summary
from vocab_model import timer, digest
from soft_record import encode, decode
from relation_results import read, check
from av_group import save

B = 32


def table(A, x, key, ab):
    plus = columns(x, A, key, ab)
    minus = columns(x, -A, key, ab)
    return torch.stack(
        [plus.reshape(len(x), WIDTH, B), minus.reshape(len(x), WIDTH, B)], 2
    ).flatten(1)


def lookup(axis, width=WIDTH, size=B):
    axis = axis.long().reshape(-1, 1)
    pair = torch.arange(width)
    sign = (axis >> (width - 1 - pair)) & 1
    return ((2 * pair + sign)[:, :, None] * size + torch.arange(size)).flatten(1)


def direct(G, J, cost, width=WIDTH, size=B):
    values = []
    for ids in torch.arange(2**width).split(16):
        ix = lookup(ids, width, size)
        g = G[ix[:, :, None], ix[:, None, :]]
        u = J[ix]
        v = torch.linalg.solve_triangular(torch.linalg.cholesky(g), u, upper=False)
        values.append(cost - v.square().sum((1, 2)))
    return torch.cat(values)


def tree(G, J, cost, width=WIDTH, size=B):
    # Each node holds a Schur complement over all unchosen sign pairs.
    def visit(g, j, v, d):
        m = len(g)
        assert g.shape[1] == 2 * size * d and j.shape[:2] == g.shape[:2]
        if m > 16:
            return torch.cat(
                [
                    visit(g[l : l + 16], j[l : l + 16], v[l : l + 16], d)
                    for l in range(0, m, 16)
                ]
            )
        pivot = torch.stack(
            [g[:, :size, :size], g[:, size : 2 * size, size : 2 * size]], 1
        ).reshape(2 * m, size, size)
        rhs = j[:, : 2 * size].reshape(2 * m, size, -1)
        R = torch.linalg.cholesky((pivot + pivot.mT) * 0.5)
        z = torch.linalg.solve_triangular(R, rhs, upper=False)
        vv = v.repeat_interleave(2) - z.square().sum((1, 2))
        if d == 1:
            return vv
        others = slice(2 * size, None)
        cross = g[:, : 2 * size, others].reshape(2 * m, size, -1)
        W = torch.linalg.solve_triangular(R, cross, upper=False)
        gj = g[:, others, others].repeat_interleave(2, dim=0) - W.mT @ W
        jj = j[:, others].repeat_interleave(2, dim=0) - W.mT @ z
        return visit(gj, jj, vv, d - 1)

    return visit(G[None], J[None], G.new_tensor([cost]), width)


def fixture():
    gen = torch.Generator().manual_seed(19184)
    out = []
    for w, b in [(1, 3), (4, 5), (7, 2)]:
        x = torch.randn(29, w, 2, b, generator=gen)
        x[:, 0, 1] = x[:, 0, 0]
        x = x.flatten(1)
        y = torch.randn(len(x), 3, generator=gen)
        g, j = gram(x, y)
        ref = torch.tensor(
            [dense(x[:, ix], y)[0] for ix in lookup(torch.arange(2**w), w, b)]
        )
        v = tree(g, j, float(y.square().sum() / len(y)), w, b)
        e = float((ref - v).abs().max())
        assert e < 1e-9 and v[: 2 ** (w - 1)].equal(v[2 ** (w - 1) :])
        out.append(e)
    return out


def result(Z, y, V, b, T, labels, sp, ix):
    train = Z[:, ix]
    cost, w, err = dense(train, y)
    assert err < 1e-9
    valid = int(((V[:, ix] @ w + b).argmax(1) == labels).sum())
    score = T[:, ix] @ w + b
    return dict(objective=cost, valid=valid, weight=digest(w), test=summary(score, *sp))


def fit(A, tr, va, te, mode, ab, baseline):
    x, y = tr
    target = F.one_hot(y, 20).double()
    b = target.mean(0)
    Y = target - b
    loss = float(Y.square().sum() / len(Y))
    tm = {}
    with timer(tm, "encoding"):
        Z, avg, sd = scale(table(A, x, mode, ab))
    with timer(tm, "gram"):
        G, J = gram(Z, Y)
    with timer(tm, "tree"):
        values = tree(G, J, loss)
        best = int(values.argmin())
    with timer(tm, "direct"):
        ref = direct(G, J, loss)
    gap = float(values.sort().values[1] - values[best])
    dev = float((values - ref).abs().max())
    assert dev < 1e-8 and int(ref.argmin()) == best and len(values) == 4096
    with timer(tm, "evaluation"):
        V = (table(A, va[0], mode, ab) - avg) / sd
        T = (table(A, te[0], mode, ab) - avg) / sd
        arms = {}
        indexes = lookup(torch.tensor([0, best]))
        for name, ix in [
            ("first", indexes[0]),
            ("best", indexes[1]),
            ("both", torch.arange(G.size(0))),
        ]:
            arms[name] = result(Z, Y, V, b, T, va[1], te[1:], ix)
    assert abs(arms["best"]["objective"] - float(values[best])) < 1e-9
    assert abs(arms["first"]["objective"] - baseline["loss"]) < 1e-9
    assert np.array_equal(
        decode(arms["first"]["test"]["pred"]), decode(baseline["test"]["pred"])
    )
    assert arms["both"]["objective"] <= float(values[best]) + 1e-9
    return dict(
        winner=best,
        runner_margin=gap,
        max_difference=dev,
        clock=tm,
        table_bytes=Z.nbytes,
        system_bytes=G.nbytes + J.nbytes,
        values=encode(values.numpy()),
        reference=encode(ref.numpy()),
        arms=arms,
    )


@torch.no_grad()
def run(s, out, mode):
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    assert mode in ARMS
    out.mkdir(exist_ok=True)
    fixtures = fixture()
    tr, va, te = inputs(s)
    t = Task(tr[0], F.one_hot(tr[1], 20).double(), WIDTH)
    ab = read("av_cohort_warm.json")["spec"]["ab"]
    for start in ["pca", "weighted"]:
        dest = out / f"sign_{start}_{mode}.json"
        base = f"orbit_{start}_{mode}.json"
        code = [
            "SIGN_GRID_PLAN.md",
            "sign_grid.py",
            "time_rank.py",
            "orbit_write.py",
            "av_cohort_warm.json",
            base,
        ]
        spec = {k: sha256(Path(k).read_bytes()).hexdigest() for k in code}
        if dest.exists():
            assert read(dest)["source"] == spec
            continue
        old = read(base)
        check(old["source"])
        first = old["record"]["history"][0]
        A = t.canonical(torch.linalg.qr(t.start(start)).Q)
        assert digest(A) == first["axes"]
        r = fit(A, tr, va, te, mode, ab, first)
        print(
            mode,
            start,
            r["winner"],
            r["max_difference"],
            r["clock"]["tree"],
            flush=True,
        )
        save(
            dest, dict(source=spec, fixture=fixtures, start=start, mode=mode, record=r)
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
