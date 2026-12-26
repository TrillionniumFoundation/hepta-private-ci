"""Post-study price bounds on fixed fitted and finite empirical markets."""

import argparse
import json
import os
from pathlib import Path

from select_rule import CORPORA, save, sha

from encoder import PRICE, SCALE, WIDTHS, all_kinds
from market import arrays, counts, curves, judge, market, smooth


def compare(data, tau):
    p, s = counts(data)
    scores = curves(p, s, tau)
    ps, q = smooth(p, s, tau)
    cases = []
    selected = []
    zero = []
    for b, x in enumerate(scores):
        plans, solved = all_kinds(x, PRICE)
        stop, full, _ = solved
        base = max(stop[0], full[0][0])
        threshold = max((full[j][0] - base) / (j * SCALE) for j in (1, 2, 3))
        if (threshold > PRICE) != (plans["flex"][1].width > 0):
            raise ArithmeticError("inconsistent price bound")
        choice = plans["flex"][1]
        selected.append(choice)
        zero.append(plans[0][1])
        values = q[b] - q[b] ** 2
        denom = ps[b].sum()
        exact = ps[b] @ values.max(1) / denom
        current = float((ps[b] @ values).max() / denom)
        if abs(current - base / SCALE) > 4 / SCALE + 5e-15:
            raise ArithmeticError("bad committed solution")
        if exact - current + 8 / SCALE + 1e-14 < max(threshold, 0):
            raise ArithmeticError(
                "even perfect state resolution worth less than measured"
            )
        cases.append(
            {
                "root": b,
                "mass": float(denom),
                "zero": base / SCALE,
                "raw_best_by_width": [full[i][0] / SCALE for i in WIDTHS],
                "critical_price": threshold,
                "width": choice.width,
                "perfect_state_free_stop_gain": max(0.0, float(exact - current)),
                "gain_at_price": (plans["flex"][0] - base) / SCALE,
            }
        )
    time_zero = sum(a["gain_at_price"] * a["mass"] for a in cases)
    actual = judge(data, selected)["J"] - judge(data, zero)["J"]
    if tau == 0 and abs(time_zero - actual) > 8 / SCALE + 1e-14:
        raise ArithmeticError("evaluation mismatch")
    return {
        "tau": tau,
        "roots": cases,
        "gain": time_zero,
        "max_threshold": max(r["critical_price"] for r in cases),
        "max_rounding_error_gain": 8 / SCALE,
    }


def prepare(folder, name, lock, result):
    tr, final = (
        market(arrays(folder, name, stage), lock["cut"]) for stage in ("train", "final")
    )
    for path, expected in {**lock["input"], **result["panels"]}.items():
        if sha(folder / path) != expected:
            raise ValueError("panel mismatch")
    used = result["selected"]["flex"]["tau"]
    report = {
        "fitted": compare(tr, used),
        "train_raw": compare(tr, 0),
        "final_hindsight": compare(final, 0),
    }
    for key in ("fitted", "final_hindsight"):
        z = report[key]
        print(
            name, key, z["gain"], z["max_threshold"], [i["width"] for i in z["roots"]]
        )
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    os.umask(0o077)
    lock = json.loads(Path("validation_v1.json").read_text())
    study = json.loads(Path("study_v1.json").read_text())
    save(
        a.output,
        {name: prepare(a.folder, name, lock[name], study[name]) for name in CORPORA},
    )
