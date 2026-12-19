"""Exploratory analysis of E1, declared in docs/exploratory-addendum-1.md; NOT part of the registered plan.

    python src/analyze_explore.py      # out/full/ conditions 1-3 and E1 -> stdout and out/analysis_explore.json

Conditions: 1 = think35__base (T 0.6), 2 = think35__edited (T 0.6), 3 = nothink35__base, E1 = think35t10__base (T 1.0).
Uses the registered analysis's own functions (paired t, 5-point margin, four readings, bootstrap intervals), but every
result here is exploratory: no hypothesis, no confirmatory reading, reported as estimates with intervals.

  X1  E1 - condition 2   does the card's thinking temperature alone get the unedited model to the edited model?
  X2  E1 - condition 1   the effect of temperature 1.0 against 0.6 on the unedited model
  X3  E1 - condition 3   thinking on at temperature 1.0 against thinking off
  plus the share of the edit's thinking-on gain that temperature recovers, (E1 - c1) / (c2 - c1), and E1's
  diagnostics (share cut at the cap, mean tokens, accuracy at 4,096 / 8,192 / 16,384 tokens).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
from analyze import load, paired, recovery  # noqa: E402

CONDS = {"c1": "think35__base", "c2": "think35__edited", "c3": "nothink35__base", "E1": "think35t10__base"}


def main():
    scores, diag, order = {}, {}, None
    for k, cond in CONDS.items():
        ids, score, d = load(os.path.join(ROOT, "out", "full", f"{cond}.jsonl"))
        if order is None:
            order = ids
        elif ids != order:
            raise SystemExit(f"{cond}: problem set differs")
        scores[k], diag[k] = score, d
    res = {"status": "EXPLORATORY, declared in docs/exploratory-addendum-1.md; not part of osf.io/w4g7u",
           "X1_E1_minus_c2": paired(scores["E1"], scores["c2"]),
           "X2_E1_minus_c1": paired(scores["E1"], scores["c1"]),
           "X3_E1_minus_c3": paired(scores["E1"], scores["c3"]),
           "temperature_recovery_share": recovery(scores["c1"], scores["c2"], scores["E1"]),
           "accuracy": {k: sum(v) / len(v) for k, v in scores.items()},
           "diagnostics_E1": diag["E1"]}
    json.dump(res, open(os.path.join(ROOT, "out", "analysis_explore.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
