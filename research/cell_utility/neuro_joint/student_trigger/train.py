"""Fit all routing ablations on successful teacher trajectories only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import root
from . import router as r

HERE = Path(__file__).parent
FILES = ("PLAN.md", "router.py", "train.py", "../student_batches/selector.py",
         "../student_batches/lock.json", "../../student/search/host.py",
         "../student_origins/train.py", "../student_origins/visible.py", "../../prefix.py", "../../inputs.json")
check, SOURCES = r.check, r.host.SOURCES


def fit(episodes, owners):
    cases = {k: r.cases(episodes[k], owners, True) for k in SOURCES}
    tables = {k: r.tally(v, owners) for k, v in cases.items()}
    models = {str(mask): dict(primary=r.fit(tables, mask),
                              unordered=r.fit(tables, mask, allow_position=False),
                              exact=r.fit(tables, mask, accuracy=True))
              for mask in range(1, 8)}
    support = {k: r.inventory(v) for k, v in cases.items()}
    prior = json.loads((HERE/"../student_batches/lock.json").read_bytes())["training"]
    for name, values in support.items():
        check(values["target"] == prior[name]["messages"])
        check(values["requested"] + prior[name]["duplicate_calls"] == prior[name]["calls"])
    digests = {k: root({code: {rule: list(map(str, stats)) for rule, stats in actions.items()}
                        for code, actions in v.items()}) for k, v in tables.items()}
    return dict(support=support, models=models, tables=digests,
                sources={k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__ == "__main__":
    _, _, episodes, training, _ = r.host.load(Path(sys.argv[1]))
    print(json.dumps(fit(episodes, training), sort_keys=True, indent=2))
