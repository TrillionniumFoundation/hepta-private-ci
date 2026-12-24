"""Recompute all paired contrasts from each sequence prediction, respecting subject clusters."""

from itertools import product
import hashlib
from math import lcm
import json
from pathlib import Path

import numpy as np

SEEDS = (11, 37, 83, 127, 211)
ARMS = ("roll", "noqueue", "linearized", "call", "put", "tanh", "ssm", "lif", "tied", "transformer")
KEY = "2045e435c955214b38145fb5fa00776c72814f01b203fec405152dac7d5bfeb0"


def check():
    data = json.loads(Path("roll_subjects.json").read_text())
    key = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    assert key == "84735984758c0532fd1cef25dee8b6e35ca9b41d79250830cd9156e7b921374b"
    group = np.array(data["person"])
    y = np.array(list(data["truth"]))
    people = np.unique(group)
    assert len(y) == len(group) == 2947 and len(people) == 9
    runs = []
    for seed in SEEDS:
        obj = json.loads(Path(f"roll_har_{seed}.json").read_text())
        assert obj["partition"] == key and obj["seed"] == seed and obj["source"] == KEY
        assert obj["sizes"] == [6362, 990, 2947] and obj["target"] == 0.87
        assert set(obj["arms"]) == set(ARMS)
        for arm, r in obj["arms"].items():
            assert r["weights"] == (1182 if arm == "transformer" else 1158)
            assert 0 < r["scale"] <= 1.0
            assert len(r["history"]) == 10
            scores, seconds = map(np.array, zip(*r["history"]))
            assert (np.diff(seconds) > 0).all() and seconds[0] > 0
            assert scores.min() >= 0 and scores.max() <= 990
            assert r["chosen"] == 1 + scores.argmax()
            a = r["direct"]
            assert a["ridge"] in (1e-5, 0.0001, 0.001, 0.01, 0.1, 1.0) and a["cpu"] > 0
            for item in [r, a]:
                assert len(item["guesses"]) == 2947 and set(item["guesses"]) <= set("012345")
                assert item["right"] == int((np.array(list(item["guesses"])) == y).sum())
        runs.append(obj["arms"])

    def select(a, w):
        return a["direct"] if w else a

    def guesses(arm, w):
        return np.array([list(select(seed[arm], w)["guesses"]) for seed in runs])

    signs = np.array(list(product((-1, 1), repeat=len(people))))
    ref = guesses("roll", False)
    print("arm fit accuracy min max CPU_s gate_count gate_s subject_pp win tie p flips vs_roll_BP")
    rows = []
    for arm in ARMS:
        for write in [False, True]:
            yhat = guesses(arm, write)
            correct = yhat == y
            paired = correct.astype(int) - (ref == y)
            by_person = [int(paired[:, group == j].sum()) for j in people]
            denominators = np.array([(group == j).sum() for j in people])
            delta = np.array(by_person) / denominators / len(SEEDS)
            # Count all assignments with exact integer arithmetic on the common denominator.
            multiple = 1

            for n in denominators:
                multiple = lcm(multiple, int(n))
            numerators = np.array(
                [int(v) * (multiple // int(n)) for v, n in zip(by_person, denominators)],
                dtype=object,
            )
            p = (abs(signs @ numerators) >= abs(numerators.sum())).mean()
            cost = []
            gate = []
            for seed in runs:
                r = seed[arm]
                trials = (
                    [(r["direct"]["validation"], r["direct"]["cpu"])] if write else r["history"]
                )
                cost.append(trials[-1][1])
                reached = [t for valid, t in trials if valid >= 990 * 0.87]
                if reached:
                    gate.append(reached[0])
            acc = 100 * correct.mean(1)
            flips = int((yhat != ref).sum())
            values = [
                arm,
                "ridge" if write else "BP",
                acc.mean(),
                acc.min(),
                acc.max(),
                np.median(cost),
                len(gate),
                float(np.median(gate)) if gate else None,
                100 * delta.mean(),
                int((delta > 0).sum()),
                int((delta == 0).sum()),
                float(p),
                flips,
            ]
            rows.append(values)
            print(" ".join(f"{v:.4f}" if isinstance(v, float) else str(v) for v in values))
    return rows


if __name__ == "__main__":
    check()
