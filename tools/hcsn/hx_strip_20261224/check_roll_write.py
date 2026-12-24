"""Validate per-example paired decisions and all deployed teacher matrices."""

import json
from pathlib import Path

import numpy as np

from check_roll_har import SEEDS, KEY

MODES = "double single half fixed16 fixed12 fixed8 gaps sub4 start start16 start12 start8".split()


def verify():
    truth = json.loads(Path("roll_subjects.json").read_text())["truth"]
    book = {}
    for seed in SEEDS:
        teacher = json.loads(Path(f"roll_teacher_{seed}.json").read_text())
        trial = json.loads(Path(f"roll_har_{seed}.json").read_text())["arms"]["roll"]
        assert teacher["seed"] == seed and teacher["epoch"] == trial["chosen"]
        ps = teacher["params"]
        assert len(ps) == 6 and sum(np.size(v) for v in ps.values()) == 1158
        for key, n, m in (("embed", 6, 16), ("out", 16, 16), ("head", 128, 6)):
            for suffix, shape in [("weight", (m, n)), ("bias", (m,))]:
                t = np.asarray(ps[key + "." + suffix])
                assert (
                    t.shape == shape and np.isfinite(t).all() and (t == t.astype(np.float32)).all()
                )
        report = json.loads(Path(f"roll_write_{seed}.json").read_text())
        assert report["rows"] == 512 and report["seed"] == seed and report["source"] == KEY
        rec = report["observations"]
        assert len(rec) == 24
        for mode in MODES:
            for method in ("plain", "weighted"):
                k = mode + "_" + method
                row = rec[k]
                n = 1 if mode.startswith("start") else {"gaps": 104, "sub4": 32}.get(mode, 128)
                used = 128 if method == "plain" else 74 if mode == "gaps" else 1 if n < 100 else 128
                assert row["frames"] == n and row["used"] == used and row["cpu"] > 0
                assert np.isfinite(row["condition"]).all() and min(row["condition"]) >= 1
                errors = np.asarray(row["parameter_error"])
                assert errors.shape == (3, 2) and np.isfinite(errors).all() and errors.min() >= 0
                if mode == "double" and method == "weighted":
                    assert max(errors[:, 1]) < 1e-9
                for task in ["scores", "labels"]:
                    pred = row[task]
                    y = pred["guesses"]
                    assert len(y) == len(truth) == 2947 and set(y) <= set("012345")
                    assert pred["right"] == sum(t == p for t, p in zip(truth, y))
                    assert pred["flips"] == sum(t != p for t, p in zip(trial["guesses"], y))
                if mode == "sub4" and method == "weighted":
                    assert row["scores"] == rec["start_weighted"]["scores"]
                book.setdefault(k, []).append(row)
    print(
        "observations, frames used, flips, score/label accuracies, max relative errors, median CPU, projections"
    )
    for k, rows in book.items():
        worst = np.max([item["parameter_error"] for item in rows], axis=0)[:, 1]
        acc = [
            100 * sum(item[tag]["right"] for item in rows) / 14735 for tag in ("scores", "labels")
        ]
        diff = sum(item["scores"]["flips"] for item in rows)
        print(
            k,
            rows[0]["used"],
            diff,
            *(round(a, 4) for a in acc),
            *(f"{w:.6g}" for w in worst),
            round(np.median([item["cpu"] for item in rows]), 4),
            np.sum([item["clipped"] for item in rows], axis=0),
        )
    return book


if __name__ == "__main__":
    verify()
