"""Post hoc analyses requested in review (2026-11-07). NOT part of the registered plan; descriptive only.

    python src/posthoc.py      # out/full/ -> stdout and out/posthoc.json

  1. Mode-by-edit interaction: per problem, (c2 - c1) - (c4 - c3), with a paired 95% t interval and bootstrap.
  2. Margin sensitivity: the primary (c2 - c3) and secondary (c4 - c3) readings at margins 2.5, 5, 7.5 and 10 points.
  3. Completion: per condition, the share of answers finished, accuracy among finished and among cut-off answers.
  4. Cut-off answers: a crude repetition check on the last 8,000 characters (zlib compression ratio, and the count
     of the most frequent line of 20+ characters), to separate repetitive from apparently progressing generations.
  5. Generation length: mean tokens per answer and the ratio between configurations.
"""
import json
import os
import sys
import zlib
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
from analyze import N_PROBLEMS, N_SAMPLES, boot, paired, t_ppf  # noqa: E402
from grade import correct  # noqa: E402

CONDS = {"c1": "think35__base", "c2": "think35__edited", "c3": "nothink35__base", "c4": "nothink35__edited",
         "E1": "think35t10__base"}
TAIL = 8000


def rows(cond):
    return [json.loads(line) for line in open(os.path.join(ROOT, "out", "full", f"{cond}.jsonl"))]


def repetition(text):
    tail = text[-TAIL:]
    ratio = len(zlib.compress(tail.encode())) / max(1, len(tail.encode()))
    lines = [ln.strip() for ln in tail.splitlines() if len(ln.strip()) >= 20]
    top = Counter(lines).most_common(1)[0][1] if lines else 0
    return ratio, top


def main():
    graded, per_problem, out = {}, {}, {}
    for k, cond in CONDS.items():
        R = rows(cond)
        for r in R:
            r["ok"] = bool(correct(r["text"], r["answer"]))
        graded[k] = R
        by = {}
        for r in R:
            by.setdefault(r["id"], []).append(r["ok"])
        assert len(by) == N_PROBLEMS and all(len(v) == N_SAMPLES for v in by.values())
        per_problem[k] = {i: float(np.mean(v)) for i, v in by.items()}
    ids = sorted(per_problem["c1"])
    v = {k: np.array([per_problem[k][i] for i in ids]) for k in per_problem}

    # 1. interaction
    d = (v["c2"] - v["c1"]) - (v["c4"] - v["c3"])
    n = len(d); m = float(d.mean()); se = float(d.std(ddof=1) / np.sqrt(n)); q = t_ppf(0.975, n - 1)
    out["interaction"] = {"estimate": m, "ci95_t": [m - q * se, m + q * se],
                          "ci95_boot": boot(lambda idx: d[idx].mean(), n),
                          "edit_effect_thinking_on": float((v["c2"] - v["c1"]).mean()),
                          "edit_effect_thinking_off": float((v["c4"] - v["c3"]).mean()),
                          "mode_effect_unedited": float((v["c3"] - v["c1"]).mean())}

    # 2. margin sensitivity
    out["margin_sensitivity"] = {}
    for mg in (0.025, 0.05, 0.075, 0.10):
        p1, p2 = paired(v["c2"], v["c3"], m=mg), paired(v["c4"], v["c3"], m=mg)
        out["margin_sensitivity"][f"{mg * 100:g}"] = {"primary": p1["reading"], "secondary": p2["reading"]}
    out["margin_sensitivity"]["primary_ci90"] = paired(v["c2"], v["c3"])["ci90_t"]
    out["margin_sensitivity"]["secondary_ci90"] = paired(v["c4"], v["c3"])["ci90_t"]

    # 3 and 4. completion and repetition
    out["completion"] = {}
    for k, R in graded.items():
        fin = [r for r in R if r["finish_reason"] == "stop"]
        cut = [r for r in R if r["finish_reason"] == "length"]
        rep = [repetition(r["text"]) for r in cut]
        out["completion"][k] = {
            "answers": len(R), "finished_share": len(fin) / len(R),
            "acc_overall": float(np.mean([r["ok"] for r in R])),
            "acc_finished": float(np.mean([r["ok"] for r in fin])) if fin else None,
            "acc_cut": float(np.mean([r["ok"] for r in cut])) if cut else None,
            "cut_compression_ratio_median": float(np.median([x[0] for x in rep])) if rep else None,
            "cut_share_ratio_below_0.15": float(np.mean([x[0] < 0.15 for x in rep])) if rep else None,
            "cut_share_top_line_repeated_10plus": float(np.mean([x[1] >= 10 for x in rep])) if rep else None,
            "mean_tokens": float(np.mean([r["n_tokens"] for r in R]))}
    fin_ratios = [repetition(r["text"])[0] for r in graded["c2"] if r["finish_reason"] == "stop" and len(r["text"]) >= TAIL]
    out["reference_finished_c2_compression_ratio_median"] = float(np.median(fin_ratios)) if fin_ratios else None

    # 5. generation length
    t = {k: out["completion"][k]["mean_tokens"] for k in out["completion"]}
    out["length_ratio_c2_over_c3"] = t["c2"] / t["c3"]
    json.dump(out, open(os.path.join(ROOT, "out", "posthoc.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
