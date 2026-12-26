"""Finite support calculations using only the published synthetic design and sums."""
from itertools import product
import json
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORDER = ("low", "high", "less", "hidden_low", "hidden_high")
LIMITS = (1, 2, 2, 0, 0)
WANTED = (1, 2, 1, 1, 2)


def maximum(signals, reject_missing=False):
    """Enumerate every deterministic rule. A mixture cannot beat their maximum."""
    return max(sum(a == rule[x] for a, x in zip(WANTED, signals, strict=True))
               for rule in product(range(3), repeat=3)
               if not reject_missing or not rule[0])


def summary():
    train = json.loads((HERE/"lock.json").read_text())
    observations = json.loads((HERE/"results.json").read_text())
    n = observations["eligible"]
    a, b = train["amounts"].values()
    coverage = {}
    for draws in range(1, a+b+1):
        total = comb(a+b, draws)
        both = total-comb(a, draws)-comb(b, draws)
        coverage[str(draws)] = dict(draws=total, both=both)
    main = {}
    for key, stats in observations["sdk"].items():
        part = observations["primary"][key]
        demonstrated = train["demonstrations"]["entered"] if key in {"budget", "local", "answer"} else 0
        setup = train["setup"]["entered"]+observations["screen"]["entered"]
        main[key] = dict(eligible=n, tasks=n*5, entered=part["entered"], all_scripts=stats["entered"],
                         demonstrated=demonstrated, overhead=setup, total=stats["entered"]+setup+demonstrated,
                         completed=part["completed"], official=part["official"])
    return dict(bounds=dict(unconditioned=n*maximum([0]*5), budget=n*maximum(LIMITS),
                            budget_or_reject=n*maximum(LIMITS, True), answer=n*maximum(WANTED, True)),
                coverage=coverage, methods=main)


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True, indent=2))
