"""Aggregate-only coordinator experiment. Usage from research/cell_utility."""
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
from ..hidden_clustering import run_workers as run, study as previous
from ..hidden_fit import projection as p
from . import harness, local, reference

HERE = Path(__file__).parent
FILES = ("PLAN.md", "study.py", "harness.py", "service.py", "local.py", "coordinator.py",
         "reference.py", "policy.py", "../hidden_clustering/results.json")


def summary(records, panels):
    output = {}
    for method in local.METHODS:
        rows = [records[str(s)]["stats"][method] for s in h.SEEDS]
        values = [r["duration_ms"] for r in rows]
        aggregate = {}
        for channel in ("outer", "inner"):
            if channel in rows[0]:
                if any(r[channel] != rows[0][channel] for r in rows):
                    raise ArithmeticError("traffic drift")
                aggregate[channel+"_bytes"] = sum(rows[0][channel][tag] for tag in ("up", "down"))
        aggregate["bytes"] = sum(aggregate.values())
        aggregate.update(exchanges=rows[0]["outer"]["exchanges"], median_ms=float(np.median(values)),
                         range_ms=[min(values), max(values)],
                         wall_ms=float(np.median([r["wall_ms"] for r in rows])),
                         fit=float(np.mean([r["fit"] for r in rows])),
                         full_loss=float(np.mean([r["full_loss"] for r in rows])),
                         both=all(v["scores"][method]["delta_sync"] >= -.03 for v in panels.values()))
        if "verification" in rows[0]:
            aggregate["verified"] = all(v["verification"]["passed"] for v in rows) and all(
                r["scores"][method]["serial_changes"] == 0 for r in panels.values())
        output[method] = aggregate
    return output


def execute(repo):
    start = perf_counter_ns()
    old = json.loads((previous.HERE/"results.json").read_bytes())
    for key, digest in old["sources"].items():
        if c.digest((previous.HERE/key).read_bytes()) != digest:
            raise ValueError("prior code drift")
    frozen = json.loads((previous.previous.HISTORY/"freeze.json").read_bytes())["identity"]
    scores = json.loads((previous.previous.HISTORY/"results.json").read_bytes())
    x, y, state, texts, labels, held = previous.previous.prepare(repo, frozen)
    owners = run.partition(y)
    data = dict(preparation_ms=p.elapsed(start), sources={k: c.digest((HERE/k).read_bytes()) for k in FILES})
    with TemporaryDirectory() as path:
        data["setup"], trained = harness.train(x, y, owners, Path(path))
    check = perf_counter_ns()
    tests = previous.panels(scores, repo, labels, held, texts, state)
    data["risk"], single = reference.risk(x, y, owners)
    for phase, (models, records) in trained.items():
        live = np.ones(len(x), bool) if phase == "joined" else owners != 0
        refs = {}
        for seed in h.SEEDS:
            entry = records[str(seed)]
            refs[seed], entry["coverage"] = reference.compare(models[seed], entry["stats"],
                x[live], y[live], owners[live], seed)
        observed = {key: reference.score(panel, models, refs, single, old[phase]["panels"][key]["scores"])
                    for key, panel in tests.items()}
        data[phase] = dict(records=records, rows=int(live.sum()), panels=observed,
                           summary=summary(records, observed))
    data.update(check_ms=p.elapsed(check), experiment_ms=p.elapsed(start),
                parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                max_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(execute(args.repo)).decode())
