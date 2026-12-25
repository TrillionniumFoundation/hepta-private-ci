"""Disjoint unlabelled pilots for per-speaker edits. No query enters the editor."""

from time import process_time as cpu
import json
from pathlib import Path
from hashlib import sha256
import argparse
from contextlib import contextmanager
import numpy as np
import torch
import nominal_edit as ne

ARMS = (
    "both_undo50",
    "bp_undo50",
    "both_flow50",
    "both_ssm",
    "bp_roll",
    "bp_lif",
    "bp_tied",
    "bp_block",
)
NAMES = ("none", "location", "scale", "readout", "cascade", "balance", "swap", "reverse")
SIZES = (8, 32, 128)
SEEDS = (49017, 49018, 49019)


def partitions(h, people, seed):
    pairs = []
    for u in people:
        all_ids = np.nonzero(h.numpy() == u)[0]
        ids = np.random.default_rng(seed + 303 * u).permutation(all_ids)
        trial, query = ids[:128], ids[128:]
        assert len(query) > 0 and len(trial) == 128 and np.intersect1d(trial, query).size == 0
        pairs.append((trial, query))
    assert len(pairs) == 2
    return pairs


def front(net):
    return net.front if hasattr(net, "front") else net.blocks[0]


@contextmanager
def patch(net, data):
    first = front(net)
    params = (first.weight, first.bias, net.head.bias)
    saved = [p.clone() for p in params]
    try:
        for p, v in zip(params, data):
            if v is not None:
                p.copy_(v)
        yield
    finally:
        for p, v in zip(params, saved):
            p.copy_(v)


def transform(layer, example, kind):
    n = len(example)
    coeff = n / (n + 16.0)
    a = example.double()
    mean = a.mean((0, 1)) * coeff
    factor = torch.ones_like(mean)
    if kind == "reverse":
        mean = -mean
    elif kind == "scale":
        second = 1 - coeff + a.square().mean((0, 1)) * coeff
        factor = (second - mean.square()).rsqrt()
    weight = layer.weight.double() * factor
    bias = layer.bias.double() - weight @ mean
    return (weight.float() if kind == "scale" else None, bias.float(), None), mean, factor


def equalize(score, temp):
    z = score.double() / temp
    size, k = z.shape
    reg = 16.0 / (k * size)
    offset = torch.zeros(k, dtype=torch.double)

    def objective(b):
        return (z + b).logsumexp(1).mean() - b.mean() + reg * 0.5 * b.square().sum()

    for i in range(25):
        p = (z + offset).softmax(1)
        mean = p.mean(0)
        grad = mean - 1 / k + reg * offset
        if grad.abs().max() < 1e-11:
            break
        h = torch.diag(mean + reg) - p.T @ p / size
        step = torch.linalg.solve(h, grad)
        alpha = 1.0
        f = objective(offset)
        while objective(offset - alpha * step) > f - 0.1 * alpha * (grad @ step) + 1e-14:
            alpha *= 0.5
            if alpha < 2**-24:
                raise ArithmeticError("backtracking")
        offset -= alpha * step
    p = (z + offset).softmax(1)
    error = float((p.mean(0) - 1 / k + reg * offset).abs().max())
    assert error < 1e-9
    return offset * temp, dict(iter=i, residual=error)


def reference(net, x):
    start = cpu()
    scores = torch.cat([net(b) for b in x.split(256)]).double()
    center = scores.mean(0)
    temp = float((scores - scores.mean(1, keepdim=True)).square().mean().sqrt().clamp_min(1e-3))
    return center, temp, cpu() - start


def editor(net, pilot, other, ref):
    # No labels, recording identities or evaluation clips are part of this function.
    center, temp, _ = ref
    out = {"none": (None, None, None)}
    info = {"none": dict(cost=0.0)}
    for key in ("location", "scale", "swap", "reverse"):
        start = cpu()
        raw = other if key == "swap" else pilot
        data, m, f = transform(front(net), raw, key)
        elapsed = cpu() - start
        with patch(net, data):
            candidate = front(net)(raw)
        rawcheck = front(net)(((raw.double() - m) * f).float())
        err = float(abs(rawcheck - candidate).max())
        assert err < 2e-4
        assert key == "scale" or data[0] is None
        info[key] = dict(cost=elapsed, first_error=err)
        out[key] = data

    n = len(pilot)
    strength = n / (n + 16.0)
    start = cpu()
    base = net(pilot)
    forward = cpu() - start
    start = cpu()
    out["readout"] = (
        None,
        None,
        (net.head.bias.double() + strength * (center - base.double().mean(0))).float(),
    )
    info["readout"] = dict(cost=cpu() - start + forward)
    start = cpu()
    delta, report = equalize(base, temp)
    out["balance"] = (None, None, (net.head.bias.double() + delta).float())
    info["balance"] = dict(cost=cpu() - start + forward, **report)
    start = cpu()
    with patch(net, out["location"]):
        y = net(pilot).double()
    bias = net.head.bias.double() + strength * (center - y.mean(0))
    out["cascade"] = (*out["location"][:2], bias.float())
    info["cascade"] = dict(cost=cpu() - start + info["location"]["cost"])
    return out, info


def verify_query(net, x, y, mapping, info):
    runs = {}
    for key in NAMES:
        start = cpu()
        with patch(net, mapping[key]):
            s = torch.cat([net(b) for b in x.split(256)])
        elapsed = cpu() - start
        if key == "none":
            base = s
        if key == "location":
            adjusted = s
        if key in ("cascade", "readout", "balance"):
            temp = adjusted if key == "cascade" else base
            e = s.double() - temp.double() - (mapping[key][2].double() - net.head.bias.double())
            info[key]["last_error"] = float(e.abs().max())
            assert info[key]["last_error"] < 2e-4
        guess = s.argmax(-1)
        runs[key] = dict(
            **info[key],
            right=int((guess == y).sum()),
            query=elapsed,
            flips=int((guess != base.argmax(-1)).sum()),
        )
    return runs


@torch.no_grad()
def study(split, i, root, out):
    x, _, _, e, z, h = ne.pack(root, split, i)
    ids = [4, 5] if split == "official" else h.unique().tolist()
    keyspace = list(ARMS)
    np.random.default_rng(i + 993).shuffle(keyspace)
    doc = dict(people=ids, split=split, index=i, models={})
    for key in keyspace:
        net, _ = ne.load(out, split, i, key)
        net(x[:64])
        params = [p.clone() for p in net.parameters()]
        ref = reference(net, x)
        rows = []
        for seed in SEEDS:
            pairs = partitions(h, ids, seed)
            for j, (pilot, query) in enumerate(pairs):
                trial = e[pilot]
                alien = e[pairs[1 - j][0]]
                patches = {n: editor(net, trial[:n], alien[:n], ref) for n in SIZES}
                reports = {n: verify_query(net, e[query], z[query], *patches[n]) for n in SIZES}
                assert all(torch.equal(a, b) for a, b in zip(params, net.parameters()))
                assert len(set(t["none"]["right"] for t in reports.values())) == 1
                rows.append(
                    dict(
                        person=ids[j],
                        seed=seed,
                        count=len(query),
                        digest=sha256(query.astype("<i8").tobytes()).hexdigest(),
                        results=reports,
                    )
                )
        doc["models"][key] = dict(source=ref[2], scale=ref[1], panels=rows)
        print(
            split,
            i,
            key,
            [sum(p["results"][32][k]["right"] for p in rows) for k in NAMES],
            flush=True,
        )
    (out / f"nominal_pilot_{split}_{i}.json").write_text(
        json.dumps(doc, separators=(",", ":"), allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("split", choices=("official", "fold"))
    p.add_argument("index", type=int, choices=range(5))
    args = p.parse_args()
    study(args.split, args.index, args.root, args.out)
