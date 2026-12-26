"""Reachability ceilings on fixed observed order prefixes. No model parameters."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import HERE, require
from retail_pointer import contexts, episodes, reference


def ceiling(goal, keys):
    require(goal and all(goal.values()), "target")
    if set(goal)-set(keys):
        return None
    return max(map(len, goal.values()))


def bound(tau, retail):
    orders, _, _, goals = reference(retail)
    hist = Counter()
    for e in episodes(tau, 3):
        goal = goals.get(e["task_id"])
        if goal:
            lower = ceiling(goal, [c.order for c in contexts(e, orders)])
            hist[str(lower)] += 1
    report = (HERE/"pointer_results.json").read_bytes()
    parsed = json.loads(report)
    n = sum(hist.values())
    reachable = n-hist["None"]
    require(n == 284 and reachable == parsed["visible_ceiling"]["task_complete"], "panel")
    summary = dict(trials=n, by_required_width=hist, scores=sha256(report).hexdigest())
    for k in (1, 2):
        possible = sum(hist[str(j)] for j in range(1, k+1))
        arms = {}
        for name, row in parsed[str(k)].items():
            total = row["totals"]
            solved = total["task_complete"]
            hit = total["task_any_each"]
            require(0 <= solved <= min(hit, possible) and hit <= reachable, "impossible counts")
            arms[name] = dict(complete=solved, rank_loss=possible-solved,
                              one_per_order_shortfall=reachable-hit)
        summary[str(k)] = dict(missing=n-reachable, budget=reachable-possible,
                               maximum_complete=possible, arms=arms)
    return summary


if __name__ == "__main__":
    print(json.dumps(bound(*(Path(v) for v in sys.argv[1:])), sort_keys=True, indent=2))
