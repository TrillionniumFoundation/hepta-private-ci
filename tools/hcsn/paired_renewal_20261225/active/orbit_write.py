"""Direct two-axis replacement for a frozen time subspace and an exact ridge readout."""

import math
from pathlib import Path
import sys
from hashlib import sha256
import torch
from torch.nn import functional as F
from time_rank_run import phi, summary
from time_rank import Task, solve
from shd_reversible import inputs, WIDTH
from relation_results import read, check
from soft_record import decode
from vocab_model import digest, timer
from av_group import save

ARMS = ["warm", "lowpass", "sigmoid"]
RIDGE = 0.01


def pairs():
    ids = list(range(WIDTH))
    for _ in range(3):
        yield list(zip(ids[: WIDTH // 2], ids[WIDTH // 2 :][::-1], strict=True))
        ids = [ids[0], ids[-1]] + ids[1:-1]


def rotation(z):
    x = (
        1.0,
        math.sqrt(0.5),
        0.0,
        -math.sqrt(0.5),
        -1.0,
        -math.sqrt(0.5),
        0.0,
        math.sqrt(0.5),
    )
    y = x[(z - 2) % 8]
    return torch.tensor([[x[z], -y], [y, x[z]]])


def columns(x, A, mode, ab):
    z = phi(x, A, mode, ab)
    return z.reshape(len(x), 16, A.size(1), 2).transpose(1, 2).flatten(1)


def scale(z):
    avg = z.mean(0)
    sd = z.std(0, correction=0).clamp_min(1e-5)
    return (z - avg) / sd, avg, sd


def gram(X, Y):
    g = X.T @ X / len(X)
    g.diagonal().add_(RIDGE)
    return g, X.T @ Y / len(X)


def dense(X, Y):
    g, c = gram(X, Y)
    w, e = solve(g, c)
    obj = float((X @ w - Y).square().sum() / len(Y) + RIDGE * w.square().sum())
    assert abs(obj - float(Y.square().sum() / len(Y) - (w * c).sum())) < 1e-9
    return obj, w, e


def candidate(X, Z, Y, L, U):
    C, B = gram(Z, Y)
    cross = X.T @ Z / len(X)
    V = torch.cholesky_solve(cross, L)
    D = B - cross.T @ U
    G = C - cross.T @ V
    c, e = solve(G, D)
    return float((D * c).sum()), c, U - V @ c, e


def edit(z, y, X, A, axes, mode, ab, full_check):
    keep = [i for i in range(WIDTH) if i not in axes]
    ids = torch.arange(WIDTH * 32).reshape(WIDTH, 32)
    ik = ids[keep].flatten()
    ij = ids[list(axes)].flatten()
    x = z[:, ik]
    M, c = gram(x, y)
    L = torch.linalg.cholesky(M)
    u = torch.cholesky_solve(c, L)
    const = float(y.square().sum() / len(y) - (c * u).sum())
    old = A[:, list(axes)]
    choices = []
    records = []
    errors = []
    for h in range(8):
        v = old @ rotation(h)
        fresh = scale(columns(X, v, mode, ab))[0] if h else z[:, ij]
        gain, w, other, residual = candidate(x, fresh, y, L, u)
        val = const - gain
        records.append([val, residual])
        choices.append((v, fresh, w, other))
        if full_check:
            loss, reference, _ = dense(torch.cat([x, fresh], 1), y)
            err = float((torch.cat([other, w]) - reference).abs().max())
            assert abs(loss - val) < 1e-9 and err < 1e-8
            errors.append([abs(loss - val), err])
    best = min(range(8), key=lambda j: records[j][0])
    if records[0][0] - records[best][0] <= 1e-10:
        best = 0
    v, fresh, w, other = choices[best]
    A[:, list(axes)] = v
    z[:, ij] = fresh
    weight = y.new_empty((WIDTH * 32, 20))
    weight[ik] = other
    weight[ij] = w
    return dict(pair=axes, chosen=best, values=records, dense=errors), weight


def score(train, valid, A, key, ab, Y, avg):
    x, _ = train
    v, a = valid
    z, mu, sd = scale(columns(x, A, key, ab))
    obj, w, res = dense(z, Y)
    pred = (((columns(v, A, key, ab) - mu) / sd) @ w + avg).argmax(1)
    return (
        z,
        (A.clone(), mu, sd, w),
        dict(
            loss=obj,
            valid=int((pred == a).sum()),
            residual=res,
            weight=digest(w),
            axes=digest(A),
        ),
    )


def experiment(tr, va, te, init, G, key, ab, ref):
    A = init.clone()
    X, y = tr
    target = F.one_hot(y, 20).double()
    avg = target.mean(0)
    Y = target - avg
    timing = {}
    with timer(timing, "initial"):
        z, state, r = score(tr, va, A, key, ab, Y, avg)
    assert r["valid"] == ref["valid"]
    history = [r]
    states = [state]
    trace = []
    for h, match in enumerate(pairs()):
        with timer(timing, f"sweep{h}"):
            prior = history[-1]["loss"]
            for axes in match:
                item, last = edit(z, Y, X, A, axes, key, ab, not trace)
                assert abs(item["values"][0][0] - prior) < 1e-9
                prior = item["values"][item["chosen"]][0]
                trace.append(item)
        with timer(timing, f"refit{h}"):
            fresh, state, row = score(tr, va, A, key, ab, Y, avg)
            row["feature_drift"] = float((z - fresh).abs().max())
            row["weight_drift"] = float((state[-1] - last).abs().max())
            row["geometry"] = float((A.T @ G @ A - torch.eye(WIDTH)).abs().max())
            assert (
                abs(prior - row["loss"]) < 1e-8
                and max(row[k] for k in ["feature_drift", "weight_drift", "geometry"])
                < 1e-8
            )
            z = fresh
        history.append(row)
        states.append(state)
    sel = max(range(4), key=lambda j: history[j]["valid"])
    with timer(timing, "test"):
        for (A, mu, sd, w), r in zip(states, history, strict=True):
            xt, y, s = te
            val = ((columns(xt, A, key, ab) - mu) / sd) @ w + avg
            r["test"] = summary(val, y, s)
    assert (decode(history[0]["test"]["pred"]) == decode(ref["test"]["pred"])).all()
    return dict(trial=key, clock=timing, selected=sel, steps=trace, history=history)


@torch.no_grad()
def run(s, out, key):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    assert key in ARMS
    tr, va, te = inputs(s)
    ab = read("av_cohort_warm.json")["spec"]["ab"]
    out.mkdir(exist_ok=True)
    files = [
        "ORBIT_PLAN.md",
        "orbit_write.py",
        "time_rank.py",
        "time_rank_run.py",
        "time_rank_linear.json",
        "time_rank_pca_0.json",
        "time_rank_weighted_0.json",
    ]
    spec = {p: sha256(Path(p).read_bytes()).hexdigest() for p in files}
    t = Task(tr[0], F.one_hot(tr[1], 20).double(), WIDTH)
    for start in ("pca", "weighted"):
        old = read(f"time_rank_{start}_0.json")
        check(old["source"])
        A = t.canonical(torch.linalg.qr(t.start(start)).Q)
        assert digest(A) == old["feature"]
        dest = out / f"orbit_{start}_{key}.json"
        if dest.exists():
            assert read(dest)["source"] == spec
            continue
        result = experiment(tr, va, te, A, t.G, key, ab, old["rows"][key])
        save(dest, dict(source=spec, start=start, record=result))
        print(
            start, key, [(r["loss"], r["valid"]) for r in result["history"]], flush=True
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
