"""Validation-selected 900-update comparisons. Preserve failures and exact seed pairing."""

from pathlib import Path
import json, hashlib, sys
from statistics import fmean, median
import numpy as np
import torch
from longer import ARMS, DIGEST, Variant
from longer_host import SEEDS
from byte_net import PREFIX, raw, split, assess
from byte_results import verify
from replay_long import held
from byte_host import suffix
from book_transfer import restore
from byte_direct import learn
from sparse_panel import mechanisms, score
from sparse_write import compile_table, Table

PAIRS = [("hybrid", m) for m in ARMS if m != "hybrid"] + [
    ("cross", "sigcross"),
    ("sighybrid", "sigcross"),
    ("cross", "gru"),
    ("local", "gru"),
    ("recency", "attention"),
]


def audit(data):
    assert data["device"] == "cpu" and data["gpu"] is None
    assert data["text"] == PREFIX and data["confirmation_text"] == DIGEST
    assert data["check_device"] == "cpu" and data["cuda_reduction"] == sum(
        n * n for n in range(117)
    )
    fits = {(q["seed"], q["method"]): q for q in data["records"]}
    assert len(fits) == len(data["records"]) == len(SEEDS) * len(ARMS) == 36
    counts = {name: sum(p.numel() for p in Variant(name).parameters()) for name in ARMS}
    for s in SEEDS:
        idx = torch.randint(
            262145 - 64, (900, 16), generator=torch.Generator().manual_seed(s + 3900)
        )
        sha = hashlib.sha256(idx.numpy().tobytes()).hexdigest()
        for arm in ARMS:
            r = fits[s, arm]
            assert r["parameters"] == counts[arm] and 25000 <= counts[arm] <= 25600
            assert r["index_digest"] == sha and r["steps"] == 900
            assert [z[0] for z in r["history"]] == list(range(100, 901, 100))
            assert all(
                r[k][0] <= 1e-5 and r[k][1] > 1e-7
                for k in ["causal_before", "causal_after"]
            )
            assert r["wall"] >= r["history"][-1][2] and r["process"] > 0
            assert min(r["history"], key=lambda v: v[1])[:2] == [
                r["best"],
                r["validation"],
            ]
            verify(r["test"])
            verify(r["test"]["confirmation"], 131072)
    return fits


def summary(data):
    fits = audit(data)
    report = dict(
        methods={}, pairs={}, warmup=data["warmup"], load=data["load"], seeds=SEEDS
    )
    for k in ARMS:
        rows = [fits[s, k] for s in SEEDS]
        item = dict(
            parameters=rows[0]["parameters"],
            best_steps=[r["best"] for r in rows],
            validation=fmean(r["validation"] for r in rows),
            val300=fmean(r["history"][2][1] for r in rows),
            val900=fmean(r["history"][-1][1] for r in rows),
            wall=fmean(r["wall"] for r in rows),
            process=fmean(r["process"] for r in rows),
            test=fmean(r["test"]["bpb"] for r in rows),
            new=fmean(r["test"]["confirmation"]["bpb"] for r in rows),
            accurate=fmean(r["test"]["confirmation"]["correct"] / 131072 for r in rows),
        )
        for gate in [3.5, 3.2, 3.0]:
            hit = [
                next(((i, t) for i, v, t in r["history"] if v <= gate), None)
                for r in rows
            ]
            valid = [t[1] for t in hit if t is not None]
            item[str(gate)] = dict(
                first=hit,
                n=len(valid),
                median_all=median(valid) if len(valid) == 4 else None,
            )
        report["methods"][k] = item

    def blocks(k):
        return np.array([fits[s, k]["test"]["confirmation"]["blocks"] for s in SEEDS])

    def compare(d):
        return dict(
            mean=float(d.mean()),
            delta=d.mean(1).tolist(),
            wins=int((d.mean(1) < 0).sum()),
            better=int((d.mean(0) < 0).sum()),
            blocks=d.shape[1],
        )

    for a, b in PAIRS:
        report["pairs"][a + "-" + b] = compare(blocks(a) - blocks(b))
    report["interaction"] = compare(
        blocks("hybrid") - blocks("cross") - blocks("sighybrid") + blocks("sigcross")
    )
    image = json.load(open("replay_long.json"))
    checkpoint = fits[image["seed"], image["model"]]
    assert checkpoint["best"] == image["best"]
    for label, ref in [
        ("validation", checkpoint["validation"]),
        ("test", checkpoint["test"]["bpb"]),
        ("confirmation", checkpoint["test"]["confirmation"]["bpb"]),
    ]:
        assert abs(ref - image["panels"][label]["bpb"]) < 1.0e-7
    return report


def replay(path, work):
    torch.set_num_threads(1)
    panel = held(path)
    tail = suffix(path)
    tr = split(raw(path), "cpu")[0].numpy()
    bank = compile_table(learn(tr[:-1], tr[1:]))
    counts = {}
    for tag, mk, pack in mechanisms(bank):
        t = mk()
        if pack:
            t = Table.unpack(t.pack())
        counts[tag] = score(t, panel)
    replay = {}
    nets = restore(work)
    meta = json.loads((Path(work) / "byte_cpu.json").read_text())
    for k in ["cross", "hybrid", "sighybrid", "gru"]:
        pred = assess(nets[k], panel)
        stored = next(
            r for r in meta["records"] if r["seed"] == 1459 and r["method"] == k
        )
        assert pred == stored["test"]["confirmation"]
        replay[k] = dict(new=pred["bpb"], tail=assess(nets[k], tail))
    if hashlib.sha256(Path(path).read_bytes()[700000:831073]).hexdigest() != DIGEST:
        raise ValueError("slice")
    return dict(books=counts, seed1459=replay, byte_sum=int(panel[0].sum()))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        out = replay(*sys.argv[1:])
        Path("long_secondary.json").write_text(
            json.dumps(out, separators=(",", ":"), allow_nan=False) + "\n"
        )
    else:
        data = json.loads(Path("longer_host.json").read_text())
        out = summary(data)
        aux = json.loads(Path("long_secondary.json").read_text())
        assert aux["byte_sum"] == data["check_sum"]
        Path("long_results.json").write_text(
            json.dumps(out, indent=1, allow_nan=False) + "\n"
        )
