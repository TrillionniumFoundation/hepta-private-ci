"""Test exact removal of class contrasts and verify the paired stress experiment."""

import json
from pathlib import Path
import numpy as np
import torch
import nominal_shift as sh
from check_nominal_pilot import reports as pilots, resample


def oracle():
    torch.manual_seed(231)
    y = torch.arange(600) % 20
    s = torch.arange(600) // 100
    z = torch.randn(600, 8, 70)
    maps, r = sh.fit(z, y, s)
    mean = torch.stack([z[y == k].double().mean((0, 1)) for k in range(20)])
    assert r["rank"] == 19 and max(r["normal"], r["annihilation"]) < 1e-10
    w = maps["project"] * 1.5
    assert torch.allclose(w @ w, w) and torch.allclose(w, w.T)
    for m in maps.values():
        d = mean @ m.T
        assert (d - d.mean(0)).abs().max() < 1e-9
        # One speaker offset plus a different mixture over classes.
        a, b = torch.randn(2, 20, dtype=torch.double).softmax(-1)
        v = torch.randn(70, dtype=torch.double)
        assert torch.allclose((v + a @ mean) @ m.T, (v + b @ mean) @ m.T)
    ids = np.arange(128)[::-1].copy()
    for target in sh.SCENES.values():
        take, n = sh.draw(ids, y, target)
        u = [i for i in ids if y[i].item() in target]
        v = [i for i in ids if y[i].item() not in target]
        assert list(take) == (u + v)[: sh.COUNT] and n == min(len(u), sh.COUNT)


def reports(split):
    return [json.loads(Path(f"nominal_shift_{split}_{i}.json").read_text()) for i in range(5)]


def validate(split):
    d = reports(split)
    before = pilots(split)
    counts = []
    for i, (v, prior) in enumerate(zip(d, before, strict=True)):
        assert (v["split"], v["index"]) == (split, i)
        st = v["stats"]
        assert st["rank"] == 19 and max(st["normal"], st["annihilation"]) < 1e-10
        assert abs(st["norms"][0] - 2 / 3) < 1e-10 and np.isfinite(st["norms"][1])
        assert set(v["models"]) == set(sh.KEYS)
        cv = None
        for k, rows in v["models"].items():
            a = [[row["cases"][n]["count"] for n in sh.SCENES] for row in rows]
            if cv is None:
                cv = a
                counts.extend(a)
            assert cv == a
            for r, b in zip(rows, prior["models"][k]["panels"], strict=True):
                assert all(r[q] == b[q] for q in ("person", "count", "seed"))
                assert set(r["cases"]) == set(sh.SCENES)
                for n, c in r["cases"].items():
                    assert 0 <= c["count"] <= sh.COUNT and set(c["results"]) == set(sh.KINDS)
                    base = b["results"]["32"]
                    for key, t in c["results"].items():
                        assert abs(t["right"] - base["none"]["right"]) <= t["flips"] <= r["count"]
                        assert 0 <= t["right"] <= r["count"] and t["cost"] >= 0
                        if key == "none" or (n == "random" and key in sh.KINDS[:5]):
                            assert all(t[l] == base[key][l] for l in ("right", "flips"))
    print(split, np.mean(counts, 0), np.min(counts, 0))
    for key in sh.KEYS:
        mat = np.array(
            [
                [
                    [
                        [100 * r["cases"][n]["results"][m]["right"] / r["count"] for m in sh.KINDS]
                        for n in sh.SCENES
                    ]
                    for r in v["models"][key]
                ]
                for v in d
            ]
        )
        skew = mat[:, :, 1:, :].mean((1, 2))
        print(
            key,
            "stress",
            np.round(skew.mean(0), 4),
            "standard",
            np.round(mat[:, :, 0, :].mean((0, 1)), 4),
        )
        if split == "fold":
            for j, k in enumerate(sh.KINDS[1:], 1):
                print(k, "vs original", np.round(resample(skew[:, j] - skew[:, 0]), 4))


if __name__ == "__main__":
    torch.set_num_threads(1)
    oracle()
    for split in ("fold", "official"):
        validate(split)
