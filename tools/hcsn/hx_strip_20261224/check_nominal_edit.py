"""Readout equivalence and across-speaker penalty diagnostics."""

import json
from pathlib import Path
import numpy as np
import torch
import nominal_edit as ne
from check_nominal_audio import data, by_person, evaluate


def oracle():
    torch.manual_seed(37)
    t = torch.randn(300, 27)
    y = torch.arange(300) % 20
    s = torch.arange(300) // 100
    bundle = ne.groups(y, s)
    info = ne.moments(t, bundle)
    shift = info[-1]
    z = (t.double() - info[1]) / info[0]
    for i in range(3):
        for k in range(20):
            mask = (s == i) & (y == k)
            difference = z[mask].mean(0) - z[y == k].mean(0)
            assert torch.allclose(shift[i * 20 + k], difference * (mask.double().mean().sqrt()))
    items = ne.solve_grid(info, ne.LEVELS)
    assert all(v[2]["energy"] > 0 for v in items.values())
    w = torch.randn(20, 192, dtype=torch.double)
    c = torch.tril(torch.randn(8, 8, dtype=torch.double))
    x = torch.randn(3, 8, 24, dtype=torch.double)
    lhs = (c @ x).flatten(1) @ w.T
    rhs = x.flatten(1) @ ne.project_weight(w, c).T
    assert abs(lhs - rhs).max() < 1e-10


def reports(split):
    return [json.loads(Path(f"nominal_edit_{split}_{i}.json").read_text()) for i in range(5)]


def checked(r, src):
    assert r["right"] == sum(r["speaker"]) and len(r["speaker"]) == 12
    assert all(0 <= c <= v for c, v in zip(r["speaker"], src["counts"]))
    assert np.isfinite(r["loss"]) and r["loss"] >= 0
    if "energy" in r:
        assert r["woodbury_error"] < 1e-7 and min(r[k] for k in ("solve", "cache", "woodbury")) > 0


def validate(split):
    docs = reports(split)
    source = data(split)
    for i, (v, src) in enumerate(zip(docs, source)):
        assert (v["index"], v["split"]) == (i, split)
        assert set(v["rows"]) == set(ne.MODELS)
        for k, r in v["rows"].items():
            checked(r["original"], src)
            assert r["original"]["pred"] == src["runs"][k]["pred"]
            assert list(map(float, r["levels"])) == list(ne.LEVELS)
            assert np.all(np.diff([a["energy"] for a in r["levels"].values()]) <= 1e-6)
            for a in r["levels"].values():
                checked(a, src)
            if k.startswith("both"):
                assert r["levels"]["0.0"]["pred"] == r["original"]["pred"]
            if k.endswith("undo50"):
                v0 = r["ablations"]
                assert 0 < v0["changed"] <= 7 * 24 * 20 and v0["norm"] > 0
                z = v0["items"]
                for name in ne.ABLATIONS:
                    checked(z[name], src)
                assert z["fold"]["error"] < 5e-4
                assert z["keep"]["pred"] == z["fold"]["pred"] == r["original"]["pred"]
                assert z["first"]["pred"] == z["early"]["pred"]
        assert len(v["hidden"]) == 7
        for m in v["hidden"].values():
            for a in m["levels"].values():
                checked(a, src)
        assert (
            v["hidden"]["both_0.0"]["levels"]["0.0"]["pred"] == src["runs"]["both_undo50"]["pred"]
        )

    def group(fn):
        return [{**row, "runs": {"x": fn(v)}} for row, v in zip(source, docs)]

    def values(fn):
        d = group(fn)
        hits = sum(sum(u["runs"]["x"]["speaker"][4:6]) for u in d)
        return [
            evaluate(d, "x"),
            by_person(d, "x").mean(),
            (hits / 92 if split == "official" else 0),
        ]

    for key in ne.MODELS:
        for l in ne.LEVELS:
            print(split, key, l, np.round(values(lambda v: v["rows"][key]["levels"][str(l)]), 4))
        if key.endswith("undo50"):
            for edit in ne.ABLATIONS:
                print(
                    split,
                    key,
                    edit,
                    np.round(values(lambda v: v["rows"][key]["ablations"]["items"][edit]), 4),
                )
            stats = [v["rows"][key]["ablations"] for v in docs]
            print(
                split,
                key,
                "change",
                min(t["changed"] for t in stats),
                max(t["changed"] for t in stats),
                np.median([t["norm"] for t in stats]),
                np.median([t["edit"] for t in stats]),
            )
    for k in docs[0]["hidden"]:
        for l in docs[0]["hidden"][k]["levels"]:
            print(split, k, l, np.round(values(lambda v: v["hidden"][k]["levels"][l]), 4))
    if split == "fold":
        for name in ne.MODELS:
            a = group(lambda v: v["rows"][name]["levels"]["1.0"])
            b = group(lambda v: v["rows"][name]["original"])
            z = np.array([(by_person([x], "x") - by_person([y], "x")).mean() for x, y in zip(a, b)])
            idx = np.indices((5,) * 5).reshape(5, -1)
            print(
                name,
                "diff",
                np.round([z.mean(), *np.quantile(z[idx].mean(0), [0.025, 0.975]), *z], 5),
            )


if __name__ == "__main__":
    oracle()
    for s in ("official", "fold"):
        validate(s)
