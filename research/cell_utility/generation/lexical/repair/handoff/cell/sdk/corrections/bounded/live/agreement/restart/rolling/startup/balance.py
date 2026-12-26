"""Descriptive factorial decomposition specified before inspecting the timing output."""
from collections import Counter
import json

from .summary import read, dist, CASES


def changes(a, b, c, d):
    # A minus B is the gain from single reconstruction without launch overlap.
    single_twice = (a-b)+(c-d)
    overlap_twice = (a-c)+(b-d)
    assert single_twice+overlap_twice == 2*(a-d)
    return dict(single=single_twice/2, overlap=overlap_twice/2, interaction=(c-d)-(a-b), total=a-d)


def audit(data):
    from ........telemetry.corpus import PRIMARY
    from ..replay import RESTARTS

    effects, positions = [], {case: Counter() for case in CASES}
    for key, record in data["streams"].items():
        for row in record["paired"]:
            # The archived JSON is sorted. Reconstruct planned order from source archive order.
            start = (PRIMARY.index(key)+RESTARTS.index(row["point"])+2*row["repeat"]) % len(CASES)
            for i, name in enumerate(CASES):
                positions[name][str((i-start) % len(CASES))] += 1
            effects.append(changes(*(row["costs"][name]["elapsed_ns"] for name in CASES)))
    return dict(planned_order=positions, ns={k: dist([r[k] for r in effects]) for k in effects[0]})


if __name__ == "__main__":
    print(json.dumps(audit(read("results.json")), sort_keys=True, indent=2))
