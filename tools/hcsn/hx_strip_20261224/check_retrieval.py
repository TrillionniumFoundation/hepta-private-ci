"""Recompute ranks and actor bootstrap intervals without a GPU or media files."""

import json
from pathlib import Path
from statistics import median
from hashlib import sha256
import numpy as np


def metrics(rows, panel):
    h = np.array([r["panels"][panel] for r in rows])
    sizes = {"known": (27, 684), "novel": (27, 222), "validation": (8, 144)}
    people, n = sizes[panel]
    assert h.shape == (len(rows), people, 2, 6)
    assert np.isfinite(h).all() and h.min() >= 0
    np.testing.assert_allclose(h.sum((1, 3)), n)
    counts = h.sum(-1)
    assert np.allclose(counts, counts[:1, :, :1])
    assert counts.min() >= 6
    p = h / counts[..., None]
    return p[..., 0].mean(0) * 100, (p / np.arange(1, 7)).sum(-1).mean() * 100


def compare(a, b):
    d = (a - b).mean(1)
    assert len(d) == 27
    idx = np.random.default_rng(5021).integers(0, len(d), (20000, len(d)))
    low, high = np.quantile(d[idx].mean(1), [0.025, 0.975])
    return [round(float(v), 3) for v in (d.mean(), low, high)] + [int(np.sum(d > 0))]


def read():
    s = Path("retrieval.jsonl").read_bytes()
    assert (
        sha256(s).hexdigest() == "99aa43e71b5722d655ce4e5870fc92bc42dcbd89a2f2ad6574176697277b3e8e"
    )
    obs = [json.loads(line) for line in s.splitlines()]
    assert [r["seed"] for r in obs] == [11, 37, 83, 127, 211]
    inputs = [json.loads(Path(n + ".json").read_text())["manifest"] for n in ("media", "followup")]
    arms = {}
    for i, r in enumerate(obs):
        assert r["inputs"] == inputs
        expected = {"attention", "lif", "bp", "unpair", "order"}
        if not i:
            expected.update(("raw", "raw_all", "tanh", "direct"))
        assert set(r["results"]) == expected
        for mode, v in r["results"].items():
            assert v["weights"] == (
                8736 if mode.startswith("raw") else 9216 if mode == "attention" else 9056
            )
            if mode in ("attention", "lif", "bp"):
                assert len(v["loss"]) == 18 and all(np.isfinite(v["loss"]))
            else:
                assert len(v["canonical"]) == (1 if mode.startswith("raw") else 3)
                assert max(max(l["orthogonality"]) for l in v["canonical"]) < 1e-9
            assert v["fit"] > 0 and v["measure"] > 0
            arms.setdefault(mode, []).append(v)
    return arms


def show(arms):
    panel = {}
    for mode, rows in arms.items():
        val, _ = metrics(rows, "validation")
        known, km = metrics(rows, "known")
        novel, nm = metrics(rows, "novel")
        panel[mode] = known
        print(
            mode,
            "valid, A/V, V/A, both, MRR, novel, MRR, cpu",
            *[
                round(a, 4)
                for a in [
                    val.mean(),
                    *known.mean(0),
                    known.mean(),
                    km,
                    novel.mean(),
                    nm,
                    median(v["fit"] for v in rows),
                ]
            ]
        )
    for a in ["bp", "direct"]:
        for b in panel:
            if a != b:
                print(a, b, compare(panel[a], panel[b]))


if __name__ == "__main__":
    show(read())
