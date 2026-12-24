"""Recompute budget and hybrid comparisons, including the superseded temperature trial."""

from math import log

import numpy as np
import torch

from check_roll_spatial import read, correct, SEEDS
from roll_extend import slope


def tests():
    s = torch.tensor([[1.0, 0.0]] * 4, dtype=torch.double)
    labels = torch.tensor([0, 0, 0, 1])
    a = slope(s, labels)
    b = slope(s + torch.tensor([[32.0], [-4.0], [250.0], [-1024.0]]), labels)
    assert a == b and a["status"] == "finite" and abs(a["t"] - log(3)) < 1e-12
    assert slope(s, 1 - labels)["status"] == "uniform"
    assert slope(s * 100, labels * 0)["status"] == "identity"
    assert slope(s * 0, labels)["ties"] == 4
    assert slope(1 - s, labels * 0)["t"] == 0


def calibration(s):
    assert 0 <= s["errors"] + s["ties"] <= s["n"] and 0 <= s["after"] <= s["before"] + 1e-13
    assert np.isfinite(list(v for k, v in s.items() if k != "status")).all()
    if s["status"] == "identity":
        assert s["t"] == 1 and s["errors"] == 0 and s["max_rival"] <= 0
    elif s["status"] == "uniform":
        assert s["t"] == 0 and s["derivative"] >= 0
    else:
        assert s["status"] == "finite" and s["t"] > 0 and s["errors"] > 0
        assert abs(s["derivative"]) < 1e-8


def metrics(r, y, g):
    assert len(bytes.fromhex(r["sha"])) == 32
    assert 0 <= r["nll"] < np.inf and 0 <= r["brier"] <= 2.0001
    hit = correct(r, y)
    return [
        hit.sum(),
        len(y),
        r["nll"] * len(y),
        r["brier"] * len(y),
        *[hit[g == i].mean() for i in np.unique(g)],
    ]


def trial(indices):
    agg = {}
    choices = {}
    events = []
    held = []
    seen = []
    for j in indices:
        k = min(j, 10)
        s = SEEDS[j % 5]
        r = read(f"roll_extend_{j}")
        w = read(f"roll_warm_{j}")
        assert r["seed"] == w["seed"] == s and r["fold"] == w["fold"] == k
        meta = read("roll_subjects") if k == 10 else read(f"roll_cross_{k}")["meta"]
        g = np.asarray(meta["person"])
        y = np.array(list(meta["truth"]))
        n = meta.get("sizes", [6362, 990, 2947])[1]
        base = {z["key"]: z for z in read(f"roll_paired_{k}")["rows"] if z["seed"] == s}
        bp = r["runs"]["bp"]
        legacy = r["runs"]["write"]
        fresh = w["new"]
        post = w["post"]
        assert bp["seed"] == legacy["seed"] == fresh["seed"] == s
        assert [t[1] for t in bp["history"][:10]] == [q[0] for q in base["bp_roll"]["history"]]
        assert legacy["results"]["direct"] == fresh["results"]["direct"]
        for model, old in (
            (bp["results"]["bp10"], base["bp_roll"]),
            (fresh["results"]["direct"], base["write_roll"]),
        ):
            assert (model["sha"], model["guesses"]) == (old["sha"], old["guesses"])
        for name, d in (("bp", bp), ("legacy", legacy), ("fresh", fresh)):
            ids, ok, costs = map(np.array, zip(*d["history"]))
            assert (ids == np.arange(1, 41) if d is bp else ids == np.arange(-1, 11)).all()
            assert min(costs) > 0 and np.isfinite(costs).all() and min(np.diff(costs)) > 0
            assert min(ok) >= 0 and max(ok) <= n
            for tag, item in d["results"].items():
                if name == "legacy" and tag == "direct":
                    continue
                if tag in ("temperature", "direct"):
                    assert item["choice"] == int(tag == "temperature") - 1
                else:
                    end = int(tag[2:]) if d is bp else 12
                    assert item["choice"] == ids[ok[:end].argmax()]
                key = ("old_" if name == "legacy" else "") + tag
                agg.setdefault(key, []).append(metrics(item, y, g))
                choices.setdefault(key, []).append(item["choice"])
        for f in (*fresh["calibration"], *post["local"], post["joint"]):
            calibration(f)
        events.append([q["errors"] for q in fresh["calibration"]])
        held.append(post["joint"]["t"])
        seen.append(legacy["calibration"][0][0])
        assert (
            post["joint"]["n"] == n and post["results"]["joint"]["sha"] == base["write_roll"]["sha"]
        )
        if post["joint"]["t"] > 0:
            assert post["results"]["joint"]["guesses"] == base["write_roll"]["guesses"]
        for name, x in post["results"].items():
            agg.setdefault(name, []).append(metrics(x, y, g))
    for key, p in agg.items():
        a = np.array(p)
        m = a[:, :4].sum(0)
        d = a[:, 4:] - np.array(agg["direct"])[:, 4:]
        print(
            key,
            np.round([100 * m[0] / m[1], 100 * a[:, 4:].mean(), m[2] / m[1], m[3] / m[1]], 6),
            "wins/draws",
            int((d > 0).sum()),
            int((d == 0).sum()),
            "chosen",
            choices.get(key, []),
        )
    print(
        "no errors by head",
        (np.asarray(events) == 0).sum(0),
        "legacy root",
        np.round(seen, 3),
        "joint",
        np.round(held, 3),
    )


if __name__ == "__main__":
    tests()
    print("Official windows, subjects, NLL, Brier")
    trial(range(10, 15))
    print("Rotation")
    trial(range(10))
