"""Freeze single-source and pooled order-set selectors before transfer evaluation."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import root
from . import selector as s

HERE = Path(__file__).parent
FILES = ("PLAN.md", "POSITION.md", "selector.py", "train.py", "../../student/search/host.py",
         "../student_origins/train.py", "../student_origins/visible.py", "../../prefix.py",
         "../../inputs.json")
SOURCES = s.host.SOURCES
check = s.check


def fit(episodes, owners):
    data = {k: s.panel(episodes[k], owners, True) for k in SOURCES}
    counts = {k: s.structure(v) for k, v in data.items()}
    tables = {k: s.tally(v, owners) for k, v in data.items()}
    stamp = {k: root({state: {name: list(map(str, values)) for name, values in choices.items()}
                      for state, choices in table.items()}) for k, table in tables.items()}
    policies = {str(mask): {flag: s.fit(tables, mask, flag == "position")
                            for flag in ("position", "set")} for mask in range(1, 8)}
    for i, source in enumerate(SOURCES):
        remaining = {k: v for k, v in tables.items() if k != source}
        for key in ("position", "set"):
            check(s.fit(remaining, 7 ^ (1 << i), key == "position") == policies[str(7 ^ (1 << i))][key])
    return json.loads(json.dumps(dict(training=counts, tables=stamp, policies=policies,
                                      sources={p: sha256((HERE/p).read_bytes()).hexdigest() for p in FILES})))


if __name__ == "__main__":
    _, _, episodes, train, _ = s.host.load(Path(sys.argv[1]))
    print(json.dumps(fit(episodes, train), sort_keys=True, indent=2))
