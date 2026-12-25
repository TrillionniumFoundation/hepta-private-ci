"""One selected broadcast direction and a stability check for quantized updates."""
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
from ..hidden_aggregate import study as aggregate
from ..hidden_batch import study as batch
from ..hidden_two_pass import study as two
from ..hidden_one_pass import study as previous
from . import audit, codec, harness

HERE = Path(__file__).parent
FILES = ("PLAN.md", "study.py", "codec.py", "local.py", "harness.py", "fit.py", "solve.py",
         "audit.py", "../hidden_one_pass/results.json")


def summary(records, panels):
    outcomes = {}
    for name in codec.ARMS:
        trials = [records[str(seed)]["stats"][name] for seed in h.SEEDS]
        stages = []
        for j, pair in enumerate(panels):
            rows = [v["stages"][j] for v in trials]
            cost = rows[0]["traffic"]
            if not all(r["traffic"] == cost for r in rows):
                raise ArithmeticError("traffic drift")
            scores = [v["scores"][name] for v in pair.values()]
            stages.append(dict(bytes=cost["up"]+cost["down"], ms=float(np.median(
                [r["elapsed_ms"] for r in rows])), loss=float(np.mean([r["actual"] for r in rows])),
                both_bp=all(s["gap_bp"] >= -.03 for s in scores),
                stable_macro=all(abs(s["gap_original"]) <= .005 for s in scores),
                verified=all(s["serial_changes"] == 0 and s["violations"] == 0 for s in scores) and
                         all(r["verified"]["passed"] for r in rows)))
        times = [sum(v["elapsed_ms"] for v in trial["stages"]) for trial in trials]
        outcomes[name] = dict(stages=stages, bytes=sum(v["bytes"] for v in stages),
                              cache=trials[0]["stages"][0]["cache"], fit_ms=float(np.median(times)),
                              range_ms=[min(times), max(times)], payload=trials[0]["payload"],
                              wall_ms=float(np.median([v["wall_ms"] for v in trials])),
                              meets=all(v["both_bp"] and v["stable_macro"] and v["verified"] for v in stages))
    return outcomes


def execute(repo):
    start = perf_counter_ns()
    for folder in (cluster.HERE, aggregate.HERE, batch.HERE, two.HERE, previous.HERE):
        history = json.loads((folder/"results.json").read_bytes())
        if any(c.digest((folder/k).read_bytes()) != val for k, val in history["sources"].items()):
            raise ValueError("source drift")
    prior = json.loads((frozen_features.HISTORY/"results.json").read_bytes())
    frozen = json.loads((frozen_features.HISTORY/"freeze.json").read_bytes())["identity"]
    x, y, state, texts, labels, held = frozen_features.prepare(repo, frozen)
    owners = run.partition(y)
    data = dict(preparation_ms=(perf_counter_ns()-start)/1e6,
                sources={k: c.digest((HERE/k).read_bytes()) for k in FILES})
    with TemporaryDirectory() as root:
        setup, models, records = harness.all_arms(x, y, owners, Path(root))
    mark = perf_counter_ns()
    refs = audit.inspect(x, y, owners, models, records, history)
    tests = cluster.panels(prior, repo, labels, held, texts, state)
    panels = [{name: audit.panel(test, models, refs[j], records, j, history["panels"][j][name])
               for name, test in tests.items()} for j in range(5)]
    data.update(setup=setup, records=records, panels=panels, summary=summary(records, panels),
                audit_ms=(perf_counter_ns()-mark)/1e6, elapsed_ms=(perf_counter_ns()-start)/1e6,
                parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                max_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(execute(args.repo)).decode())
