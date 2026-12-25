"""Audit the saved holdouts and replay all 220 weight snapshots when present."""

from hashlib import sha256
import argparse
import json
import re
from pathlib import Path
import numpy as np
import torch
import restart_audio as a


def data(split):
    return [json.loads(Path(f"restart_audio_{split}_{i}.json").read_text()) for i in range(5)]


def arrays(d, k):
    hits = np.zeros(12)
    counts = np.zeros(12)
    for v in d:
        hits += v["runs"][k]["speaker"]
        counts += v["counts"]
    return hits, counts


def by_person(d, k):
    hits, counts = arrays(d, k)
    return 100 * hits[counts > 0] / counts[counts > 0]


def evaluate(d, k):
    hits, counts = arrays(d, k)
    return 100 * hits.sum() / counts.sum()


def replay(root, out, d):
    for v in d:
        split, i = v["split"], v["index"]
        _, _, x, y, u = a.folder(root, i) if split == "fold" else a.features(root, "bands")
        for key, ref in v["runs"].items():
            network = a.model(key.split("_", 1)[1], v["seed"])
            path = out / "restart_models" / f"{split}_{i}_{key}.npz"
            with np.load(path, allow_pickle=False) as z:
                assert (
                    sha256(
                        b"".join(k.encode() + b"\0" + z[k].tobytes() for k in sorted(z.files))
                    ).hexdigest()
                    == ref["model"]
                )
                network.load_state_dict({k: torch.from_numpy(z[k]) for k in z.files})
            cur = a.predict(network, x, y, u)
            for tag in ("speaker", "pred", "right"):
                assert cur[tag] == ref[tag]
        print("replayed", split, i, len(v["runs"]), flush=True)


def table(split):
    d = data(split)
    for i, v in enumerate(d):
        old = json.loads(Path(f"nominal_audio_{split}_{i}.json").read_text())
        assert v["split"] == split and v["index"] == i and v["seed"] == a.SEEDS[i]
        assert all(v[t] == old[t] for t in ("counts", "seed", "train", "test"))
        assert len(v["counts"]) == 12 and sum(v["counts"]) == v["test"]
        assert sorted(map(tuple, v["order"])) == sorted(a.JOBS)
        assert sorted(v["runs"]) == sorted(m + "_" + k for k, m in a.JOBS)
        for k, m in a.JOBS:
            key = m + "_" + k
            r = v["runs"][key]
            assert r["size"] == (12980 if k == "block" else 6164)
            assert len(r["loss"]) == (12 if m == "bp" else 0) and np.isfinite(r["loss"]).all()
            assert r["right"] == sum(r["speaker"]) and all(
                0 <= s <= n for s, n in zip(r["speaker"], v["counts"])
            )
            assert min(r[t] for t in ("cpu", "wall", "query")) > 0
            assert all(re.fullmatch("[a-f0-9]{64}", r[t]) for t in ("model", "pred"))

    for k in sorted(d[0]["runs"]):
        h, n = arrays(d, k)
        x = by_person(d, k)
        new = 100 * h[4:6].sum() / n[4:6].sum() if split == "official" else None
        print(
            split,
            k,
            evaluate(d, k),
            x.mean(),
            new,
            *[float(np.median([v["runs"][k][s] for v in d])) for s in ("cpu", "wall", "query")],
        )
    return d


def differences(d):
    old = [json.loads(Path(f"nominal_audio_{v['split']}_{v['index']}.json").read_text()) for v in d]
    d = [dict(v, runs={**o["runs"], **v["runs"]}) for o, v in zip(old, d)]
    pairs = [
        (m + "_" + k, m + "_" + k + "_" + ab)
        for m in ("both", "bp")
        for k in ("q", "z")
        for ab in ("local", "static", "noput", "nocall")
    ]
    pairs.extend(
        [
            (m + "_" + k, ref)
            for m in ("both", "bp")
            for k in ("q", "z")
            for ref in (
                m + "_ssm",
                m + "_lif",
                m + "_matched_tanh",
                "bp_tied",
                "bp_block",
                "both_undo50",
                "bp_flow20",
            )
        ]
    )
    pairs.extend([("both_" + k, "bp_" + k) for k in ("q", "z")])
    if d[0]["split"] == "fold":
        # The two people tested by the same model form a cluster.
        for a, b in pairs:
            z = []
            for v in d:
                y = by_person([v], a) - by_person([v], b)
                assert len(y) == 2
                z.append(y.mean())
            # All 5^5 ordered bootstrap samples of the five fixed evaluation pairs.
            ids = np.indices((5,) * 5).reshape(5, -1).T
            lo, hi = np.quantile(np.mean(np.asarray(z)[ids], axis=1), [0.025, 0.975])
            print("paired", a, b, np.round([np.mean(z), lo, hi, *z], 5))
    else:
        for a, b in pairs:
            v = [evaluate([row], a) - evaluate([row], b) for row in d]
            ratio = [row["runs"][b]["cpu"] / row["runs"][a]["cpu"] for row in d]
            print("seeds", a, b, np.round([np.mean(v), min(v), max(v), np.median(ratio)], 5))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--replay", type=Path, nargs=2, metavar=("SHD", "OUT"))
    args = p.parse_args()
    torch.set_num_threads(1)
    for s in ("official", "fold"):
        d = table(s)
        differences(d)
        if args.replay:
            replay(*args.replay, d)
