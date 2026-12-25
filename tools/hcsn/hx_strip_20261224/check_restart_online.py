"""Replay token budgets and every causal mixture. No cloud calls are required."""

import argparse
from pathlib import Path
import json
import numpy as np
import restart_online as m
from scipy.special import logsumexp


def block(doc, case):
    t = case["t"]
    n = case["n"]
    assert n == (doc["lengths"][2] - 1) // t
    assert max(case["checks"]) == 0.0 and len(case["checks"]) == 4
    fit = case["validation"]
    assert len(fit["values"]) == len(m.GRID) and fit["offset"] == m.GRID[np.argmin(fit["values"])]
    for a, b, c in fit["choices"].values():
        assert a > 0 and b in m.BIAS and c in m.GAIN
    use = case["usage"]
    assert 0 < use["peak_rows"] <= use["peak_pairs"] <= 8 * t - 36
    assert use["stream_one_hot"] == 2 * doc["v"] * use["peak_rows"]
    assert use["batch_bytes"] == n * t * 8 * 2 * doc["v"]
    rows = case["results"]
    names = (
        "frozen",
        "online",
        "posterior",
        "constant",
        "point",
        "ema",
        "z",
        "zt",
        "strong",
        "hedge",
    )
    assert tuple(rows) == names
    a = []
    for k, r in rows.items():
        z = np.array(r["by_block"])
        assert len(z) == n and z.min() > 0
        assert abs(z.mean() / t - r["bpc"]) < 1.0e-12
        assert 0 < r["right"] < r["n"] == n * t
        assert len(bytes.fromhex(r["digest"])) == 32
        assert 0 <= r["mix"] <= 1 and 0 <= r["sd"] <= 0.500001
        a.append(z)
    y = a.pop()
    stack = np.stack(a)
    pred = np.log2(len(a)) - logsumexp(-np.log(2) * stack, axis=0) / np.log(2)
    assert np.max(np.abs(pred - y)) < 1.0e-8
    assert (
        np.max(
            np.abs(np.log2(2) - logsumexp(-np.log(2) * stack[:2], axis=0) / np.log(2) - stack[2])
        )
        < 1.0e-8
    )
    gap = y - stack.min(0)
    assert np.min(gap) > -1.0e-9 and np.max(gap) < np.log2(len(a)) + 1.0e-9
    assert abs(np.max(gap) - case["bounds"]["gap_max"]) < 1.0e-9
    print(doc["key"], t, *[round(r["bpc"], 6) for r in rows.values()], float(np.max(gap)))


def independently(x, counts):
    # No encoded addresses. Each order uses a literal tuple, checked before storing the next symbol.
    for row, seq in enumerate(x.tolist()):
        for h in range(1, 9):
            seen = {}
            for t in range(h - 1, len(seq)):
                current = tuple(seq[t + 1 - h : t + 1])
                history = seen.get(current)
                actual = counts[h - 1, row * len(seq) + t]
                if history is None:
                    assert not actual.any()
                    history = seen[current] = np.zeros_like(actual)
                else:
                    assert np.array_equal(actual, history)
                if t + 1 < len(seq):
                    history[seq[t + 1]] += 1


def inspect(key, root):
    d = json.loads(Path(f"online_{key}.json").read_text())
    assert d["key"] == key and [r["t"] for r in d["cases"]] == [64, 1024]
    setup = d["setup"]
    assert setup["size"] <= m.table.LIMIT and len(bytes.fromhex(setup["sha"])) == 32
    assert setup["selected"] == np.argmin(setup["scales"])
    assert setup["scale"] == m.table.SCALES[setup["selected"]]
    for case in d["cases"]:
        block(d, case)
    if not root:
        return
    v, parts = m.load(root, key)
    assert len(v) == d["v"] and list(map(len, parts)) == d["lengths"]
    raw, s = m.fit(len(v), parts)
    assert s["sha"] == setup["sha"]
    for a in d["cases"]:
        x, y = m.cut(parts[2], a["t"])
        c, _ = m.counts(x, len(v))
        independently(x, c)
        del c
        out = m.trial(raw, len(v), parts, a["t"])
        assert out["usage"] == a["usage"]
        assert out["validation"]["offset"] == a["validation"]["offset"]
        for k, r in out["validation"]["choices"].items():
            assert np.max(abs(np.array(r) - a["validation"]["choices"][k])) < 1.0e-10
        for k, r in out["results"].items():
            old = a["results"][k]
            assert r["right"] == old["right"] and r["digest"] == old["digest"]
            assert np.max(abs(np.asarray(r["by_block"]) - old["by_block"])) < 1.0e-7
        print("ok", key, x.shape, flush=True)


if __name__ == "__main__":
    q = argparse.ArgumentParser()
    q.add_argument("--root")
    opt = q.parse_args()
    for key in m.HOME:
        inspect(key, opt.root)
