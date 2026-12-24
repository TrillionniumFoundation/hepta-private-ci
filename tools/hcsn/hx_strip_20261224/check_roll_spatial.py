"""Validate deployment matrices and recompute participant- and window-weighted results."""

import json
from pathlib import Path
import numpy as np

from check_roll_har import SEEDS, KEY


def read(name):
    return json.loads(Path(name + ".json").read_text())


def correct(row, truth):
    z = np.array(list(row["guesses"]))
    assert len(z) == len(truth) and set(z) <= set("012345")
    assert row["right"] == int((z == truth).sum())
    return z == truth


def costs(history, n):
    scores, seconds = map(np.asarray, zip(*history))
    assert min(seconds) > 0 and (np.diff(seconds) > 0).all()
    assert scores.max() <= n and scores.min() >= 0
    return [next((s for v, s in history if v * 100 >= gate * n), np.nan) for gate in (87, 90)]


def accuracy(rows, labels, group):
    ok = np.stack([correct(r, labels) for r in rows])
    return np.round(
        100 * np.array([ok.mean(), np.mean([ok[:, group == i].mean() for i in np.unique(group)])]),
        4,
    )


def review():
    meta = read("roll_subjects")
    labels = np.array(list(meta["truth"]))
    g = np.array(meta["person"])
    stats = read("roll_transform")
    assert (
        stats["sha"] == KEY and len(stats["mean"]) == len(stats["sd"]) == 6 and min(stats["sd"]) > 0
    )
    blocks = {}
    for arm in ("roll", "noqueue", "linearized", "call", "put", "lif", "tanh", "ssm", "raw"):
        layouts = [(0, "log"), (0, "sd")] if arm == "raw" else [(1, "log"), (2, "log"), (2, "sd")]
        for depth, metric in layouts:
            tag = f"{arm}_{depth}_{metric}"
            r = read(f"roll_spatial_{tag}")
            assert (r["arm"], r["depth"], r["metric"]) == (arm, depth, metric)
            assert r["source"] == KEY and r["seconds"] > 0
            assert r["selected"] == max(r["selection"]) and len(r["selection"]) == 6
            assert max(r["residual"]) < 1e-9
            assert (1e-5, 0.0001, 0.001, 0.01, 0.1, 1.0)[int(np.argmax(r["selection"]))] == r[
                "ridge"
            ]
            p = r["params"]
            assert sum(np.size(z) for z in p.values()) == (294 if arm == "raw" else 1158)
            assert all(np.isfinite(z).all() for z in p.values())
            if depth == 1:
                assert np.array_equal(p["out.weight"], np.eye(16)) and not any(p["out.bias"])
            print(
                tag,
                round(r["validation"] / 9.9, 3),
                accuracy([r], labels, g),
                round(r["seconds"], 4),
                f"{max(r['residual']):.3g}",
            )
            blocks[tag] = r
    runs = {}
    for seed in SEEDS:
        r = read(f"roll_log_{seed}")
        assert r["seed"] == seed and r["source"] == KEY
        assert set(r["arms"]) == {"roll", "tanh", "lif", "transformer"}
        for arm, v in r["arms"].items():
            assert v["weights"] == (1182 if arm == "transformer" else 1158)
            assert (
                len(v["history"]) == 10
                and v["chosen"] == int(np.argmax([i[0] for i in v["history"]])) + 1
            )
            costs(v["history"], 990)
        runs[seed] = r["arms"]
    for arm in runs[SEEDS[0]]:
        rows = [runs[s][arm] for s in SEEDS]
        print(
            arm,
            "BP",
            accuracy(rows, labels, g),
            "fixed",
            accuracy([r["direct"] for r in rows], labels, g),
            "BP gates",
            np.isfinite([costs(r["history"], 990) for r in rows]).sum(0),
        )
    data = read("roll_serial")
    assert data["source"] == KEY and len(data["rows"]) == 10
    series = {}
    for k, run in enumerate(data["rows"]):
        seed = SEEDS[k // 2]
        expected = ("bp", "write")[(k + k // 2) % 2]
        assert run["seed"] == seed and run["kind"] == expected
        v = runs[seed]["roll"] if expected == "bp" else blocks["roll_1_log"]
        assert run["right"] == v["right"]
        expected_scores = [i[0] for i in v["history"]] if expected == "bp" else [v["validation"]]
        assert [i[0] for i in run["cost"]] == expected_scores
        series.setdefault(expected, []).append(
            costs(run["cost"], 990) + [run["cost"][-1][1], run["query"]]
        )
    b, w = map(np.array, [series["bp"], series["write"]])
    assert np.isfinite(b).all() and np.isfinite(w).all()
    print("T87 T90 full test", np.median(b, 0), np.median(w, 0), "paired", np.median(b / w, 0))


if __name__ == "__main__":
    review()
