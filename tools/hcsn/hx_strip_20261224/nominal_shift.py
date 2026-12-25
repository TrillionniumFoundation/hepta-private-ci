"""What if a user's first requests do not span the training vocabulary?"""

from pathlib import Path
from hashlib import sha256
import argparse
import json
from time import process_time as cpu
import torch
import numpy as np
import nominal_pilot as p
from nominal_edit import pack, load

SCENES = {
    "random": range(20),
    "low": range(10),
    "high": range(10, 20),
    "head": range(4),
    "tail": range(16, 20),
}
KEYS = ("both_undo50", "bp_undo50", "both_ssm", "bp_block")
KINDS = ("none", "location", "readout", "cascade", "balance", "project", "recover")
COUNT = 32


def draw(ids, labels, values):
    """Sampler only. No selected label is returned to the model."""
    member = np.isin(labels[ids].numpy(), list(values))
    order = np.argsort(~member, kind="stable")
    selected = ids[order[:COUNT]]
    return selected, int(member[order[:COUNT]].sum())


def fit(x, y, s):
    """Return source-only linear maps taking observed average to estimated shift."""
    start = cpu()
    z = x.double().mean(1)
    sums = torch.zeros(20, 70, dtype=torch.double).index_add_(0, y, z)
    fixed = sums / torch.bincount(y)[:, None]
    contrast = (fixed[1:] - fixed[0]).T
    basis, sv, _ = torch.linalg.svd(contrast, full_matrices=True)
    rank = int((sv > sv[0] * 1e-10).sum())
    q = basis[:, rank:]
    residual = z - fixed[y]
    a = []
    for person in s.unique():
        take = s == person
        count = torch.bincount(y[take], minlength=20)
        if count.min() == 0:
            raise ValueError("missing speaker-by-class group")
        mu = torch.zeros_like(fixed).index_add_(0, y[take], residual[take]) / count[:, None]
        a.append(mu.mean(0))
    a = torch.stack(a)
    a = a - a.mean(0)
    b = a.T @ a / (len(a) - 1)
    # Estimate within-speaker noise using source speaker-class residuals.
    _, idx = s.unique(return_inverse=True)
    g = idx * 20 + y
    blocks = torch.zeros((20 * len(a), 70), dtype=z.dtype)
    blocks.index_add_(0, g, z)
    diff = z - (blocks / torch.bincount(g)[:, None])[g]
    noise = diff.T @ diff / (len(z) - len(blocks))
    noise.diagonal().add_(0.0001)
    direct = COUNT / (COUNT + 16.0) * (q @ q.T)
    v = torch.linalg.solve(q.T @ (b + noise / COUNT) @ q, q.T)
    w = b @ q @ v
    err = max(float((m @ contrast).abs().max()) for m in (direct, w))
    normal = float((w @ (b + noise / COUNT) @ q - b @ q).abs().max())
    return dict(project=direct, recover=w), dict(
        rank=rank,
        annihilation=err,
        normal=normal,
        cpu=cpu() - start,
        norms=[float(torch.linalg.matrix_norm(m, 2)) for m in (direct, w)],
    )


def personalize(net, pilot, ref, maps):
    """Read source parameters and the unlabeled pilot only."""
    assert len(pilot) == COUNT
    answer = {"none": (None, None, None)}
    costs = {"none": 0.0}
    first = p.front(net)
    for tag, m in maps.items():
        start = cpu()
        change = m @ pilot.double().mean((0, 1))
        answer[tag] = (None, (first.bias.double() - first.weight.double() @ change).float(), None)
        costs[tag] = cpu() - start
    start = cpu()
    answer["location"] = p.transform(first, pilot, "location")[0]
    costs["location"] = cpu() - start
    center, temp, _ = ref
    strength = COUNT / (COUNT + 16.0)
    b = net.head.bias.double()
    start = cpu()
    raw = net(pilot)
    forward = cpu() - start
    start = cpu()
    answer["readout"] = (None, None, (b + strength * (center - raw.double().mean(0))).float())
    costs["readout"] = cpu() - start + forward
    start = cpu()
    delta, _ = p.equalize(raw, temp)
    answer["balance"] = (None, None, (b + delta).float())
    costs["balance"] = cpu() - start + forward
    start = cpu()
    with p.patch(net, answer["location"]):
        u = net(pilot).double()
    answer["cascade"] = (None, answer["location"][1], (b + strength * (center - u.mean(0))).float())
    costs["cascade"] = cpu() - start + costs["location"]
    return answer, costs


def evaluate(net, q, labels, edits, costs, original):
    hits = {}
    for tag in KINDS:
        if tag == "none":
            scores = original
        elif tag in ("readout", "balance", "cascade"):
            base = early if tag == "cascade" else original
            # Compute with the actual model, then independently check the affine update.
            with p.patch(net, edits[tag]):
                scores = torch.cat([net(t) for t in q.split(256)])
            check = base.double() + edits[tag][2].double() - net.head.bias.double()
            assert abs(scores.double() - check).max() < 2e-4
        else:
            with p.patch(net, edits[tag]):
                scores = torch.cat([net(t) for t in q.split(256)])
        if tag == "location":
            early = scores
        assert scores.isfinite().all()
        pred = scores.argmax(-1)
        hits[tag] = dict(
            right=int((pred == labels).sum()),
            flips=int((pred != original.argmax(-1)).sum()),
            cost=costs[tag],
        )
    return hits


@torch.no_grad()
def run(root, out, split, i):
    x, y, s, e, z, h = pack(root, split, i)
    maps, stats = fit(x, y, s)
    assert max(stats["annihilation"], stats["normal"]) < 1e-10
    print(split, i, stats, flush=True)
    old = json.loads((out / f"nominal_pilot_{split}_{i}.json").read_text())
    doc = dict(split=split, index=i, stats=stats, models={})
    people = [4, 5] if split == "official" else h.unique().tolist()
    for k in KEYS:
        net, _ = load(out, split, i, k)
        state = [a.clone() for a in net.parameters()]
        ref = p.reference(net, x)
        rows = []
        for seed in p.SEEDS:
            for u, (pool, query) in zip(people, p.partitions(h, people, seed)):
                prior = old["models"][k]["panels"][len(rows)]
                assert prior["digest"] == sha256(query.astype("<i8").tobytes()).hexdigest()
                q = e[query]
                base = torch.cat([net(t) for t in q.split(256)])
                cases = {}
                for name, target in SCENES.items():
                    selected, count = draw(pool, z, target)
                    assert not np.intersect1d(selected, query).size
                    edits, costs = personalize(net, e[selected], ref, maps)
                    r = evaluate(net, q, z[query], edits, costs, base)
                    if name == "random":
                        for tag in KINDS[:5]:
                            assert (r[tag]["right"], r[tag]["flips"]) == tuple(
                                prior["results"]["32"][tag][m] for m in ("right", "flips")
                            )
                    cases[name] = dict(count=count, results=r)
                rows.append(dict(person=u, seed=seed, count=len(q), cases=cases))
                assert all(torch.equal(w, a) for w, a in zip(state, net.parameters()))
        doc["models"][k] = rows
        print(
            k,
            [sum(v["cases"]["head"]["results"][tag]["right"] for v in rows) for tag in KINDS],
            flush=True,
        )
    (out / f"nominal_shift_{split}_{i}.json").write_text(
        json.dumps(doc, separators=(",", ":"), allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("split", choices=("official", "fold"))
    ap.add_argument("index", type=int, choices=range(5))
    ar = ap.parse_args()
    run(ar.root, ar.out, ar.split, ar.index)
