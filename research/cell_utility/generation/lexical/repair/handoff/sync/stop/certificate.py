"""Post-hoc exact convex certificates from the locked aggregate training bills."""
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path

FIELDS = ("teacher", "bytes", "waits", "idle")


def certify(runs):
    result = {}
    # Every cost mean is a sum over exactly 32 orders, hence exact in binary64.
    points = {k: tuple(Fraction(v[col]["mean"]) for col in FIELDS)
              for k, v in runs.items() if not k.startswith("old")}
    fixed = sorted((k for k in points if k.startswith("P")), key=lambda k: points[k][0])
    for k, row in sorted(points.items()):
        if k.startswith("P"):
            continue
        choices = []
        for a, b in combinations(fixed, 2):
            first, second = points[a], points[b]
            if first[0] == second[0]:
                continue
            t = (row[0]-first[0])/(second[0]-first[0])
            if not 0 <= t <= 1:
                continue
            saved = tuple(c-((1-t)*x+t*y) for c, x, y in zip(row, first, second))
            if saved[0] == 0 and min(saved) >= 0:
                choices.append((saved, a, b, t))
        if not choices:
            result[k] = None
            continue
        saved, a, b, t = max(choices)
        result[k] = dict(first=a, second=b, weight_second=str(t),
                         saving={field: str(v) for field, v in zip(FIELDS, saved)})
    return result


if __name__ == "__main__":
    lock = json.loads(Path(__file__).with_name("lock.json").read_text())
    print(json.dumps(certify(lock["runs"]), indent=2, sort_keys=True))
