"""Cold action readback. Derive the B decisions again before scoring C."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from evaluate import ARMS, SOURCES, inputs, require


def actions(word):
    require(type(word) is int and 0 <= word < 2**32, "mask domain")
    return np.array([(word >> j) & 1 for j in range(32)], dtype=np.int64)


def score(table, action):
    n, w, l, hits = table.T
    correct = int(hits.sum() + (w-l) @ action)
    paid = int(n @ action)
    return [correct, paid, 16*correct-paid]


def summary(data, rows):
    require(len(rows) == 256, "incomplete")
    totals = {}
    order = np.ndindex(data.shape[:3])
    for item, (i, seed, metric) in zip(rows, order, strict=True):
        require(item[:3] == [i, seed, metric], "order")
        name = SOURCES[i] + ("_l1", "_l2")[metric]
        masks = {k: actions(m) for k, m in zip(ARMS, item[3], strict=True)}
        offers = dict(zip(ARMS[5:10], map(actions, item[4]), strict=True))
        a, b, c, shifted = data[i, seed, metric]
        thresholds = [((np.arange(32)//4) <= t).astype(np.int64) for t in range(8)]

        def check_policy(arm, candidates, table):
            best = max(candidates, key=lambda m: score(table, m)[2])
            require(np.array_equal(masks[arm], best), arm)

        require(not masks["never"].any() and masks["always"].all(), "control")
        check_policy("parent", thresholds, a)
        check_policy("b_constant", [masks["never"], masks["always"]], b)
        check_policy("b_threshold", thresholds, b)
        parent = masks["parent"]
        for arm, k in zip(ARMS[5:10], (0, 1, 2, 1, 1), strict=True):
            width = 4 if arm == "coarse" else 1
            table = shifted if arm == "shift" else a
            expect = parent.copy()
            for j in range(0, 32, width):
                n, w, l, _ = table[j:j+width].sum(0)
                # Opposing changes have twice the influence of neutral changes.
                favorable = l if parent[j] else w
                damage = min(k, favorable) + min(k, favorable+n-w-l)
                delta = (1-2*parent[j]) * (16*(w-l)-n)
                if delta > 16*damage:
                    expect[j:j+width] ^= 1
            require(np.array_equal(offers[arm], expect), "proposal")
            check_policy(arm, [parent, expect], b)
        require(np.array_equal(masks["ungated"], offers["r1"]), "ungated")
        panel = totals.setdefault(name, dict(n=0, training_reads=0, arms={}))
        panel["n"] += int(c[:, 0].sum())
        panel["training_reads"] += int(a[:, 0].sum()+b[:, 0].sum())
        for arm, mask in masks.items():
            row = score(c, mask)
            row.append(int(c[:, 0] @ (mask ^ parent)))
            if arm in offers:
                adopt = int(np.any(mask != parent))
                row.extend([adopt, 1-adopt])
            old = panel["arms"].get(arm, [0]*len(row))
            panel["arms"][arm] = [x+y for x, y in zip(old, row, strict=True)]
    means = {}
    for arm in ARMS:
        gains = [p["arms"][arm][2] - p["arms"]["parent"][2] for p in totals.values()]
        means[arm] = round(sum(g / p["n"] for g, p in zip(gains, totals.values(), strict=True))/8, 8)
    rivals = ("parent", "b_threshold", "never", "always", "b_constant", "shift", "coarse")
    success = [name for name, p in totals.items()
               if all(p["arms"]["r1"][2] > p["arms"][arm][2] for arm in rivals)]
    return dict(fields=["hits", "buys", "net", "changed_from_parent", "adopt_if_gated",
                        "retain_if_gated"], by_panel=totals, equal_panel_net_over_parent=means,
                passed=success, uniform_advantage=len(success) == 8)


def consume(counts, lib, ledger, expected):
    data = inputs(counts)
    raw = ledger.read_bytes()
    require(sha256(raw).hexdigest() == expected, "frozen ledger")
    obj = json.loads(raw)
    require(obj["counts"] == sha256(data.tobytes()).hexdigest(), "input binding")
    require(obj["library"] == sha256(lib.read_bytes()).hexdigest(), "library binding")
    return summary(data, obj["rows"])


if __name__ == "__main__":
    print(json.dumps(consume(*map(Path, sys.argv[1:4]), sys.argv[4]), sort_keys=True, indent=2))
