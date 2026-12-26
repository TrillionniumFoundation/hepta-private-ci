"""Attribution controls: replace input, feasible target, or readout while freezing the rest."""

import sys
from pathlib import Path
import torch
from torch.nn import functional as F
from direct_pairs import RIDGE, BOX, initial, class_means, box2, readout, transfer
from quote_inverse import LO, HI, phase, option, step
from shd_reversible import (
    Model,
    inputs,
    WIDTH,
    DEPTH,
    STEPS,
    SEEDS,
    pair,
    unpair,
    save,
    test,
)
from vocab_model import timer, digest
from soft_record import encode, decode
from relation_results import read, check
from relation_data import sha

AXES = ["between", "weighted", "unweighted", "pca", "random", "bp"]
MIX = ["off", "clip", "reachable"]


def standard(x):
    i = x.abs().argmax(0)
    return x * x[i, torch.arange(x.size(1))].sign()


def front(x, y, key, seed):
    if key == "between":
        return initial(x, y)
    train = x.flatten(0, 1)
    gram = train.T @ train / len(train)
    gram.diagonal().add_(0.01)
    meta = {}
    if key == "pca":
        p = standard(torch.linalg.eigh(gram)[1][:, -WIDTH:].flip(1))
    elif key == "random":
        p = torch.randn((70, WIDTH), generator=torch.Generator().manual_seed(seed))
    else:
        W = (
            readout(x.flatten(1), y)[0]
            .reshape(16, 70, 20)
            .transpose(0, 1)
            .reshape(70, -1)
        )
        L = torch.linalg.cholesky(gram) if key == "weighted" else torch.eye(70)
        F0 = L.T @ W
        U, s, _ = torch.linalg.svd(F0, full_matrices=False)
        p = torch.linalg.solve_triangular(L.T, standard(U[:, :WIDTH]), upper=True)
        B = (L.T @ p).T @ F0
        actual = (F0 - L.T @ p @ B).square().sum()
        expected = s[WIDTH:].square().sum()
        err = float((actual - expected).abs())
        assert err < 1e-10
        meta = dict(svd_error=err, retained=float(1 - actual / F0.square().sum()))
    p = p / (train @ p).square().mean(0).sqrt()
    return p, meta


def reachable(state, y):
    u, v = state.unbind(-1)
    d = u - v
    want = class_means(d, y)[y] - d
    weight = u * (1 - u) * v * (1 - v)
    z = want / d.std(0, correction=0).clamp_min(1e-12)
    candidate = d + 2 * weight * z.tanh() / DEPTH
    assert ((candidate - d).abs() <= 2 * weight / DEPTH + 1e-12).all()
    h = weight.square()
    h = h / h.sum(0)
    f = phase(LO + (HI - LO) * state) / 2
    g = 2 * (option(u + v) - 0.5)
    X = torch.stack((f, g), -1)
    center = (h[..., None] * X).sum(0)
    Z = X - center
    R = h[..., None] * Z
    G = torch.einsum("ndi,ndj->dij", Z, R)
    G.diagonal(dim1=1, dim2=2).add_(RIDGE)
    target = (z * h).sum(0)
    c, err = box2(G, (R * (z - target)[..., None]).sum(0))
    bias = target - (center * c).sum(-1)
    pre = bias + (X * c).sum(-1)
    original = (h * z.square()).sum(0)
    updated = (h * (pre - z).square()).sum(0) + RIDGE * c.square().sum(1)
    assert (updated <= original + 1e-10).all()
    actual = 2 * weight * pre.tanh() / DEPTH
    return torch.cat([bias[:, None], c.atanh()], 1), dict(
        kkt=err,
        boundary=int((c.abs() == BOX).sum()),
        pre=float(original.mean()),
        post=float(updated.mean()),
        mse_before=float(want.square().mean()),
        mse_after=float((want - actual).square().mean()),
        attainable=float((candidate - d - actual).square().mean()),
    )


def evaluate(z, head, batch):
    x, y = batch[:2]
    assert len(z) == len(x)
    w, b = head
    p = (z @ w + b).argmax(1)
    d = dict(
        n=len(y), hits=int((p == y).sum()), prediction=encode(p.numpy().astype("u1"))
    )
    if len(batch) > 2:
        who = batch[2]
        d["held"] = int(((p == y) & ((who == 4) | (who == 5))).sum())
    return d


@torch.enable_grad()
def learn_head(x, y, seed):
    W = torch.zeros((x.size(1), 20), requires_grad=True)
    b = torch.zeros(20, requires_grad=True)
    optimizer = torch.optim.AdamW([W, b], lr=0.03, weight_decay=0.01)
    for idx in torch.randint(
        len(y), (40, 256), generator=torch.Generator().manual_seed(seed + 2017)
    ):
        optimizer.zero_grad(set_to_none=True)
        F.cross_entropy(x[idx] @ W + b, y[idx]).backward()
        optimizer.step()
    return W.detach(), b.detach()


def refit(seed, data):
    reference = read(f"shd_rev_{seed}_physical.json")
    torch.manual_seed(seed)
    net = Model("physical")
    X, Y = data[0]
    ix = torch.randint(
        len(Y), (STEPS, 128), generator=torch.Generator().manual_seed(8511 + seed)
    )
    assert digest(ix) == reference["order"] and digest(net.w) == reference["mixer"]
    optimizer = torch.optim.AdamW(net.parameters(), lr=0.01, weight_decay=0.01)
    for batch in ix[: reference["selected"]]:
        optimizer.zero_grad(set_to_none=True)
        F.cross_entropy(net(X[batch]), Y[batch]).backward()
        optimizer.step()
    score, pred = test(net, *data[2][:2])
    assert (pred.numpy() == decode(reference["test"]["prediction"])).all()
    return net, dict(steps=reference["selected"], hits=score["hits"], same=True)


@torch.no_grad()
def setup(key, seed, data):
    clock = {}
    X, Y = data[0]
    with timer(clock, "fit"):
        if key == "bp":
            with torch.enable_grad():
                model, proof = refit(seed, data)
            W, b = model.enc.weight.detach().T, model.enc.bias.detach()
        else:
            W, proof = front(X, Y, key, seed)
            b = torch.zeros(W.size(1))

        def activate(q):
            return (q @ W + b).sigmoid().flatten(1)

        z = activate(X)
    with timer(clock, "apply"):
        panel = [z, activate(data[1][0]), activate(data[2][0])]
    return (
        panel,
        model if key == "bp" else None,
        dict(clock=clock, proof=proof, encoder=digest(W)),
    )


@torch.no_grad()
def mix(axis, seed, data, z, model, kind):
    x, a, b = z
    y = data[0][1]
    table = []
    report = []
    cost = {}
    with timer(cost, "mix"):
        if kind != "off":
            for j in range(DEPTH):
                s = pair(x, j)
                if kind == "reachable":
                    w, d = reachable(s, y)
                elif kind == "clip":
                    w, d = transfer(s, y, "full")
                else:
                    w, d = model.w[j].detach(), {}
                table.append(w)
                report.append(d)
                x = unpair(step(s, w, DEPTH), j)
        f = 4 * (x - 0.5)
    with timer(cost, "apply"):

        def encode_panel(p):
            for j, w in enumerate(table):
                p = unpair(step(pair(p, j), w, DEPTH), j)
            return 4 * (p - 0.5)

        q, r = encode_panel(a), encode_panel(b)
    choices = {}
    assert not f.requires_grad
    for key in ["ridge", "head_bp"] + (["whole_bp"] if kind == "trained" else []):
        with timer(cost, key):
            if key == "ridge":
                head = readout(f, y)
            elif key == "head_bp":
                head = learn_head(f, y, seed)
            else:
                head = model.head.weight.detach().T, model.head.bias.detach()
        choices[key] = dict(
            valid=evaluate(q, head, data[1]), test=evaluate(r, head, data[2])
        )
        if key == "whole_bp":
            assert (
                choices[key]["test"]["prediction"]
                == read(f"shd_rev_{seed}_physical.json")["test"]["prediction"]
            )
    return dict(
        choices=choices, report=report, clock=cost, phase=[digest(w) for w in table]
    )


def run(path, out, seed):
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    assert seed in SEEDS
    out.mkdir(exist_ok=True)
    path_out = out / f"repair_{seed}.json"
    files = [
        "TARGET_REPAIR_PLAN.md",
        "target_repair.py",
        "direct_pairs.py",
        "shd_reversible.py",
        "quote_inverse.py",
        "shd_rev_index.json",
        "direct_trial.json",
        f"shd_rev_{seed}_physical.json",
    ]
    fixed = dict(
        sources={k: sha(k) for k in files}, seed=seed, torch=str(torch.__version__)
    )
    prior = read("shd_rev_index.json")
    check(prior["sources"])
    data = inputs(path)
    d = read(path_out) if path_out.exists() else dict(fixed=fixed, rows={})
    assert d["fixed"] == fixed
    offset = SEEDS.index(seed) * 2
    for key in AXES[offset:] + AXES[:offset]:
        if key in d["rows"]:
            continue
        z, model, details = setup(key, seed, data)
        rows = {}
        for kind in MIX + (["trained"] if key == "bp" else []):
            rows[kind] = mix(key, seed, data, z, model, kind)
            item = rows[kind]["choices"]["ridge"]
            print(
                seed, key, kind, item["valid"]["hits"], item["test"]["held"], flush=True
            )
        d["rows"][key] = dict(details=details, panel=rows)
        save(path_out, d)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
