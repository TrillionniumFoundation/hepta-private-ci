"""Causal speaker gating with fixed-scale leave-one-out calibration, no test feedback."""

from pathlib import Path
import sys
import torch
from stream_gate import (
    PEOPLE,
    FEATURES,
    axes,
    estimate,
    evidence,
    histogram,
    order,
    moving,
    option,
    sha,
)
from guarded_write import Guard, basis
from vocab_model import timer
from price_targets import equal, digest
from relation_results import read, check
from soft_record import encode
from external_suite import atomic

SEEDS = [0, 40009, 90199]
DIRECTIONS = ["mean", "ridge"]
WIDTHS = ["now", "history", "joint", "conservative", "minimum"]
GATES = ["option", "hard", "sigmoid"]
LABELS = [
    f"{t}_{f}_{w}_{g}"
    for t in DIRECTIONS
    for f in FEATURES
    for w in WIDTHS
    for g in GATES
]
MAIN = LABELS.index("ridge_concat_joint_option")
FIELDS = [
    "n",
    "early",
    "hits",
    "frozen",
    "early_hits",
    "early_frozen",
    "changed",
    "early_changed",
    "sum_gate",
]


def ridge(x, z, verify=False):
    n, m = len(x), len(z)
    X = torch.nn.functional.pad(torch.cat([x, z]), (0, 1), value=1.0)
    size = X.new_tensor([n] * n + [m] * m).sqrt()
    target = X.new_tensor([1.0] * n + [-1.0] * m)
    A = X / size[:, None]
    b = target / size
    eye = torch.eye(n + m, dtype=X.dtype)
    system = A @ A.T + 0.005 * eye
    C = torch.linalg.cholesky(system)
    dual = torch.cholesky_solve(b[:, None], C)[:, 0]
    w = A.T @ dual
    denom = 0.005 * torch.cholesky_inverse(C).diagonal()
    loo = target - size * (0.005 * dual) / denom
    assert (denom > 0).all() and (denom <= 1 + 1e-12).all()
    if verify:
        for j in (0, n - 1, n, n + m - 1):
            keep = torch.arange(n + m) != j
            q = A[keep].T @ torch.linalg.solve(system[keep][:, keep], b[keep])
            assert abs(loo[j] - X[j] @ q) < 1e-10
    high, low = loo[:n].mean(), loo[n:].mean()
    return w[:-1], (high + low) / 2 - w[-1], (high - low) / 2


def gate(s):
    # Inputs: [six frozen discriminants, sequence]. Every temporal operation is causal.
    past = moving(s)[:, 2]
    drive = torch.stack(
        [4 * (s - 0.25), 4 * (past - 0.5), 4 * (s - 0.75), 4 * (past - 0.75)], 1
    )
    values = torch.stack(
        [option(drive), (drive > 0).double(), (2 * drive).sigmoid()], 2
    )
    a, b, c, d = values.unbind(1)
    return torch.stack([a, b, a * b, c * d, torch.minimum(a, b)], 1).flatten(
        0, 2
    ), drive


def collect(stream, who, logits, delta, y):
    n = len(who)
    shift = torch.ones(n, dtype=torch.bool)
    shift[1:] = who[1:] != who[:-1]
    age = torch.arange(n) - torch.where(shift, torch.arange(n), 0).cummax(0).values
    base = logits.argmax(1)
    selected = (logits[None] + stream[:, :, None] * delta[None]).argmax(2)
    result = []
    for p in PEOPLE:
        all_rows = who == p
        early = all_rows & (age < 4)

        def total(mask):
            return stream.new_full((len(stream),), int(mask.sum()))

        correct = selected == y
        changed = selected != base
        out = torch.stack(
            [
                total(all_rows),
                total(early),
                (correct & all_rows).sum(1),
                total((base == y) & all_rows),
                (correct & early).sum(1),
                total((base == y) & early),
                (changed & all_rows).sum(1),
                (changed & early).sum(1),
                stream[:, all_rows].sum(1),
            ],
            1,
        )
        result.append(out)
    return torch.stack(result), selected[MAIN]


def trial(row, cache, h, project, box, prev, first):
    data = cache["features"]
    w = cache["w0"]
    k = row["k"]
    ix = row["support_idx"]
    clocks = {}
    with timer(clocks, "update"):
        t = cache["prior"]
        support = data[k][0][ix]
        old = support @ w
        guard = Guard(support, project)
        delta, _, _, gap, _ = guard.protected(box[0] - old, box[1] - old)
        assert gap < 1e-7 and (t @ delta).abs().max() < 1e-10
    with timer(clocks, "estimate"):
        a = axes(support, h[k][ix])
        b = axes(t, h[0])
        profiles = [estimate(x, z) for x, z in zip(a, b, strict=True)]
    with timer(clocks, "ridge"):
        profiles.extend(ridge(x, z, first) for x, z in zip(a, b, strict=True))
    raw = []
    hist = []
    labels = []
    people = []
    for p in PEOPLE:
        x, y = data[p]
        take = row["query_idx"] if k == p else torch.arange(len(x))
        raw.append(x[take])
        hist.append(h[p][take])
        people.append(torch.full((len(take),), p))
        labels.append(y[take])
    who = torch.cat(people)
    answer = torch.cat(labels)
    with timer(clocks, "features"):
        inputs = axes(torch.cat(raw), torch.cat(hist))
        base = equal(inputs[0] @ w)
        update = equal(inputs[0] @ delta)
        scores = torch.stack(
            [evidence(inputs[i % 3], pr) for i, pr in enumerate(profiles)]
        )
        assert torch.isfinite(scores).all()
    results = []
    error = 0.0
    rounds = []
    for switch in SEEDS:
        perm = order(
            who, k, 32, row["seed"] + 100000 * k + row["shots"] * 1000 + switch
        )
        assert switch or digest(perm) == prev["blocks"]["32"]["sequence"]
        with timer(clocks, "gates" + str(switch)):
            r = scores[:, perm]
            weights, drive = gate(r)
            assert (
                len(weights) == len(LABELS)
                and (weights >= 0).all()
                and (weights <= 1).all()
            )
        if first:
            sub = 123
            short, _ = gate(r[:, :sub])
            assert float((short - weights[:, :sub]).abs().max()) < 1e-10
        with timer(clocks, "score" + str(switch)):
            stats, pred = collect(
                weights, who[perm], base[perm], update[perm], answer[perm]
            )
            results.append(stats)
        with timer(clocks, "main_replay" + str(switch)):
            quotes = option(drive[-1, :2], True).prod(0)
            d = float((quotes - weights[MAIN]).abs().max())
            assert d < 1e-9 and torch.equal(
                pred, (base[perm] + quotes[:, None] * update[perm]).argmax(1)
            )
            error = max(error, d)
        rounds.append(dict(schedule=digest(perm), primary=digest(pred)))
    return dict(
        speaker=k,
        seed=row["seed"],
        shots=row["shots"],
        support=digest(ix),
        rounds=rounds,
        profile_scales=[float(p[2]) for p in profiles],
        clock=clocks,
        price_error=error,
        stats=encode(torch.stack(results).numpy().astype("<f8")),
    )


@torch.no_grad()
def run(cachefile, mass, dest):
    torch.set_num_threads(1)
    earlier = read("stream_gate.json")
    check(earlier["sources"])
    cache = torch.load(cachefile, map_location="cpu", weights_only=True)
    assert (
        digest(cache["prior"]) == earlier["prior"]
        and digest(cache["target"]) == earlier["target"]
    )
    h = histogram(mass, cache)
    p = basis(cache["prior"])
    lo, hi = cache["coded"]["physical16"]
    assert digest(lo) == earlier["lower"] and digest(hi) == earlier["upper"]
    files = [
        "stream_refine.py",
        "STREAM_REFINE_PLAN.md",
        "stream_gate.json",
        "stream_gate.py",
        "soft_record.py",
        "guarded_write.py",
    ]
    fixed = dict(
        sources={f: sha(f) for f in files},
        labels=LABELS,
        seeds=SEEDS,
        fields=FIELDS,
        people=list(PEOPLE),
        main=MAIN,
        torch=str(torch.__version__),
    )
    obj = read(dest) if dest.exists() else dict(**fixed, records=[])
    assert all(obj[k] == v for k, v in fixed.items())
    offset = 0
    for j, row in enumerate(cache["rows"]):
        stop = offset + len(row["support_idx"])
        prev = earlier["records"][j]
        assert row["support"] == prev["support"]
        if j >= len(obj["records"]):
            obs = trial(
                row, cache, h, p, (lo[offset:stop], hi[offset:stop]), prev, j % 3 == 0
            )
            obj["records"].append(obs)
            atomic(dest, obj)
            print(j, obs["price_error"], obs["clock"]["ridge"]["cpu"], flush=True)
        offset = stop


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
