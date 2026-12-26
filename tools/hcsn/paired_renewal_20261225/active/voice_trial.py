"""Frozen acoustic speaker evidence, protected recognition update and causal price gating."""

from pathlib import Path
import sys, json
import torch
from stream_gate import PEOPLE, order, option, sha
from stream_refine import gate, collect, FIELDS, WIDTHS, GATES
from voice_profile import prepare, profiles, BANKS, METHODS
from guarded_write import Guard, basis
from vocab_model import timer
from price_targets import equal, digest
from relation_results import check, read
from soft_record import encode

SEEDS = [0, 40009, 90199, 143053, 194149]
LABELS = [
    f"{b}_{s}_{w}_{g}" for b in BANKS for s in METHODS for w in WIDTHS for g in GATES
]
MAIN = LABELS.index("joint_self_joint_option")


def trial(row, cache, bank, P, box, prev, repeat):
    k = row["k"]
    w = cache["w0"]
    data = cache["features"]
    ix = row["support_idx"]
    clock = {}
    with timer(clock, "update"):
        support = data[k][0][ix]
        old = support @ w
        guard = Guard(support, P)
        delta, _, _, gap, _ = guard.protected(box[0] - old, box[1] - old)
        drift = float((cache["prior"] @ delta).abs().max())
        assert gap < 1e-7 and drift < 1e-10
    takes = [
        row["query_idx"] if p == k else torch.arange(len(data[p][0])) for p in PEOPLE
    ]
    people = torch.cat(
        [torch.full((len(i),), p) for i, p in zip(takes, PEOPLE, strict=True)]
    )
    label = torch.cat([data[p][1][take] for p, take in zip(PEOPLE, takes, strict=True)])
    with timer(clock, "verify_enrollment"):
        s, cal, rates = profiles(bank, k, ix, takes)
    with timer(clock, "recognition"):
        x = torch.cat([data[p][0][take] for p, take in zip(PEOPLE, takes, strict=True)])
        base = equal(x @ w)
        update = equal(x @ delta)
    rounds = []
    results = []
    error = 0.0
    for seed in SEEDS:
        perm = order(
            people, k, 32, row["seed"] + 100000 * k + row["shots"] * 1000 + seed
        )
        if seed in SEEDS[:3]:
            assert digest(perm) == prev["rounds"][SEEDS.index(seed)]["schedule"]
        with timer(clock, "gate" + str(seed)):
            weights, drive = gate(s[:, perm])
            assert (
                weights.shape == (len(LABELS), len(perm))
                and (weights >= 0).all()
                and (weights <= 1).all()
            )
            if repeat:
                assert torch.allclose(
                    gate(s[:, perm[:123]])[0], weights[:, :123], atol=1e-10, rtol=0
                )
        with timer(clock, "score" + str(seed)):
            total, _ = collect(
                weights, people[perm], base[perm], update[perm], label[perm]
            )
            results.append(total)
            prediction = (base[perm] + weights[MAIN, :, None] * update[perm]).argmax(1)
        with timer(clock, "price" + str(seed)):
            v = option(drive[0, :2], True).prod(0)
            discrepancy = float((v - weights[MAIN]).abs().max())
            assert discrepancy < 1e-9 and torch.equal(
                prediction, (base[perm] + v[:, None] * update[perm]).argmax(1)
            )
            error = max(discrepancy, error)
        rounds.append(dict(schedule=digest(perm), prediction=digest(prediction)))
    return dict(
        speaker=k,
        shots=row["shots"],
        seed=row["seed"],
        support=digest(ix),
        price_error=error,
        anchor=drift,
        calibration=cal,
        profile=rates,
        clock=clock,
        rounds=rounds,
        stats=encode(torch.stack(results).numpy().astype("<f8")),
    )


def atomic(dest, item):
    tmp = dest.with_suffix(".temp")
    tmp.write_text(json.dumps(item, separators=(",", ":"), allow_nan=False) + "\n")
    tmp.replace(dest)


@torch.no_grad()
def run(cachefile, root, out):
    torch.set_num_threads(1)
    out.mkdir(exist_ok=True)
    earlier = read("stream_gate.json")
    prev = read("stream_refine.json")
    check(earlier["sources"])
    check(prev["sources"])
    cache = torch.load(cachefile, map_location="cpu", weights_only=True)
    lo, hi = cache["coded"]["physical16"]
    assert digest(lo) == earlier["lower"] and digest(hi) == earlier["upper"]
    assert (
        digest(cache["prior"]) == earlier["prior"]
        and digest(cache["target"]) == earlier["target"]
    )
    files = [
        "VOICE_PLAN.md",
        "voice_profile.py",
        "voice_trial.py",
        "voice_events.py",
        "stream_refine.py",
        "stream_gate.py",
        "stream_refine.json",
        "stream_gate.json",
        "price_targets.py",
        "guarded_write.py",
    ]
    P = basis(cache["prior"])
    bank, meta = prepare(cache, root)
    info = dict(
        sources={k: sha(k) for k in files},
        fields=FIELDS,
        seeds=SEEDS,
        labels=LABELS,
        main=MAIN,
        people=list(PEOPLE),
        torch=str(torch.__version__),
        raw=meta["source"],
    )
    header = out / "voice_index.json"
    if header.exists():
        assert read(header)["fixed"] == info
    else:
        atomic(header, dict(fixed=info, preparation=meta))
    print(meta["clock"], flush=True)
    offset = 0
    for i, row in enumerate(cache["rows"]):
        stop = offset + len(row["support_idx"])
        dest = out / f"voice_{i:02d}.json"
        p = prev["records"][i]
        if not dest.exists():
            q = trial(
                row, cache, bank, P, (lo[offset:stop], hi[offset:stop]), p, i % 3 == 0
            )
            atomic(dest, q)
            print(
                i,
                dest.stat().st_size,
                q["price_error"],
                q["clock"]["gate0"]["cpu"],
                flush=True,
            )
        result = read(dest)
        assert all(result[f] == p[f] for f in ("speaker", "shots", "seed", "support"))
        offset = stop
    assert offset == len(lo)
    h = read(header)
    h["files"] = {p.name: sha(p) for p in sorted(out.glob("voice_??.json"))}
    assert len(h["files"]) == 27
    atomic(header, h)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
