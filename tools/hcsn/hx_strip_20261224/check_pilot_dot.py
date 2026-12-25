"""Reference arithmetic, range limits and replay of the optional HIA executable."""

import argparse
from pathlib import Path
import json
import numpy as np
import pilot_dot as h
from check_nominal_pilot import reports as prior


def oracle():
    assert h.B - 70 * h.R * h.R > h.B // 2 and h.B + 70 * h.R * h.R < 3 * h.B // 2
    assert h.B // 2 - 5 * h.R * h.R > 0
    assert 3 * h.B // 2 + 5 * (h.R**2 + h.MASK**2) < 2**61
    assert 10 * h.MASK * h.R < 2**61
    assert h.MASK == 2 * h.R - 1 and h.CAP == 4 * h.R**2 - 1
    rng = np.random.default_rng(371)
    x = rng.normal(size=(70,))
    v = rng.normal(size=(24, 70))
    for b in h.BITS:
        a, w = h.integer(v, b), h.integer(x, b)
        e = 2 ** (-b - 1)
        packed = h.pack(a, w)
        for k, t in enumerate(packed):
            c = h.B
            for j in range(0, 70, 5):
                c = h.oracle([*t[j : j + 5], c])
                assert h.B // 2 <= c <= 3 * h.B // 2
            assert (c - h.B) == int(a[k] @ w)
            y = float(v[k] @ x)
            assert (
                abs(y - (c - h.B) * 2.0 ** (-2 * b))
                <= e * (abs(x).sum() + abs(v[k]).sum()) + 70 * e**2
            )
        for r in (np.nan, np.inf, h.R * 2.0**-b, -(h.R + 1) * 2.0**-b):
            try:
                h.integer(np.array([r]), b)
            except ValueError:
                continue
            raise AssertionError("range")
    for i in range(6):
        a = [h.CAP] * 5 + [h.B]
        a[i] = 2**64 - 1
        assert h.oracle(a) == 0


def check(obj):
    oracle()
    stress = json.loads(Path("pilot_dot_stress.json").read_text())
    assert stress["object"] == h.OBJECT and stress["raw"] == 16422 and stress["rejects"] == 26
    assert stress["maximum"] == 70 * h.R**2 and stress["bad_positions"] == 70
    times = np.array(stress["time"])
    assert times.shape == (2, 15) and (times > 0).all()
    print("C, HIA milliseconds", np.median(times, 1) * 1e3)
    if obj:
        actual = h.stress(h.link(obj))
        for k, v in stress.items():
            if k != "time":
                assert v == actual[k]
    all_rows = []
    for split in ("fold", "official"):
        rows = []
        for i, ref in enumerate(prior(split)):
            doc = json.loads(Path(f"pilot_dot_{split}_{i}.json").read_text())
            assert doc["object"] == h.OBJECT and (doc["split"], doc["index"]) == (split, i)
            assert tuple(doc["models"]) == h.p.ARMS
            for key, v in doc["models"].items():
                assert v["max_weight"] < 16
                for a, b in zip(v["rows"], ref["models"][key]["panels"], strict=True):
                    assert all(a[tag] == b[tag] for tag in ("person", "seed", "count"))
                    assert a["right"] == b["results"]["32"]["location"]["right"]
                    assert a["max_input"] < 16 and tuple(map(int, a["levels"])) == h.BITS
                    for d in a["levels"].values():
                        assert 0 <= d["product"] <= d["bound"] + 1e-12
                        assert 0 <= d["changed"] <= 24 and d["bias"] >= 0
                        assert d["edit"] > 0 and 0 <= d["raw"] <= 70 * h.R**2
                        assert d["right"] == a["right"] + d["fixed"] - d["broken"]
                        assert 0 <= d["fixed"] + d["broken"] <= d["changes"] <= a["count"]
                    rows.append(a)
        assert len(rows) == 240
        print(split, sum(v["count"] for v in rows))
        all_rows.extend(rows)
    for b in h.BITS:
        cols = [v["levels"][str(b)] for v in all_rows]
        print(
            b,
            [sum(r[k] for r in cols) for k in ("changes", "fixed", "broken", "changed")],
            [max(r[k] for r in cols) for k in ("product", "bound", "bias")],
            np.median([r["edit"] for r in cols]) * 1e6,
        )
        if b == 22:
            assert not any(r["changes"] for r in cols)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--object", type=Path)
    check(p.parse_args().object)
