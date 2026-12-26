"""Post-measurement counterfactual head counts only. No timing or new policy claim."""
import json
from pathlib import Path
import sys

from ...visibility import check
from ..run import package
from .run import address


def count(tasks, width, lifetime):
    check(0 <= width <= 12 and lifetime > 0, "capacity or lifetime")
    table = {}
    misses = hits = collisions = scopes = rows = age = 0
    for task in tasks:
        if task["reset"] or age == lifetime:
            table.clear()
            scopes += 1
            age = 0
        age += 1
        rows += len(task["bits"])
        for x in sorted(set(task["bits"])):
            idx = address(x) >> (12 - width)
            if table.get(idx) == x:
                hits += 1
            else:
                misses += 1
                collisions += int(idx in table)
                table[idx] = x
    return dict(calls=rows+5*misses, hits=hits, collisions=collisions, scopes=scopes)


def run(folder, source):
    prior = json.loads(Path(__file__).with_name("results.json").read_bytes())
    packet, meta, _, _ = package(folder, json.loads(Path(source).read_bytes()))
    check(meta == prior["meta"], "workload")
    report = {str(1 << width): {str(n): count(packet["tasks"], width, n)
                              for n in (1, 2, 4, 8, 16, 32, 98, 294)}
              for width in (0, 3, 6, 9, 12)}
    measured = prior["work"]["Fresh/Memo"]
    original = report["4096"]["294"]
    check(original["calls"] == sum(measured["evaluations"]) and
          original["hits"] == measured["hits"] and original["collisions"] == measured["collisions"],
          "unchanged scope drift")
    return report


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, separators=(",", ":")))
