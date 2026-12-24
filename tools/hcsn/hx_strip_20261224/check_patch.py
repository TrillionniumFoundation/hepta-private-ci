"""Recalculate threshold counts and verify exact program and original Colab output."""

from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import mean, median

from patch_package import build_patch
from patch_trial import DATA, PATCH_ARMS, SEEDS_LARGE


def verify():
    r = json.loads(Path("patch_t4.json").read_text())
    raw = json.dumps(r, separators=(",", ":"), allow_nan=False).encode()
    assert (
        sha256(build_patch().encode()).hexdigest()
        == "72c39965aa751c7a14db6e7d6666c09f57b03eeb9e81a25b7e5002aac863ed79"
    )
    assert (
        sha256(raw).hexdigest()
        == "a626a4e7fe92c072168110b6a1ea4a1eb17499790ceb366756f3e2e5d3c43539"
    )
    assert (r["key"], r["hardware"]) == (DATA, "Tesla T4")
    order = []
    for seed in SEEDS_LARGE:
        arms = PATCH_ARMS.copy()
        random.Random(seed).shuffle(arms)
        order.extend((seed, m) for m in arms)
    assert [(v["seed"], v["mode"]) for v in r["results"]] == order
    print(r["setup"])
    previous = json.loads(Path("mnist_t4.json").read_text())
    for name in PATCH_ARMS:
        c = [v for v in r["results"] if v["mode"] == name]
        for v in c:
            assert 0 < v["feature"] <= v["fit"] and min(v["query"], v["peak"]) > 0
            assert v["dim"] == {"stack": 1024, "raw": 784}.get(name, 512)
            assert v["centers"] == (0 if name.endswith("linear") else 2048)
            assert v["coeff"] == (v["centers"] or v["dim"]) * 10
            assert 0 <= v["val"] <= 5000 and 0 <= v["correct"] <= 10000
            assert len(bytes.fromhex(v["pred"])) == 32 and 0 <= v["fp64_residual"] < 2e-7
        print(
            name,
            sum(v["val"] >= 4850 for v in c),
            mean(v["correct"] / 100 for v in c),
            *[median(v[k] for v in c) for k in ["feature", "fit", "query"]],
            round(max(v["peak"] for v in c) / 2**20, 1),
            max(v["fp64_residual"] for v in c),
            sum(bool(v["fallback"]) for v in c),
            [len(v["refinement"]) for v in c],
            [v["correct"] for v in c]
        )
    old = {v["seed"]: v["pred"] for v in previous["results"] if v["mode"] == "raw_nys"}
    print(
        "same raw predictions",
        sum(v["pred"] == old[v["seed"]] for v in r["results"] if v["mode"] == "raw"),
    )


if __name__ == "__main__":
    verify()
