"""One-pass nonlinear training experiment under a conditional Gaussian approximation."""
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
from ..hidden_two_pass import study as previous
from . import harness, hermite as e, audit

HERE = Path(__file__).parent
FILES = ("PLAN.md", "hermite.py", "local.py", "fit.py", "harness.py", "study.py", "audit.py",
         "../hidden_two_pass/results.json")


def summary(records, panels):
    output = {}
    for name in e.ARMS:
        rows = [records[str(s)]["stats"][name] for s in h.SEEDS]
        trajectory = [sum(item["elapsed_ms"] for item in r["stages"]) for r in rows]
        stages = []
        for step, panel in enumerate(panels):
            stats = [r["stages"][step] for r in rows]
            traffic = stats[0]["traffic"]
            if any(item["traffic"] != traffic for item in stats):
                raise ArithmeticError("frame drift")
            stages.append(dict(traffic=traffic, bytes=traffic["up"]+traffic["down"],
                               ms=float(np.median([v["elapsed_ms"] for v in stats])),
                               loss=float(np.mean([v["actual"] for v in stats])),
                               both=all(p["scores"][name]["gap_sync_bp"] >= -.03 for p in panel.values()),
                               verified=all(v["passed"] for v in stats) and all(
                                p["scores"][name]["serial_changes"] == 0 for p in panel.values())))
        output[name] = dict(fit_ms=float(np.median(trajectory)), range_ms=[min(trajectory), max(trajectory)],
                            wall_ms=float(np.median([v["wall_ms"] for v in rows])),
                            start_ms=float(np.median([v["start_ms"] for v in rows])),
                            bytes=sum(t["bytes"] for t in stages), cache=rows[0]["stages"][0]["cache"],
                            payload=rows[0]["payload"], stages=stages)
    return output


def execute(repo):
    start = perf_counter_ns()
    for folder in (cluster.HERE, aggregate.HERE, batch.HERE, previous.HERE):
        old = json.loads((folder/"results.json").read_bytes())
        if any(c.digest((folder/key).read_bytes()) != expected for key, expected in old["sources"].items()):
            raise ValueError("source drift")
    history = json.loads((frozen_features.HISTORY/"results.json").read_bytes())
    frozen = json.loads((frozen_features.HISTORY/"freeze.json").read_bytes())["identity"]
    x, y, state, texts, labels, held = frozen_features.prepare(repo, frozen)
    owners = run.partition(y)
    data = dict(preparation_ms=(perf_counter_ns()-start)/1e6,
                sources={k: c.digest((HERE/k).read_bytes()) for k in FILES})
    with TemporaryDirectory() as root:
        setup, models, records = harness.all_arms(x, y, owners, Path(root))
    mark = perf_counter_ns()
    refs = audit.inspect(x, y, owners, models, records, old)
    tests = cluster.panels(history, repo, labels, held, texts, state)
    panels = [{key: audit.panel(test, models, refs[stage], stage, old["panels"][stage][key])
               for key, test in tests.items()} for stage in range(5)]
    data.update(records=records, setup=setup, panels=panels, summary=summary(records, panels),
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
