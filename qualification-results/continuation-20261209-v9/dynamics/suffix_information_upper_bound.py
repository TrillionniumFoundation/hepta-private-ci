"""Post hoc upper bounds when an oracle reveals the test suffix before arm selection."""
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time

from fresh_policy_mixture_geometry import ARMS, FIELDS, check, dot, six

ROOT = Path(__file__).resolve().parent
SOURCES = [
    ("FRESH-SUFFIX-RESULT.json", "6c7e8ed0b76a71d187f3fa764707fc632b58b7642911fc51184becfc9bc64e3f"),
    ("BLOCK-FRESH-SUFFIX-RESULT.json", "5dd075cc1eab27442a1a6997d5e9f41e4eaec61ca13cc72b07e564a6eee720d7"),
]

def describe(rows):
    result = check(rows)
    if result["weakly_feasible"]:
        weights = list(map(Fraction, result["witness"]))
        result["all_strict_at_any_mixture"] = all(dot(weights, row["v"]) < 0 for row in rows)
    else:
        result["all_strict_at_any_mixture"] = False
    return result

def assess(name, digest):
    raw = (ROOT / name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    source = json.loads(raw)
    all_rows = []
    for case in source["readback"]["scored"]:
        baseline = six(case["metrics"]["baseline"])
        for label, field_index in zip(FIELDS, range(6), strict=True):
            all_rows.append({"k": case["k"], "model": case["model"], "metric": label,
                             "v": [six(case["metrics"][arm])[field_index] - baseline[field_index] for arm in ARMS]})
    assert len(all_rows) == 72
    panels = {}
    counts = Counter()
    for k in range(6):
        rows = [r for r in all_rows if r["k"] == k]
        deterministic = [arm for j, arm in enumerate(ARMS) if all(row["v"][j] < 0 for row in rows)]
        assert deterministic == [arm for arm in ARMS if source["outcomes_by_suffix"][arm][k]]
        mix = describe(rows)
        per_model = {str(model): describe([r for r in rows if r["model"] == model]) for model in (860201, 860203)}
        panels[str(k)] = {"deterministic":deterministic, "same_mixture_for_both_models":mix,
                          "separately_chosen_mixture_for_each_model":per_model}
        counts["deterministic"] += int(bool(deterministic))
        counts["shared_mixture"] += int(mix["all_strict_at_any_mixture"])
        counts["per_model_mixtures"] += int(all(v["all_strict_at_any_mixture"] for v in per_model.values()))
    return {"original":digest, "global":describe(all_rows), "oracle_counts":counts, "panels":panels}

if __name__ == "__main__":
    started = time.perf_counter_ns()
    result = {"panels":{name: assess(name, sha) for name, sha in SOURCES},
              "meaning":"Each oracle is given the suffix identity and all measured outcomes before choosing an arm. An exact rational mixture is a random choice of a whole policy, evaluated by expected metrics. No new predictions, targets, or experiments. This gives an upper bound for policies that can use only the measured arms at the start of the suffix.",
              "criterion":"Both models strictly improve on all six recorded metrics. The unchanged baseline can carry mass less than one without changing strict signs.",
              "proof":"The exact closed intersection of half-planes with the probability simplex is convex. Its vertex average is strict on every constraint that is strict anywhere in that intersection. An empty intersection has a separating certificate."}
    result["wall_ns"] = time.perf_counter_ns()-started
    with (ROOT/"SUFFIX-ORACLE-BOUNDS.json").open("x") as out:
        json.dump(result, out, sort_keys=True, indent=2)
        out.write("\n")
    print({k:v["oracle_counts"] for k,v in result["panels"].items()})
