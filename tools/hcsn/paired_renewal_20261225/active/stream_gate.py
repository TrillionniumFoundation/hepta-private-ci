"""Causal evidence gates. Only the stream scheduler and the scorer have speaker IDs."""

from pathlib import Path
from time import perf_counter as now
import sys, json, hashlib
import torch
from torch.nn.functional import normalize
from guarded_write import Guard, basis
from price_targets import equal, digest, physical, ROOT2
from hear_search import load
from universal_output import smooth_gate
from external_suite import atomic
from vocab_model import timer

PEOPLE = (11, 4, 5)
FEATURES = ("mixed", "counts", "concat")
BLOCKS = (1, 32, 128)
WINDOWS = (1, 4, 8, 16)
GATES = ("option", "hard", "sigmoid", "cubic")


def sha(f):
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()


def histogram(path, cache):
    (x, y, s), (a, b, c) = load(path, True)
    gen = torch.Generator().manual_seed(20261225)
    ix = torch.randperm(int((s != 11).sum()), generator=gen)[:160]

    def norm(t):
        return normalize(t.sum(1).double().sqrt())

    h = {0: norm(x[s != 11][ix])}
    for k in PEOPLE:
        u, w, g = (x, y, s) if k == 11 else (a, b, c)
        assert torch.equal(cache["features"][k][1], w[g == k])
        h[k] = norm(u[g == k])
        assert h[k].size(1) == 70
    return h


def axes(x, h):
    return (x, h, torch.cat((x, h), 1) / 2**0.5)


def estimate(x, z):
    def own(a):
        return (a.sum(0).square().sum() - a.square().sum()) / (len(a) * (len(a) - 1))

    u, v = x.mean(0), z.mean(0)
    high = own(x) - u @ v
    low = u @ v - own(z)
    return u - v, (low + high) * 0.5, (high - low) * 0.5


def evidence(x, profile):
    v, center, half = profile
    return (
        (((x @ v) - center) / half).clamp(-2, 2)
        if half > 0
        else x.new_full((len(x),), -2)
    )


def order(index, k, block, seed):
    gen = torch.Generator().manual_seed(seed + 2341)
    if block == 1:
        return torch.randperm(len(index), generator=gen)
    pieces = []
    for p in sorted(PEOPLE, key=lambda u: u != k):
        idx = torch.where(index == p)[0]
        pieces.append(idx[torch.randperm(len(idx), generator=gen)].split(block))
    return torch.cat(
        [q[j] for j in range(max(map(len, pieces))) for q in pieces if j < len(q)]
    )


def moving(scores):
    n = scores.size(-1)
    c = torch.nn.functional.pad(scores.cumsum(-1), (1, 0))
    i = torch.arange(1, n + 1)
    values = []
    for w in WINDOWS:
        j = (i - w).clamp_min(0)
        values.append((c[:, i] - c[:, j]) / (i - j))
    return torch.stack(values, 1)


def option(s, physical=False):
    a, b = (smooth_gate(x, physical).clamp(0, 1) for x in (s, -s))
    assert (a + b > 0.49).all()
    return a / (a + b)


def gates(r):
    u = ((r + 1) / 2).clamp(0, 1)
    return torch.stack(
        [option(r), (r > 0).double(), (2 * r).sigmoid(), u.square() * (3 - 2 * u)], 2
    )


def trial(row, cache, cohort, projection, target_box, baseline):
    k = row["k"]
    ix, query = row["support_idx"], row["query_idx"]
    w = cache["w0"]
    prior = cache["prior"]
    data = cache["features"]
    support = data[k][0][ix]
    seen = axes(support, cohort[k][ix])
    bank = axes(prior, cohort[0])
    clocks = {}
    with timer(clocks, "profiles"):
        params = [estimate(x, z) for x, z in zip(seen, bank, strict=True)]
    with timer(clocks, "solve"):
        guard = Guard(support, projection)
        l, h = target_box
        old = support @ w
        delta, _, steps, gap, skip = guard.protected(l - old, h - old)
        drift = float((prior @ delta).abs().max())
        assert drift < 1e-10 and gap < 1e-7
    index = []
    raw = []
    labels = []
    counts = []
    for p in PEOPLE:
        u, y = data[p]
        ind = query if p == k else torch.arange(len(y))
        raw.append(u[ind])
        labels.append(y[ind])
        counts.append(cohort[p][ind])
        index.append(torch.full((len(ind),), p))
    speakers = torch.cat(index)
    x = torch.cat(raw)
    z = torch.cat(counts)
    answer = torch.cat(labels)
    n = len(x)
    with timer(clocks, "forward"):
        base = equal(x @ w)
        change = equal(x @ delta)
        scores = torch.stack(
            [evidence(a, pr) for a, pr in zip(axes(x, z), params, strict=True)]
        )
    results = {}
    for j in BLOCKS:
        seed = row["seed"] + 100000 * k + row["shots"] * 1000
        perm = order(speakers, k, j, seed)
        assert torch.equal(perm.sort().values, torch.arange(n))
        who = speakers[perm]
        keep = answer[perm]
        shifted = torch.ones(n, dtype=torch.bool)
        shifted[1:] = who[1:] != who[:-1]
        age = (
            torch.arange(n) - torch.where(shifted, torch.arange(n), 0).cummax(0).values
        )
        with timer(clocks, "gate" + str(j)):
            causal = moving(scores[:, perm])
            vals = gates(causal)
        replay = None
        if j == 32:
            main = causal[0, 2]
            with timer(clocks, "quotes"):
                priced = option(main, True)
            error = float((priced - vals[0, 2, 0]).abs().max())
            assert error < 1e-9
            replay = error
        weights = torch.cat(
            [
                torch.zeros(1, n, dtype=x.dtype),
                torch.ones(1, n, dtype=x.dtype),
                vals.flatten(0, 2),
            ],
            0,
        )
        with timer(clocks, "score" + str(j)):
            logits = base[perm][None] + weights[:, :, None] * change[perm][None]
            preds = logits.argmax(-1)
            ok = preds == keep[None]
            if j == 32:
                exact = (base[perm] + priced[:, None] * change[perm]).argmax(-1)
                assert torch.equal(exact, preds[2 + 2 * 4])
        report = {}
        for p in PEOPLE:
            selected = who == p
            early = selected & (age < 4)
            hits = ok[:, selected].sum(-1)
            initial = ok[:, early].sum(-1)
            report[p] = dict(
                n=int(selected.sum()),
                early=int(early.sum()),
                hits=hits.tolist(),
                beg=initial.tolist(),
                amplitude=[round(t, 8) for t in weights[:, selected].mean(1).tolist()],
            )
        prev = baseline["trials"]["160"]["physical16_safe"]
        assert (
            report[k]["hits"][0] == baseline["query"]
            and report[k]["hits"][1] == prev["query"]
        )
        oldkeys = [p for p in PEOPLE if (p == 11) != (k == 11)]
        assert sum(report[p]["hits"][1] for p in oldkeys) == prev["older"]
        results[j] = dict(
            scores=report,
            predictions=digest(preds),
            sequence=digest(perm),
            replay=replay,
        )
    return dict(
        speaker=k,
        seed=row["seed"],
        shots=row["shots"],
        support=digest(ix),
        profiles=[[float(t) for t in (u.norm(), c, a)] for u, c, a in params],
        steps=steps,
        gap=gap,
        skip=skip,
        drift=drift,
        clock=clocks,
        blocks=results,
    )


@torch.no_grad()
def run(cachefile, mass, dest):
    torch.set_num_threads(1)
    setup = {}
    with timer(setup, "load"):
        cache = torch.load(cachefile, map_location="cpu", weights_only=True)
        base = json.loads(Path("price_write.json").read_text())
        # The teacher floating-point vectors were regenerated. Bind the actual
        # 16-bit channel, all recovered intervals, supports and frozen anchors.
        hold = torch.randperm(7158, generator=torch.Generator().manual_seed(20261225))[
            :160
        ]
        assert digest(hold) == cache["setup"]["old"] == base["setup"]["old"]
        assert digest(cache["target"]) == cache["setup"]["sha"]
        a, d = (cache["target"] * ROOT2).chunk(2, -1)
        lo, hi, checked = physical(a, d, 16)
        reference = base["setup"]["transmission"]["physical16"]["words"]
        assert (
            checked["words"]
            == reference
            == cache["setup"]["transmission"]["physical16"]["words"]
        )
        assert torch.equal(lo, cache["coded"]["physical16"][0]) and torch.equal(
            hi, cache["coded"]["physical16"][1]
        )
        assert ((lo <= cache["target"]) & (hi >= cache["target"])).all()
        for item, original in zip(cache["rows"], base["records"], strict=True):
            assert digest(item["support_idx"]) == item["support"] == original["support"]
            assert all(item[k] == original[k] for k in ["seed", "shots", "k"])
        h = histogram(mass, cache)
    with timer(setup, "projection"):
        p = basis(cache["prior"])
    fixed = dict(
        sources={
            f: sha(f)
            for f in [
                "stream_gate.py",
                "STREAM_GATE_PLAN.md",
                "price_write.json",
                "price_targets.py",
                "guarded_write.py",
                "universal_output.py",
                "hear_search.py",
                "abandonment.py",
            ]
        },
        torch=str(torch.__version__),
        target=digest(cache["target"]),
        previous=base["setup"]["sha"],
        old_indices=digest(hold),
        physical16=reference,
        lower=digest(lo),
        upper=digest(hi),
        prior=digest(cache["prior"]),
        arms=["base", "all"]
        + [f"{a}_{w}_{g}" for a in FEATURES for w in WINDOWS for g in GATES],
    )
    result = (
        json.loads(dest.read_text())
        if dest.exists()
        else dict(**fixed, records=[], starts=[])
    )
    assert all(result[k] == v for k, v in fixed.items())
    result["starts"].append(dict(offset=len(result["records"]), setup=setup))
    lo, hi = cache["coded"]["physical16"]
    start = 0
    for i, r in enumerate(cache["rows"]):
        end = start + len(r["support_idx"])
        if i >= len(result["records"]):
            t = now()
            row = trial(
                r, cache, h, p, (lo[start:end], hi[start:end]), base["records"][i]
            )
            result["records"].append(row)
            atomic(dest, result)
            print(
                i,
                r["k"],
                r["shots"],
                row["blocks"][32]["replay"],
                now() - t,
                flush=True,
            )
        start = end
    assert start == len(lo)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
