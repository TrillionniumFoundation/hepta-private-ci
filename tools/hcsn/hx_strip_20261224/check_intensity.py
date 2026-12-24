"""Verify model choices, unchanged panel grouping and all bidirectional IEO rank totals."""

import json
from pathlib import Path
from hashlib import sha256
import numpy as np
from check_retrieval import read, metrics, compare


def selection():
    raw = Path("select_pair.jsonl").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "c65d9196e168c207953292d4d7231da44e3e7be539350d98cf4c36d3ab8b8440"
    )
    grid = {v["mode"]: v for v in map(json.loads, raw.splitlines())}
    assert set(grid) == {"raw", "tanh", "direct"}
    base = read()
    for name, v in grid.items():
        hidden = [None] if name == "raw" else [[1, 0.2], [1, 0.65], [0, 0.65]]
        assert [t[0] for t in v["trials"]] == [
            [h, e, r, k]
            for h in hidden
            for e in [0, 1]
            for r in [0.01, 0.1, 1.0, 10.0]
            for k in [2, 4, 8, 16]
        ]
        winner = max(v["trials"], key=lambda t: t[1])
        assert winner == [v["choice"], v["valid"]]
        assert all(max(l["orthogonality"]) < 1e-9 for l in v["canonical"])
        val, mrr = metrics([v], "validation")
        assert v["valid"] == [round(val.mean() * 288 * 60 / 100), round(mrr * 288 * 3600 / 100)]
        known, _ = metrics([v], "known")
        novel, _ = metrics([v], "novel")
        print(
            name,
            v["choice"],
            "validation, known, novel, change interval vs first",
            round(float(val.mean()), 3),
            round(float(known.mean()), 3),
            round(float(novel.mean()), 3),
            compare(known, metrics(base[name], "known")[0]),
        )
    return grid


def verify():
    grid = selection()
    panel = json.loads(Path("intensity_data.json").read_text())
    assert panel["actors"] == 27 and panel["inputs"] == 405
    sources = [json.loads(Path(n + ".json").read_text()) for n in ("media", "followup")]
    assert len({s["decoder"] for s in sources + [panel]}) == 1
    assert len({s["manifest"] for s in sources + [panel]}) == 3
    raw = Path("intensity.jsonl").read_bytes()
    assert (
        sha256(raw).hexdigest()
        == "0ed2d5cadaf71140b21d742bf4c78e32ee97c3aad6198080851b5a2687db5d78"
    )
    rows = [json.loads(v) for v in raw.splitlines()]
    assert [v["seed"] for v in rows] == [0, 11, 37, 83, 127, 211]
    results = {}
    for r in rows:
        assert r["source"] == [v["manifest"] for v in sources]
        assert r["manifest"] == panel["manifest"]
        assert set(r["results"]) == (
            {"bp", "attention", "lif"} if r["seed"] else {"direct", "raw", "tanh", "original"}
        )
        for name, v in r["results"].items():
            assert len(bytes.fromhex(v["fingerprint"])) == 32
            if name in grid:
                assert v["fingerprint"] == grid[name]["fingerprint"]
            h, p = [np.array(v[k]) for k in ["people", "expression"]]
            assert h.shape == (27, 2, 3) and p.shape == (5, 2, 3)
            assert h.min() >= 0 and p.min() >= 0
            np.testing.assert_allclose(h.sum(2), 15)
            np.testing.assert_allclose(p.sum(2), 81)
            np.testing.assert_allclose(h.sum(0), p.sum(0))
            results.setdefault(name, []).append(h / 15)
    scored = {}
    for name, v in results.items():
        h = np.mean(v, axis=0)
        a = h[..., 0] * 100
        scored[name] = a
        print(
            name,
            "A/V, V/A, recall, MRR",
            *[
                round(float(t), 3)
                for t in [*a.mean(0), a.mean(), (100 * h / np.arange(1, 4)).sum(-1).mean()]
            ]
        )
    for name, a in scored.items():
        print(name, "vs chance", compare(a, np.full_like(a, 100 / 3)))
    for name in ["bp", "direct"]:
        for k, b in scored.items():
            if k != name:
                print(name, k, compare(scored[name], b))


if __name__ == "__main__":
    verify()
