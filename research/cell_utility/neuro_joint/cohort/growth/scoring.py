"""Evaluation of frozen paths only. No selection, fitting or feedback during evaluation."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from .fit import program
from .model import ARMS, NODES, PRIMARY, RANDOM, reassignment
from .panels import ACTS, HERE, ORDERS, SEED, SPLITS, receivers
from ..samples import check
from ..support.fit import stamp

DRAWS = 10000
Q = .05/(len(PRIMARY)*len(SPLITS))
OUTPUTS = ACTS+("CALL",)


def assess(group, bank):
    x, y = (np.vstack(u) for u in zip(*group, strict=True))
    w = np.concatenate([np.full(len(a), 1/(len(a)*len(group))) for a, _ in group])
    pred = np.clip((x @ bank.transpose(1, 0, 2).reshape(x.shape[1], -1))
                   .reshape(len(x), len(bank), y.shape[1]), 0., 1.)
    return np.einsum("i,ijk->jk", w, (pred-y[:, None])**2), len(x), y.sum(axis=0)


def compare(losses, paths, perm):
    """Order and tree averages inside clients, never as independent data points."""
    tree = losses[:, :-2].reshape(len(losses), RANDOM+1, NODES, len(OUTPUTS))
    ix = np.arange(len(losses))[:, None]
    chosen = paths[:, :, -1]
    orders = [tree[ix, 0, chosen[:, :, k]] for k in (0, -2, -1)]
    orders.append(np.einsum("okn,knt->kot", perm, tree[:, 0]))
    ids = np.arange(1, RANDOM+1)
    orders.append(tree[ix[..., None], ids, chosen[:, :, 1:-2]].mean(axis=2))
    for raw in (tree[:, 0, 0], losses[:, -2], losses[:, -1]):
        orders.append(np.broadcast_to(raw[:, None], orders[0].shape))
    output = np.stack(orders, axis=2)
    check(output.shape == (len(paths), ORDERS, len(ARMS), len(OUTPUTS)), "comparison")
    return output


def paired(diff, counts):
    n = len(diff)
    lower = float(np.quantile(counts @ diff/n, Q))
    wins = int((diff > 0).sum())
    return dict(gain=float(diff.mean()), wins=wins, worst=float(diff.min()), lower=lower,
                sources=diff.tolist(), passed=bool(diff.mean() >= .001 and wins > n/2 and lower > 0))


def table(values):
    return {name: {**dict(zip(OUTPUTS, v.tolist(), strict=True)), "main": float(v[:-1].mean())}
            for name, v in zip(ARMS, values.mean(axis=(0, 1)), strict=True)}


def summarize(orders, si, novel):
    macro = orders[..., :-1].mean(axis=-1)
    n = len(orders)
    diff = macro-macro[:, :, :1]
    counts = np.random.default_rng([SEED, 2, si]).multinomial(n, np.full(n, 1./n), DRAWS)
    contrasts = {k: paired(diff[:, :, ARMS.index(k)].mean(axis=1), counts) for k in PRIMARY}
    groups = {}
    for k, mask in (("new_domain", novel), ("version", ~novel)):
        groups[k] = dict(sources=int(mask.sum()), brier=table(orders[mask]) if mask.any() else {})
    return dict(brier=table(orders), comparisons=contrasts, groups=groups,
                by_order={k: diff[:, :, ARMS.index(k)].mean(axis=0).tolist() for k in PRIMARY})


def score_one(panel, heads, paths, local, pure_root, si, novel):
    loss, steps, count = [], 0, np.zeros(len(OUTPUTS))
    for g, bank, own in zip(panel, heads, local, strict=True):
        coef = np.concatenate([bank.reshape(-1, *own.shape), own[None], pure_root[None]])
        b, size, marginal = assess(g, coef)
        loss.append(b)
        steps += size
        count += marginal
    perm = np.stack([reassignment(chosen) for chosen in paths[:, :, -1, 0].T])
    orders = compare(np.stack(loss), paths, perm)
    out = summarize(orders, si, novel)
    out.update(steps=steps, positives=count.astype(int).tolist(), dialogues=sum(map(len, panel)))
    return out


def run(repo, work):
    folder = Path(work)
    locked = json.loads((HERE/"training.json").read_text())
    check(program() == locked["program"], "code")
    with np.load(folder/"routes.npz", allow_pickle=False) as f:
        archive = {k: f[k] for k in f.files}
    check(stamp(archive) == locked["archive"], "frozen state")
    start = perf_counter()
    panels, mask, meta = receivers(repo, archive, True)
    mixed = {k: meta[k].pop("mixed") for k in SPLITS}
    check(meta == locked["prepared"]["panels"], "evaluation partition")
    ready = perf_counter()
    reports = {}
    for si, split in enumerate(SPLITS):
        reports[split] = score_one(panels[split], archive[split+"_heads"], archive[split+"_paths"],
                                   archive[split+"_local"], archive["pure_root"], si, mask[split])
        reports[split]["includes_known"] = mixed[split]
    done = perf_counter()
    timing = json.loads((folder/"training_time.json").read_text())
    timing.update(evaluation_load_s=ready-start, evaluation_s=done-ready)
    (folder/"timing.json").write_text(json.dumps(timing, sort_keys=True, indent=1)+"\n")
    return dict(archive=locked["archive"], panels=reports, draws=DRAWS, q=Q)


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
