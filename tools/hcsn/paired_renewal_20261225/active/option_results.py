"""Rebuild every matched activation contrast, independently verify order and coverage."""

import hashlib
import json
import random
from pathlib import Path
from statistics import fmean, median

import numpy as np
import torch

from byte_net import PREFIX
from byte_results import verify
from option_net import ARMS, CLOUD, DIGEST, HOST, ZERO, Unit, hashes


def audit(d):
    seeds = HOST if d["device"] == "cpu" else CLOUD
    if seeds == CLOUD:
        assert "T4" in d["gpu"] and d["device"] == "cuda"
    else:
        assert d["tables"] == hashes() and d["zero"] == ZERO and d["gpu"] is None
    assert (
        d["confirmation_text"] == DIGEST
        and d["text"] == PREFIX
        and d["cuda_reduction"] == sum(t * t for t in range(117))
    )
    assert d["check_device"].split(":")[0] == d["device"]
    rows = {}
    schedule = []
    for k in ARMS:
        assert sum(p.numel() for p in Unit(k).parameters()) == 25568
    for seed in seeds:
        arm = ARMS.copy()
        random.Random(seed + 348).shuffle(arm)
        pos = torch.randint(
            262145 - 64, (900, 16), generator=torch.Generator().manual_seed(seed + 3900)
        )
        for k in arm:
            schedule.append((seed, k))
            item = d["records"][len(schedule) - 1]
            assert (item["seed"], item["method"]) == (seed, k)
            assert (
                item["parameters"] == 25568
                and item["index_digest"]
                == hashlib.sha256(pos.numpy().tobytes()).hexdigest()
            )
            assert item["steps"] == 900 and [v[0] for v in item["history"]] == list(
                range(100, 901, 100)
            )
            assert [item["best"], item["validation"]] == min(
                item["history"], key=lambda r: r[1]
            )[:2]
            assert all(
                item[a][0] <= 1.0e-5 and item[a][1] > 1.0e-7
                for a in ["causal_before", "causal_after"]
            )
            assert item["wall"] >= item["history"][-1][-1] and item["process"] > 0
            verify(item["test"])
            verify(item["test"]["confirmation"], 131072)
            rows[seed, k] = item
    assert len(rows) == len(d["records"]) == 20
    return seeds, rows


def summary(d):
    seeds, rows = audit(d)

    def scores(k):
        return np.array([rows[s, k]["test"]["confirmation"]["blocks"] for s in seeds])

    report = {"scores": {}, "contrasts": {}}
    for k in ARMS:
        cases = [rows[s, k] for s in seeds]
        report["scores"][k] = dict(
            validation300=fmean(r["history"][2][1] for r in cases),
            validation900=fmean(r["history"][-1][1] for r in cases),
            best=[r["best"] for r in cases],
            test=fmean(r["test"]["bpb"] for r in cases),
            secondary=float(scores(k).mean()),
            accuracy=fmean(
                r["test"]["confirmation"]["correct"] / 131072 for r in cases
            ),
            wall=median(r["wall"] for r in cases),
            cpu=median(r["process"] for r in cases),
        )
    for i, a in enumerate(ARMS):
        for b in ARMS[i + 1 :]:
            delta = scores(a) - scores(b)
            per = delta.mean(1)
            report["contrasts"][a + "-" + b] = dict(
                mean=float(delta.mean()),
                differences=per.tolist(),
                wins=int((per < 0).sum()),
                blocks=int((delta.mean(0) < 0).sum()),
            )
    return report


def verify_resume(d, *paths):
    prior = []
    phases = []
    for p in paths:
        blob = Path(p).read_bytes()
        v = json.loads(blob)
        assert prior == v["records"][: len(prior)]
        prior = v["records"]
        assert prior == d["records"][: len(prior)]
        phases.append(
            dict(
                sha=hashlib.sha256(blob).hexdigest(),
                n=len(prior),
                warmup=v["warmup"],
                load=v["load"],
            )
        )
    assert (
        phases[-1]["sha"] == d["resume"]["original_sha"]
        and phases[-1]["n"] == d["resume"]["reused"]
    )
    return phases


def prefix_hashes(d, phases):
    prior = 0
    for t in phases:
        n = t["n"]
        assert prior < n < len(d["records"])
        raw = {k: d[k] for k in ("device", "gpu", "torch", "text")}
        raw.update(load=t["load"], records=d["records"][:n], warmup=t["warmup"])
        data = json.dumps(raw, allow_nan=False, separators=(",", ":")) + "\n"
        assert hashlib.sha256(data.encode()).hexdigest() == t["sha"]
        prior = n
    assert d["resume"]["original_sha"] == phases[-1]["sha"]
    assert d["resume"]["reused"] == prior
    assert d["resume"]["score_batch"] == 64


if __name__ == "__main__":
    import sys

    stats = json.loads(Path(sys.argv[1]).read_text())
    result = summary(stats)
    if sys.argv[2:]:
        result["resumed"] = verify_resume(stats, *sys.argv[2:])
        prefix_hashes(stats, result["resumed"])
    print(json.dumps(result, indent=1, allow_nan=False))
