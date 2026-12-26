"""Timed frozen design solves, with all predictions and original warm start identities."""

from pathlib import Path
import sys
import torch
from shd_reversible import inputs, SEEDS, DEPTH, pair, unpair, save
from target_repair import setup, reachable, learn_head, evaluate
from direct_pairs import readout
from ce_head import data, values, residual, solve, adam, check_small
from quote_inverse import step
from relation_data import sha
from relation_results import read, check
from vocab_model import digest, timer
from soft_record import encode
import numpy as np

BODIES = [
    "pca_reachable",
    "pca_off",
    "between_reachable",
    "weighted_reachable",
    "bp_trained",
]
METHODS = ["ridge", "adamw", "adam", "plain", "accelerated"]


@torch.no_grad()
def design(body, seed, batches, prior):
    axis, kind = body.split("_")
    z, model, info = setup(axis, seed, batches)
    old = prior["rows"][axis]
    assert info["encoder"] == old["details"]["encoder"]
    train, a, b = z
    table = []
    times = {}
    with timer(times, "mix_fit"):
        if kind != "off":
            for j in range(DEPTH):
                s = pair(train, j)
                w = (
                    model.w[j].detach()
                    if kind == "trained"
                    else reachable(s, batches[0][1])[0]
                )
                table.append(w)
                train = unpair(step(s, w, DEPTH), j)
        x = 4 * (train - 0.5)
    assert [digest(w) for w in table] == old["panel"][kind]["phase"]
    with timer(times, "mix_apply"):

        def apply(x):
            for j, w in enumerate(table):
                x = unpair(step(pair(x, j), w, DEPTH), j)
            return 4 * (x - 0.5)

        dev, ev = apply(a), apply(b)
    times.update(info["clock"])
    assert all(not t.requires_grad for t in (x, dev, ev))
    return (x, dev, ev), dict(
        encoder=info["encoder"],
        clock=times,
        train=digest(x),
        valid=digest(dev),
        test=digest(ev),
    )


def compare(method, seed, X, batches):
    x, a, b = X
    y = batches[0][1]
    info = {}
    t = {}
    with timer(t, "head"):
        if method == "ridge":
            head = readout(x, y)
        elif method == "adamw":
            head = learn_head(x, y, seed)
        elif method == "adam":
            head = adam(x, y, seed)
        else:
            head, info = solve(x, y, method == "accelerated")
    w = torch.cat([head[0], head[1][None]])
    assert not w.requires_grad
    with timer(t, "score"):
        f, g = values(*data(x, y), w)
        valid = evaluate(a, head, batches[1])
        test = evaluate(b, head, batches[2])
    if info:
        assert (
            abs(float(f) - info["history"][-1][0]) < 1e-10
            and abs(residual(g) - info["gap"]) < 1e-10
        )
        info["history"] = encode(np.array(info["history"], dtype="<f8"))
    return dict(
        weight=digest(w),
        objective=float(f),
        bound=residual(g),
        valid=valid,
        test=test,
        trace=info,
        clock=t,
    )


def run(path, out, seed):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    out.mkdir(exist_ok=True)
    files = [
        "CE_HEAD_PLAN.md",
        "ce_head.py",
        "ce_trial.py",
        "direct_pairs.py",
        "target_repair.py",
        "shd_reversible.py",
        "quote_inverse.py",
        f"repair_{seed}.json",
        "shd_rev_index.json",
    ]
    prior = read(f"repair_{seed}.json")
    check(prior["fixed"]["sources"])
    batches = inputs(path)
    fixed = dict(
        sources={p: sha(p) for p in files},
        torch=str(torch.__version__),
        seed=seed,
        bodies=BODIES,
        methods=METHODS,
    )
    j = SEEDS.index(seed)
    for i, body in enumerate(BODIES[j:] + BODIES[:j]):
        dest = out / f"ce_{seed}_{body}.json"
        if dest.exists():
            assert read(dest)["fixed"] == fixed
            continue
        X, sig = design(body, seed, batches, prior)
        rec = {}
        pos = (i + j) % len(METHODS)
        for kind in METHODS[pos:] + METHODS[:pos]:
            q = compare(kind, seed, X, batches)
            rec[kind] = q
            if kind in ("ridge", "adamw"):
                old = prior["rows"][body.split("_")[0]]["panel"][body.split("_")[1]][
                    "choices"
                ]["ridge" if kind == "ridge" else "head_bp"]
                assert q["valid"] == old["valid"] and q["test"] == old["test"]
        item = dict(fixed=fixed, body=body, design=sig, results=rec)
        if i == 0:
            item["independent"] = check_small()
        save(dest, item)
        print(
            seed,
            body,
            [
                (k, r["test"]["held"], r["trace"].get("steps"), round(r["bound"], 7))
                for k, r in rec.items()
            ],
            flush=True,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
