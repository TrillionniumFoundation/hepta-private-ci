"""Require the same query digest across all fragment counts, report costs by layout."""
from pathlib import Path
import json
import sys
from statistics import median

from .run import launch, old, require, save, HERE


def summarize(item, traces):
    rows = iter(item["runs"])
    names = ["mask", "counts", "tables", "cold"]
    f, two = item["f"], item["two"]
    copies = f * (2 if two and f < 8 else 1)
    events = 101088 * copies
    data = {}
    for q in (0, 1):
        for n in (0, 16):
            for i in range(3):
                for reverse in (0, 1):
                    for name in names[::-1] if reverse else names:
                        *tag, (writes, reads, value, cpu, wall) = next(rows)
                        require(tag == [q, n, i, reverse, name])
                        require((writes, reads, value) == (events, 101088*n, traces[q, n]))
                        require(min(cpu, wall)>0)
                        data.setdefault((q, n, reverse, name), []).append((cpu, wall))
    require(next(rows, None) is None)
    answer = {}
    for n in (0, 16):
        estimate = {k: [[median(x) for x in zip(*data[q, n, r, k], strict=True)]
                        for q in range(2) for r in range(2)] for k in names}
        best = []
        for name in names:
            if all(estimate[name][j][t] < estimate[other][j][t]
                   for j in range(4) for t in range(2) for other in names if other != name):
                best.append(name)
        answer[n] = dict(medians=estimate, ahead=best)
    return answer


if __name__ == "__main__":
    require(len(sys.argv) == 3)
    result, cost = launch(Path(sys.argv[2]), "cost.cc")
    reference = old.HERE/"audit.json"
    expected = json.loads(reference.read_bytes())
    require(result["packet"] == expected["summary"]["packet"])
    traces = {(q, n): x for q, n, x in expected["traces"]}
    require([(item["f"], item["two"]) for item in result["test"]] ==
            [(f, t) for f in (1, 2, 4, 8) for t in range(2)])
    for item in result["test"]:
        item["summary"] = summarize(item, traces)
    result["source"]["bench.py"] = old.digest(HERE/"bench.py")
    result["reference"] = old.digest(reference)
    save(sys.argv[1], result, cost)
