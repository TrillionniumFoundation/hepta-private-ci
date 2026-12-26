"""Fixed-purchase study. No human-level independence claimed across seeds or disclosures."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
from evidence import ce, cluster, exact_changes

from blend_rule import SEEDS, SPECS, execute, rewards, sample_weights, static, train
from curves import EDITS, FULL, GRID, MENU
from select_rule import BASE, CORPORA, datasets, disjoint, law_sha, program, save, sha

PRIMARY = "risk_f_grid"
COMPARE = (
    "risk_r_grid",
    "risk_f_corners",
    "static_grid",
    "full",
    "prior",
    "initial",
    "quadratic_f_grid",
)


def verify_previous(corpus, metrics):
    if corpus == "crema":
        old = json.loads((BASE.parent / "external/final_v1.json").read_text())[
            "models"
        ]["supervised"]["ce"]
        expected = old["initial"], old["feedback"]
    else:
        old = json.loads(
            (BASE.parent / "content/shared/portfolio_v1.json").read_text()
        )["diagnostic"]["supervised"]["6"]
        expected = old["initial"]["ce"], old["feedback"]["ce"]
    np.testing.assert_allclose(
        [metrics["initial"]["ce"], metrics["prior"]["ce"]], expected, rtol=0, atol=1e-14
    )


def assess(data, lab, actions):
    actor = np.concatenate([a["actor"] for a in data])
    used = np.concatenate([a["first"] == 2 for a in data])
    w = sample_weights(actor)
    score = {}
    hist = {}
    for name, paths in actions.items():
        values = np.concatenate(
            [rewards(b, k) for b, k in zip(data, paths, strict=True)]
        )
        score[name] = values
        act = np.concatenate(paths)
        selected = act[used]
        weights = GRID[selected]
        hist[name] = {
            "actions": {
                str(k): int(v)
                for k, v in enumerate(np.bincount(selected, minlength=len(MENU)))
                if v
            },
            "interior": int(np.any((weights > 0) & (weights < 8), axis=1).sum()),
            "paid_keep": int((selected == 0).sum()),
            "mean_fee": float(w @ (used * (4 + EDITS[act])) / 128),
        }
    for key in ("prior", "base"):
        score["initial" if key == "base" else key] = np.concatenate(
            [b[key] for b in data]
        )
    names = list(score)
    table = np.column_stack(list(score.values()))
    m = cluster(table, actor)
    numbers = ce(m)
    for name, value in zip(names, numbers, strict=True):
        hist.setdefault(name, {})["ce"] = float(value)
        hist[name]["to_oracle"] = float(numbers[names.index("oracle")] - value)
    verify_previous(lab, hist)
    plain = [names.index(k) for k in actions]
    if np.any(score["oracle"][:, None] > table[:, plain] + 1e-15):
        raise ValueError("unattainable allocation")
    sample = np.random.default_rng(720731).integers(0, len(m), size=(32768, len(m)))
    draws = np.vstack(
        [ce(m[idx].transpose(1, 0, 2)) for idx in np.array_split(sample, 16)]
    )
    effects = {}
    i = names.index(PRIMARY)
    for name in COMPARE:
        j = names.index(name)
        d = exact_changes(table, actor, i, j)
        effects[name] = {
            "delta": float(numbers[i] - numbers[j]),
            "interval": np.quantile(draws[:, i] - draws[:, j], [0.025, 0.975]).tolist(),
            "wins_ties_losses": [
                sum(v > 0 for v in d),
                sum(v == 0 for v in d),
                sum(v < 0 for v in d),
            ],
        }
    return {
        "actors": len(m),
        "rows": len(table),
        "paid": int(used.sum()),
        "first": np.bincount(
            np.concatenate([s["first"] for s in data]), minlength=3
        ).tolist(),
        "by_rule": hist,
        "primary": PRIMARY,
        "effect": effects,
    }


def run(corpus, folder, sealed):
    for file, digest in sealed["panels"].items():
        if sha(folder / file) != digest:
            raise ValueError("panel changed")
    tr, val, data = [
        datasets(folder, corpus, s) for s in ("train", "validation", "final")
    ]
    disjoint(tr, val, data)
    actions = {
        "static_" + k: [np.full(len(b["actor"]), j) for b in data]
        for k, j in sealed["static"].items()
    }
    actions["full"] = [np.full(len(b["actor"]), FULL) for b in data]
    actions["oracle"] = [static(b).argmin(1) for b in data]
    for spec in SPECS:
        key = "_".join(spec)
        lock = sealed["decisions"][key]
        winner = lock["rows"][lock["index"]]
        chosen = []
        for base, b, digest in zip(tr, data, winner["models"], strict=True):
            rule = train(base, spec, winner["penalty"])
            if law_sha(rule) != digest:
                raise ValueError("different law")
            chosen.append(execute(rule, b))
        actions[key] = chosen
    report = assess(data, corpus, actions)
    report["panels"] = {str(s): sha(folder / f"{corpus}-final-{s}.npz") for s in SEEDS}
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("folder", "seal", "output"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    seal = json.loads(a.seal.read_text())
    if seal["code"] != program() or seal["menu"] != list(map(list, MENU)):
        raise ValueError("locked protocol mismatch")
    result = {c: run(c, a.folder, seal[c]) for c in CORPORA}
    result["seal"] = sha(a.seal)
    save(a.output, result)
