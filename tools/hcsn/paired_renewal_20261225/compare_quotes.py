"""Recompute HAR matched comparisons from the archived runs and precision replays."""

import json
from pathlib import Path

import numpy as np

from summarize import har, intervals


def data(name):
    return json.loads(Path(__file__).with_name(name + ".json").read_bytes())


def compare():
    original = [r for r in data("har_cpu")["records"] if r["arm"] == "hx_bp"]
    fixed = data("repriced")
    learned = data("gains")
    all_rows = original + fixed["records"] + learned["records"]
    if len(all_rows) != 25 or len(original) != 5:
        raise ValueError("incomplete runs")
    summary = har(all_rows, False)["scores"]
    actors = {}
    for arm, scores in summary.items():
        sel = [r for r in all_rows if r["arm"] == arm]
        actors[arm] = np.mean(
            [[n / t for _, (n, t) in sorted(r["subjects"].items())] for r in sel], 0
        )
        scores["params"] = sel[0]["parameters"]
        if arm == "hx_bp":
            continue
        for r in sel:
            n = int(round(r["test"] * 2947))
            info = r["precise"]
            if (
                abs(n - info["correct"]) > info["changed"]
                or info["max_logit_error"] > 1e-4
            ):
                raise ValueError("invalid precision replay")
        scores["changed"] = sum(r["precise"]["changed"] for r in sel)
        scores["max_logit_error"] = max(r["precise"]["max_logit_error"] for r in sel)
        if "gain" in sel[0]:
            v = np.array([r["gain"] for r in sel])
            if v.shape != (5, 2, 24) or not np.all(np.abs(v) <= 1):
                raise ValueError("gain")
            scores.update(
                positive_per_layer=(v > 0).sum((0, 2)).tolist(),
                mean_gain=v.mean((0, 2)).tolist(),
                mean_abs=np.abs(v).mean((0, 2)).tolist(),
            )
    pairs = {
        k: {arm: intervals(actors[k], s) for arm, s in actors.items() if k != arm}
        for k in ["signed_bp", "feedback_bp", "shift_bp"]
    }
    for k in ["hx_bp", "output_bp"]:
        if pairs["feedback_bp"][k] != fixed["feedback_minus"][k]:
            raise ValueError("different subject comparison")
    return dict(scores=summary, paired=pairs)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2, allow_nan=False, sort_keys=True))
