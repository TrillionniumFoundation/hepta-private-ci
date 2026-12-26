"""Evaluate the public-draw optimizer on exposed B with all earlier controls fixed."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..profile_edit.train import mark, duration
from ..student_coupling import live as old
from ..student_dialogue.measure import compare
from . import train

check = train.check
MAIN = train.MAIN


def gate(panel):
    main, base = panel[MAIN], panel["safe3"]
    checks = dict(public=F(main["revealed"]["upper"]) <= train.sol.s.LIMIT,
                  improves=main["net"] > base["net"], paired=base["paired"]["ci"][0] > 0,
                  protected=all(row["unauthorized"] == 0 for row in panel.values()))
    return dict(checks=checks, passed=all(checks.values()))


def run(repo):
    begin = mark()
    record, (lock, plans, (tools, db, groups, reader)) = train.build(repo)
    check(record == json.loads((train.HERE/"lock.json").read_bytes()))
    initial = root(db.model_dump())
    names = {u: idx for idx, u in enumerate(sorted(uid for uid, _ in groups["B"]))}
    data, clusters = old.old.previous.sequences(tools, db, groups, reader, "aligned")
    n = len(names)
    check(len(data) == 7392 and n == 154 and clusters == 1232)
    original = json.loads((train.prior.HERE/"results.json").read_bytes())["results"]
    rows, panel = {}, {}
    for key in (MAIN, *train.CONTROLS):
        print(key, file=sys.stderr, flush=True)
        rows[key], panel[key] = old.execute(data, names, plans, key, lock)
        if key in train.CONTROLS:
            check(panel[key] == {k: v for k, v in original[key].items() if k != "paired"})
        check(root(db.model_dump()) == initial)
    draws = np.random.default_rng(24122579).integers(0, n, size=(4000, n))
    for key, item in panel.items():
        item["paired"] = compare(rows[MAIN], rows[key], draws)
        item["cost"] = dict(questions=item["questions"] / 10, abstain=(1 - item["covered"]) / 10,
                            mistake=item["wrong_proposal"])
        check(abs(item["net"] - item["complete"] + sum(item["cost"].values())) < 1e-12)
    return dict(results=panel, gate=gate(panel), elapsed=duration(begin), pristine=True,
                sources={k: sha256((train.HERE/k).read_bytes()).hexdigest() for k in
                         ("lock.json", "live.py", "../student_coupling/results.json")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
