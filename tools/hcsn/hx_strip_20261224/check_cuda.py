"""Verify task identity and summarize the repeated CPU and HeptaRuntime observations."""

from hashlib import sha256
import json
import math
from pathlib import Path
import random
from statistics import mean, median

from bundle import build


def digest(x):
    return sha256(x.encode()).hexdigest()


def read():
    cpu, gpu = [json.loads(Path(f"matched_{n}.json").read_text()) for n in ["cpu", "cuda"]]
    assert digest(build()) == "9b5b0be78095302c0e4292599737f6a4a8294b04944c2310589ba41d188080e9"
    # Restore the producer's json.dump formatting before comparing the artifact.
    assert (
        digest(json.dumps(gpu))
        == "0251f8540e2cfb0579f124814b894bd51f6b2fe99a757eeacf60d269ee837425"
    )
    assert (cpu["accelerator"], gpu["accelerator"]) == ("cpu", "Tesla T4")
    modes = ["white_dual", "dual", "white_fresh", "lif", "attention", "tanh", "white_dual_ridge"]
    order = []
    for seed in [11, 37, 83, 127, 211]:
        shuffled = modes.copy()
        random.Random(seed).shuffle(shuffled)
        order.extend((seed, m) for m in shuffled)
    pairs = {}
    for k, d in [("cpu", cpu), ("cuda", gpu)]:
        assert d["dataset"] == "f6d9e39f37dc45d327f6db33428ee58970ccceabb2535a5c179de35886b70443"
        assert (d["train"], d["eval"], d["epochs"], d["steps"]) == (1347, 450, 18, 108)
        assert [(v["seed"], v["mode"]) for v in d["results"]] == order
        for v in d["results"]:
            assert (
                v["device"] == k
                and 0 <= v["correct"] <= 450
                and len(bytes.fromhex(v["pred"])) == 32
            )
            assert v["n_parameters"] == (2758 if v["mode"] == "attention" else 2746)
            assert all(math.isfinite(v[t]) and v[t] > 0 for t in ("train", "query"))
            assert (v["peak"] is None) if k == "cpu" else (v["peak"] > 0)
            assert (v["grad"] is None) if v["mode"].endswith("_ridge") else (0 < v["grad"] < 1e10)
            pairs[k, v["seed"], v["mode"]] = v
    for file, suffix in [("bal_train", ""), ("bal_ridge", "_ridge")]:
        rows = [
            r
            for r in map(json.loads, Path(file + ".jsonl").read_text().splitlines())
            if r["task"] == "digits"
        ]
        assert len(rows) == 5
        for r in rows:
            for m, o in r["arms"].items():
                if m + suffix in modes:
                    assert pairs["cpu", r["seed"], m + suffix]["pred"] == o["pred"]
    return cpu, gpu, modes


if __name__ == "__main__":
    cpu, gpu, modes = read()
    for m in modes:
        a, b = [[r for r in d["results"] if r["mode"] == m] for d in (cpu, gpu)]
        row = lambda v: [
            mean(x["correct"] for x in v) / 4.5,
            median(x["train"] for x in v),
            median(x["query"] for x in v) * 1000,
        ]
        print(
            m,
            *[round(p, 5) for p in row(a) + row(b)],
            round(max(x["peak"] for x in b) / 2**20, 3),
            sum(x["pred"] == y["pred"] for x, y in zip(a, b, strict=True)),
        )
