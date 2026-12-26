"""After scoring only. Verify reference support and a finite-information upper bound."""
from collections import Counter
from itertools import combinations_with_replacement
import json
from pathlib import Path
import sys

from .......data import require
from ..observation.fixture import Fixtures, reason, target
from ..observation.model import MENU, points
from .roster import HERE, gather


def audit(repo):
    rows, _, panel = gather(repo)
    require(panel == json.loads((HERE/"panel.json").read_text()), "same eligibility")
    d = json.loads((HERE/"results.json").read_text())
    train = Fixtures(repo, "train")
    older = Fixtures(repo, "test")
    sets = [{frozenset(target(t)) for t in z} for z in (train.items, older.items, rows)]
    speed = Counter(train.label(t) for t in rows if train.reasons[reason(t)] == 2)
    require(len(speed) == 4 and set(speed.values()) == {16}, "balanced four labels")
    best_hits = best_utility = 0
    for p, q in combinations_with_replacement(MENU, 2):
        h = sum(n for y, n in speed.items() if y in (p, q))
        u = sum(n*max(points(y, p)[2], points(y, q)[2]) for y, n in speed.items())
        best_hits, best_utility = max(best_hits, h), max(best_utility, u)
    service = d["parts"]["service"]["ceiling"]["raw"]
    return dict(sets_in_all=len(sets[0] & sets[1] & sets[2]), distinct_sets=list(map(len, sets)),
                speed_counts=sorted(speed.values()), speed_one_bit_hits=best_hits,
                speed_one_bit_utility=best_utility, one_bit_hits_bound=best_hits+service["hits"],
                one_bit_utility_bound=best_utility+service["utility"])


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), sort_keys=True, indent=2))
