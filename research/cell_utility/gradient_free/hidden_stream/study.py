"""Two task sequences with controlled stream admissions, replay, and whole-batch removal."""
import argparse
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

import hybrid as h
from .. import clinc as c
from ..hidden_clustering import study as cluster
from ..hidden_aggregate import study as aggregate
from ..hidden_batch import study as batch
from ..hidden_two_pass import study as two
from ..hidden_one_pass import study as one
from ..hidden_quantized import study as previous
from . import audit, harness, protocol as p

HERE = Path(__file__).parent
FILES = ("PLAN.md", "trainer.py", "protocol.py", "local.py", "harness.py", "study.py", "audit.py",
         "../hidden_quantized/results.json")


def summarize(trials, evaluations):
    output = {}
    for arm in p.ARMS:
        steps = []
        for j in range(6):
            rows = [trials[str(seed)]["stages"][j]["stats"][arm] for seed in h.SEEDS]
            for key in ("old_rows", "new_rows", "cache", "total"):
                if any(r[key] != rows[0][key] for r in rows):
                    raise ArithmeticError("variable exposure or state")
            scores = [panel[arm][j] for panel in evaluations.values()]
            # Rare tasks may receive zero multinomial draws, omitting their three-byte descriptors.
            traffic = rows[0]["traffic"]
            sizes = [v["traffic"]["up"]+v["traffic"]["down"] for v in rows]
            if any(v["traffic"]["exchanges"] != traffic["exchanges"] for v in rows):
                raise ArithmeticError("exchange count drift")
            if arm != "mix_bp" and len(set(sizes)) != 1:
                raise ArithmeticError("unexpected variable control packet")
            steps.append(dict(ms=float(np.median([r["ms"] for r in rows])),
                              bytes=int(np.median(sizes)), byte_range=[min(sizes), max(sizes)], calls=traffic["exchanges"],
                              old=rows[0]["old_rows"], new=rows[0]["new_rows"],
                              cache=rows[0]["cache"], total=rows[0]["total"],
                              loss=float(np.mean([r["fit"] for r in rows])),
                              verified=all(v["verified"] for v in rows) and all(
                                s["serial_changes"] == 0 for s in scores),
                              both=all(s["delta_bp"] >= -.03 for s in scores)))
        trial = [sum(item["stats"][arm]["ms"] for item in r["stages"]) for r in trials.values()]
        totals = [sum(item["stats"][arm]["traffic"][tag] for item in r["stages"] for tag in ("up", "down"))
                  for r in trials.values()]
        output[arm] = dict(steps=steps, median_ms=float(np.median(trial)),
                           range_ms=[min(trial), max(trial)],
                           bytes=int(np.median(totals)), byte_range=[min(totals), max(totals)], prior_rows=sum(v["old"] for v in steps))
    return output


def execute(repo):
    start = perf_counter_ns()
    for folder in (cluster.HERE, aggregate.HERE, batch.HERE, two.HERE, one.HERE, previous.HERE):
        past = json.loads((folder/"results.json").read_bytes())
        if any(c.digest((folder/k).read_bytes()) != val for k, val in past["sources"].items()):
            raise ValueError("old source drift")
    data = harness.Data(repo)
    report = dict(input=data.meta, sources={k: c.digest((HERE/k).read_bytes()) for k in FILES})
    trained, logs, audit_data = {}, {}, {}
    for reverse in (False, True):
        trained[reverse], logs[reverse] = {}, {}
        for seed in h.SEEDS:
            setup, stages, models, x = harness.simulate(data, reverse, seed)
            trained[reverse][seed] = models
            logs[reverse][str(seed)] = dict(setup=setup, stages=stages)
            audit_data[reverse] = x
    mark = perf_counter_ns()
    tests = audit.tests(data, repo)
    finals = {}
    for reverse, key in ((False, "forward"), (True, "reverse")):
        serial = {seed: audit.inspect(data, audit_data[reverse], reverse, seed, trained[reverse][seed],
                        logs[reverse][str(seed)]["stages"]) for seed in h.SEEDS}
        evaluation, finals[reverse] = audit.evaluate(tests, trained[reverse], serial, reverse)
        report[key] = dict(trials=logs[reverse], panels=evaluation,
                           summary=summarize(logs[reverse], evaluation))
    report["arrival_order_changes"] = {arm: int((finals[False][arm] != finals[True][arm]).sum())
                                        for arm in p.ARMS}
    report.update(audit_ms=(perf_counter_ns()-mark)/1e6, elapsed_ms=(perf_counter_ns()-start)/1e6,
                  parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  max_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(execute(parser.parse_args().repo)).decode())
