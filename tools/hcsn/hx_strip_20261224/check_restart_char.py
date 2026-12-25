"""Recheck context alignment, fit/storage metrics, causality and the collected T4 manifest."""

from hashlib import sha256
import argparse
import json
import math
from pathlib import Path
import numpy as np
from restart_char_package import build
from restart_char_counts import (
    count,
    contexts,
    packed,
    unpacked,
    probabilities,
    prepared,
    SCALES,
    ROOT_HASH,
    WORDS,
    trial,
)


def check_scores(t):
    assert t["n"] == 64 * 1742 and 0 < t["right"] < t["n"]
    assert len(bytes.fromhex(t["pred"])) == 32
    assert len(t["positions"]) == 64 and min(t["positions"]) > 0
    assert abs(np.mean(t["positions"]) - t["bpc"]) < 1.0e-10


def check_archive():
    assert (
        sha256(build().encode()).hexdigest()
        == "e96d36ba30f047f718ae11fba84d2bbbdd53d5a6b8b512ba9a9ef7662d02e40f"
    )
    b = Path("char_t4.json").read_bytes()
    assert len(b) == 66512 and b.endswith(b"\n")
    assert (
        sha256(b[:-1]).hexdigest()
        == "cd628d742066672c8c3ac0eaa76ebc552e2e4707f491a7321dd8a4c3b4ecb45d"
    )
    arms = "z q zt lif point skip tanh zshift tshift gru attn".split()
    sizes = {arm: {"attn": 31745, "gru": 31569}.get(arm, 31585) for arm in arms}
    return check_rows(json.loads(b), sizes, [11, 37, 83])


def check_rows(obj, sizes, seeds):
    arms = list(sizes)
    assert obj["device"] == "Tesla T4" and obj["cuda"] == "13.0"
    assert obj["source"] == ROOT_HASH and obj["lengths"] == [13942, 1742, 1742]
    assert max(obj["check"].values()) < 3.0e-5 and obj["lif"] < 1.0e-5
    assert obj["warmup"] > 0 and obj["start"] > 0
    todo = {(a, s) for a in arms for s in seeds}
    for r in obj["results"]:
        arm = r["kind"]
        todo.remove((arm, r["seed"]))
        assert r["parameters"] == sizes[arm]
        assert r["device"] == "cuda" and r["query"] > 0 and r["seconds"] > 0
        assert len(r["checks"]) == 4 and 0 <= max(r["checks"]) < 1.0e-4
        h = r["history"]
        assert len(h) == 4 and r["epoch"] == np.argmin([q["valid"] for q in h])
        assert np.all(np.diff([0] + [a["time"] for a in h]) > 0) and h[-1]["time"] <= r["seconds"]
        assert all(
            math.isfinite(q[k]) and q[k] > 0 for q in h for k in ("loss", "valid", "last_grad")
        )
        check_scores(r["test"])
    assert not todo
    for k in arms:
        rows = [a for a in obj["results"] if a["kind"] == k]
        y = [a["test"] for a in rows]
        print(
            k,
            *np.round(
                [
                    np.mean([a["history"][a["epoch"]]["valid"] for a in rows]),
                    np.mean([a["bpc"] for a in y]),
                    np.mean([a["right"] / a["n"] * 100 for a in y]),
                    np.median([a["seconds"] for a in rows]),
                    np.median([a["query"] for a in rows]),
                ],
                6,
            )
        )


def toy():
    rng = np.random.default_rng(2345)
    x = rng.integers(0, 11, size=(11, 64))
    y = np.roll(x, -1, axis=1)
    y[:, -1] = 10
    masks = list(contexts(x))
    for h, u in enumerate(masks):
        for i, j in np.ndindex(u.shape):
            key = -1 if j + 1 < h else sum(int(x[i, j - k]) * 65**k for k in range(h))
            assert u[i, j] == key
    stats = count(x, y)
    stats2 = unpacked(packed(stats))
    for (a, b), (c, d) in zip(stats, stats2, strict=True):
        assert np.array_equal(a, c) and np.array_equal(b, d)
    p = probabilities(prepared(stats, x), 8.0)
    assert np.max(np.abs(p.sum(1) - 1.0)) < 1.0e-12
    for i, j in [(0, 0), (2, 1), (5, 2), (6, 34), (1, 63)]:
        q = np.bincount(y.ravel(), minlength=65) + 0.5
        q /= q.sum()
        for h in range(1, 5):
            a = masks[h]
            if a[i, j] >= 0:
                c = np.bincount(y[a == a[i, j]], minlength=65)
                q = (c + 8 * q) / (c.sum() + 8)
        assert np.allclose(p[i * 64 + j], q, rtol=1.0e-14, atol=1.0e-15)


def counts(file):
    obj = json.loads(Path("char_counts.json").read_text())
    assert list(obj) == ["one", "two", "three", "four", "bounded"]
    fresh = trial(file) if file else None
    for name, r in obj.items():
        assert len(bytes.fromhex(r["sha"])) == 32 and len(r["validation"]) == len(SCALES)
        assert r["words"] == 8 + 2 * sum(r["pairs"])
        assert (r["words"] <= WORDS) == (name in ("one", "two", "bounded"))
        assert r["best"] == np.argmin(r["validation"])
        assert min(r[k] for k in ("fit", "valid", "test_seconds")) > 0
        check_scores(r["test"])
        if fresh:
            for k in ("sha", "pairs", "best", "words"):
                assert fresh[name][k] == r[k]
            assert fresh[name]["test"]["pred"] == r["test"]["pred"]
            assert np.allclose(fresh[name]["validation"], r["validation"], atol=1.0e-12, rtol=0)
            assert np.allclose(
                fresh[name]["test"]["positions"], r["test"]["positions"], atol=1.0e-12, rtol=0
            )
        print(name, r["words"], r["test"]["bpc"], 100 * r["test"]["right"] / r["test"]["n"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--file")
    args = p.parse_args()
    toy()
    check_archive()
    counts(args.file)
