"""Monotone group exclusion, trusted solver checkpoints, and serial audit."""
import argparse
import json
from pathlib import Path
import resource
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

import hybrid as h
from .. import clinc as c
from ..hidden_federated import study as frozen_features
from ..hidden_clustering import study as cluster, run_workers as run
from ..hidden_aggregate import study as previous
from ..hidden_fit import projection as p
from . import audit, batch, harness

HERE = Path(__file__).parent
FILES = ("PLAN.md", "batch.py", "ledger.py", "harness.py", "fit.py", "owner.py", "audit.py", "study.py",
         "../hidden_aggregate/results.json", "../hidden_aggregate/local.py", "../hidden_aggregate/reference.py",
         "../hidden_clustering/study.py", "../hidden_clustering/results.json")


def summarize(receipts, panels):
    values = list(receipts.values())
    times = [v["elapsed_ms"] for v in values]
    traffic = values[0]["traffic"]
    if any(v["traffic"] != traffic for v in values):
        raise ArithmeticError("traffic changed")
    return dict(traffic=traffic, bytes=traffic["up"]+traffic["down"], fit_ms=float(np.median(times)),
                range_ms=[min(times), max(times)], wall_ms=float(np.median([v["wall_ms"] for v in values])),
                init_ms=float(np.median([v["setup_ms"] for v in values])),
                loss=float(np.mean([v["objective"] for v in values])),
                common=float(np.mean([v["common_loss"] for v in values])),
                verified=all(v["passed"] for v in values) and all(p["serial_changes"] == 0 for p in panels.values()))


def execute(repo):
    start = perf_counter_ns()
    prior = json.loads((previous.HERE/"results.json").read_bytes())
    for folder, saved in ((previous.HERE, prior), (cluster.HERE, json.loads((cluster.HERE/"results.json").read_bytes()))):
        if any(c.digest((folder/key).read_bytes()) != value for key, value in saved["sources"].items()):
            raise ValueError("prior code drift")
    frozen = json.loads((frozen_features.HISTORY/"freeze.json").read_bytes())["identity"]
    historical = json.loads((frozen_features.HISTORY/"results.json").read_bytes())
    x, y, state, texts, labels, held = frozen_features.prepare(repo, frozen)
    owners = run.partition(y)
    data = dict(preparation_ms=p.elapsed(start), sources={key: c.digest((HERE/key).read_bytes()) for key in FILES})
    with TemporaryDirectory() as root:
        data["setup"], outputs = harness.run_all(x, y, owners, Path(root))
    check = perf_counter_ns()
    data["small"] = batch.small_cases()
    data["support"], refs, single = audit.assess(x, y, owners, outputs)
    panels = cluster.panels(historical, repo, labels, held, texts, state)
    stages = []
    for step, (models, receipts) in enumerate(outputs):
        base = prior["reduced" if step == 4 else "joined"]
        scores = {name: audit.evaluate(panel, models, refs[step], single, base["panels"][name]["scores"], step)
                  for name, panel in panels.items()}
        stages.append(dict(records=receipts, panels=scores, summary=summarize(receipts, scores)))
    data.update(stages=stages, check_ms=p.elapsed(check), experiment_ms=p.elapsed(start),
                parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                max_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(execute(args.repo)).decode())
