"""Pair the gate, write amplitude and override on identical prompts and real model predictions."""

from pathlib import Path
from statistics import mean
import json, sys
import numpy as np
from soft_record import read_all
from relation_results import read, decode


def score(top, gap, kl, base, target):
    hit = top == target[:, None]
    same = top == base
    assert hit.shape[1] == 16
    ok = hit[:, :3].all(1) & same[:, 3:].all(1)
    return [
        int(hit[:, 0].sum()),
        int(hit[:, 1:3].sum()),
        int(same[:, 3:13].sum()),
        int(same[:, 13:].sum()),
        int(ok.sum()),
        float(kl[:, 13:].mean(dtype=np.float64)),
        float(kl[:, 3:13].mean(dtype=np.float64)),
        float(gap[:, 1:3].mean(dtype=np.float64)),
    ], ok


def run(path):
    d, h, timing = read_all(path)
    large = d["top"]
    gap = d["gap"]
    kl = d["kl"]
    rates = d["rate"]
    base = d["original"]
    assert large.shape == (192, 3, 42, 5, 16) and rates.shape == (192, 42, 5, 16)
    assert (kl >= -1e-9).all() and np.isfinite(kl).all() and np.isfinite(gap).all()
    assert (rates >= 0).all() and (rates <= 1).all()
    ids = read("relation_ids.json")
    physical = read("relation_physical.json")["rows"]
    assert np.array_equal(base, np.array([v["original"] for v in physical]))
    target = np.array([v[2] for v in ids["dev"] + ids["test"]])
    assert ((gap > 0) == (large == target[:, None, None, None, None])).all()
    assert (d["report"][:, 2] >= -1e-9).all() and (d["report"][:, 3:] >= 0.25).all()
    assert ((d["amplitude"] >= 0) & (d["amplitude"] <= 1)).all()
    assert h["actions"] == ["full", "first", "override"]
    assert h["gates"] == ["binary", "pair", "sigmoid", "margin", "softmax"]
    assert len(set(h["models"])) == 42
    ref = read("learned_routes.json")
    saved = {}
    for m, key in enumerate(h["models"]):
        mode, seed, model = key.split("_")
        row = ref[mode]["arms"][seed + "_" + model]
        hard = np.array(decode(row["triggers"]))
        assert np.array_equal(hard, rates[:, m, 0])
        assert (
            np.array_equal(rates[:, m, 1] > 0.5, hard)
            and np.array_equal(rates[:, m, 2] > 0.5, hard)
            and np.array_equal(rates[:, m, 3] > 0.5, hard)
        )
        expected = np.where(hard, target[:, None], base)
        assert (large[:, :, m, 0] == expected[:, None, :]).all()
        for a, act in enumerate(h["actions"]):
            for b, gate in enumerate(h["gates"]):
                arms = large[:, a, m, b], gap[:, a, m, b], kl[:, a, m, b], base, target
                paired = large[:, a, m, 0]
                record = []
                for sl, k in ((slice(0, 64), "dev"), (slice(64, None), "test")):
                    stats, ok = score(*(z[sl] for z in arms))
                    if b == 0:
                        assert stats[:5] == [
                            row[k][field]
                            for field in ("main", "para", "near", "other", "both")
                        ]
                    else:
                        assert stats[0] == row[k]["n"]
                    ref_ok = (paired[sl, :3] == target[sl, None]).all(1) & (
                        paired[sl, 3:] == base[sl, 3:]
                    ).all(1)
                    record.append(
                        stats + [int((ok & ~ref_ok).sum()), int((ref_ok & ~ok).sum())]
                    )
                saved.setdefault(mode, {}).setdefault(model, {}).setdefault(
                    act + "_" + gate, []
                ).append((int(seed), record))
    paired = {}
    for mode, d0 in saved.items():
        results = {}
        for model, arms in d0.items():
            part = {}
            for key, rows in arms.items():
                ordered = [x for i, x in sorted(rows)]
                assert len(ordered) == 3
                averages = [
                    round(mean(c), 8)
                    for c in zip(*(item[1] for item in ordered), strict=True)
                ]
                part[key] = [
                    averages,
                    [x[1][4] for x in ordered],
                    [x[0][4] for x in ordered],
                ]
            results[model] = part
        paired[mode] = results
    return dict(
        labels=["test_means", "test_strict_seeds", "dev_strict_seeds"],
        fields=[
            "main",
            "para",
            "near",
            "other",
            "strict",
            "kl_other",
            "kl_near",
            "mean_margin_para",
            "strict_gain_vs_hard",
            "strict_loss_vs_hard",
        ],
        clock=timing,
        replays=int(d["report"][:, 0].sum()),
        margin_min=d["report"][:, 3:].min(0).tolist(),
        coefficient=float(d["amplitude"].mean()),
        queries=int(large.size),
        decisions=paired,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1] if len(sys.argv) > 1 else ".")),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
