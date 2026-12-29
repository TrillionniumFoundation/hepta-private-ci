"""An independent four-state count of locally legal two-version histories."""
from itertools import product
from pathlib import Path
from collections import Counter
import json
import sys

# Unselected, only old seen, new selected with both seen, old selected with both seen.
# Each edge label encodes 2 * operation index + target index.
STEPS = (
    {"2": 0, "3": 0, "0": 1},
    {"4": 1, "3": 1, "1": 2},
    {"5": 2, "2": 2, "6": 3},
    {"4": 3, "3": 3, "1": 2, "7": 2},
)
SELECTED = (None, 0, 1, 0)


def require(ok, label):
    if not ok:
        raise ValueError(label)


def check(directory):
    states = (1, 0, 0, 0)
    counts = []
    for depth in range(1, 6):
        u, a, b, c = states
        states = (2*u, u+2*a, a+2*b+2*c, b+2*c)
        counts.append(states)
    # Filter the Cartesian product independently of the recursive path generator.
    def classify(path):
        state = 0
        for symbol in path:
            state = STEPS[state].get(symbol)
            if state is None:
                return None
        return state
    possible = {}
    for item in product("01234567", repeat=5):
        path = "".join(item)
        state = classify(path)
        if state is not None:
            possible[path] = state
    require(list(possible) == (directory/"paths.txt").read_text().splitlines(), "input order")
    records = [json.loads(line) for line in (directory/"traces.jsonl").read_text().splitlines()]
    require([r["trace"] for r in records] == list(possible), "native order")
    totals = [dict() for _ in counts]
    for record in records:
        path = record["trace"]
        require(len(record["states"]) == 5, "trace length")
        for depth, row in enumerate(record["states"], 1):
            key = path[:depth]
            next_state = classify(key)
            seen = totals[depth-1].setdefault(key, next_state)
            observed = row["use"]["index"] if row["use"] is not None else None
            require(next_state == seen and observed == SELECTED[seen], "observed prefix")
    for expected, samples in zip(counts, totals):
        observed = Counter(samples.values())
        require(expected == tuple(observed[j] for j in range(4)), "native counts")
    return dict(by_state=counts, totals=[sum(v) for v in counts], leaves=len(records))


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), sort_keys=True, indent=2))
