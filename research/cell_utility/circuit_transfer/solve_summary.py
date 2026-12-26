"""Summarize the retained five wall-clock rounds, in milliseconds."""
import json
import sys
from statistics import median

from episode_solve import METHODS, TOL


def extract(info, times):
    streams = info["streams"]
    print("updates", sum(s["episodes"] for s in streams.values()))
    print("tests", sum(s["episodes"] * s["scored_per_update"] for s in streams.values()))
    for m in METHODS:
        values = [s["methods"][m] for s in streams.values()]
        print(m, {key: (max if key.startswith("max_") else sum)(v[key] for v in values)
                  for key in values[0]})
    print("removal", {k: max(s["removal"][k] for s in streams.values())
                      for k in ("max_weight_difference", "max_residual", "inverse_error")})
    checks = [c for s in streams.values() for c in s["checkpoints"]]
    print("gradient", max(c["gradient_difference"] for c in checks))
    for m in ("factor", "moments", "bp"):
        entries = [c["methods"][m] for c in checks]
        print(m, len(entries), sum(e["max_residual"] > TOL for e in entries),
              max(e["max_residual"] for e in entries), sum(e["steps"] for e in entries))
    for path in times:
        with open(path) as f:
            costs = json.load(f)
        for name, collection in (
                ("stream", [v["update_ns"] for v in costs.values()]),
                ("checkpoint", [c for v in costs.values() for c in v["checkpoint_ns"]])):
            for m in collection[0]:
                rounds = [sum(v[m][i] for v in collection)/1e6 for i in range(5)]
                ratios = [sum(v[m][i] for v in collection) /
                          sum(v["factor"][i] for v in collection) for i in range(5)]
                print(name, m, [round(t, 2) for t in rounds],
                      round(median(rounds), 3), round(median(ratios), 3))


if __name__ == "__main__":
    with open(sys.argv[1]) as handle:
        extract(json.load(handle), sys.argv[2:])
