"""Exact post-hoc ceilings imposed by input aliasing on the frozen sample.

These maxima use ground truth after scoring. They are not attainable test scores
for any particular model. They do not provide weights or an admissible predictor.
"""
from collections import Counter, defaultdict
import json
from pathlib import Path

rows = json.loads((Path(__file__).resolve().parent / "commit_trial/commits.json").read_bytes())
groups = defaultdict(lambda: defaultdict(Counter))
for row in rows:
    entire = tuple(map(tuple, row["events"]))
    active = tuple(v for v in entire if any(v))
    for representation, key in {
        "full_sequence": entire, "only_informative": active,
        "votes": tuple(map(sum, zip(*entire))), "last": entire[-1],
        "first_informative": active[:1],
    }.items():
        groups[representation][key][row["class"]] += 1
report = {"n": len(rows), "posthoc_only": True, "representations": {}}
for name, mapping in groups.items():
    report["representations"][name] = {
        "distinct": len(mapping),
        "ambiguous": sum(len(v) > 1 for v in mapping.values()),
        "oracle_max_correct": sum(max(v.values()) for v in mapping.values()),
    }
print(json.dumps(report, indent=2))
