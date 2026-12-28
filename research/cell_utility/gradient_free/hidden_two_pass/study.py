"""Two rounds of application-level frames and isolated distributional diagnostics."""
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
from ..hidden_batch import study as previous
from ..hidden_fit import projection as p
from . import check, harness, moments

HERE = Path(__file__).parent
FILES = ("PLAN.md", "study.py", "moments.py", "harness.py", "local.py", "fit.py", "check.py",
         "../hidden_batch/results.json", "../hidden_aggregate/results.json", "../hidden_clustering/results.json")


def summarize(records, panels):
    summary = {}
    for arm in moments.ARMS:
        per_seed = [records[str(s)]["stats"][arm] for s in h.SEEDS]
        durations = [sum(v["duration_ms"] for v in r["stages"]) for r in per_seed]
        stages = []
        for j, panel in enumerate(panels):
            values = [s["stages"][j] for s in per_seed]
            if any(v["bytes"] != values[0]["bytes"] for v in values):
                raise ArithmeticError("variable traffic")
            durations_ms = [v["duration_ms"] for v in values]
            stages.append(dict(bytes=values[0]["bytes"], median_ms=float(np.median(durations_ms)),
                               range_ms=[min(durations_ms), max(durations_ms)],
                               loss=float(np.mean([v["loss"] for v in values])),
                               both=all(v["scores"][arm]["delta_full"] >= -.03 for v in panel.values()),
                               verified=all(v["passed"] for v in values) and all(
                                   v["scores"][arm]["serial_changes"] == 0 for v in panel.values())))
        summary[arm] = dict(stages=stages, fit_ms=float(np.median(durations)),
                            wall_ms=float(np.median([s["wall_ms"] for s in per_seed])),
                            bytes=sum(v["bytes"] for v in stages),
                            cache_bytes=per_seed[0]["stages"][0]["cache_bytes"],
                            range_ms=[min(durations), max(durations)], payload=per_seed[0]["payload"])
    return summary


def execute(repo):
    start = perf_counter_ns()
    for root in (cluster.HERE, aggregate.HERE, previous.HERE):
        prior = json.loads((root/"results.json").read_bytes())
        if any(c.digest((root/key).read_bytes()) != val for key, val in prior["sources"].items()):
            raise ValueError("previous source drift")
    historical = json.loads((frozen_features.HISTORY/"results.json").read_bytes())
    frozen = json.loads((frozen_features.HISTORY/"freeze.json").read_bytes())["identity"]
    x, y, state, texts, labels, held = frozen_features.prepare(repo, frozen)
    owners = run.partition(y)
    data = dict(preparation_ms=p.elapsed(start), sources={k: c.digest((HERE/k).read_bytes()) for k in FILES})
    with TemporaryDirectory() as root:
        setup, models, records = harness.all_arms(x, y, owners, Path(root))
    mark = perf_counter_ns()
    reference = check.inspect(x, y, owners, models, records, prior)
    tests = cluster.panels(historical, repo, labels, held, texts, state)
    panels = [{tag: check.evaluate(test, models, reference[stage], stage,
                                  prior["stages"][stage]["panels"][tag]) for tag, test in tests.items()}
               for stage in range(5)]
    data.update(setup=setup, records=records, panels=panels, summary=summarize(records, panels),
                counterexample=check.counterexample(), audit_ms=p.elapsed(mark), experiment_ms=p.elapsed(start),
                parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                max_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(execute(args.repo)).decode())
