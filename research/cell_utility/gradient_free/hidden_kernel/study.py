"""Frozen calibrations, four live owners, one solver, and independent stream audit."""
import argparse
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

import hybrid as h
from .. import clinc as c
from ..hidden_stream import audit as prior_audit, harness as prior_data
from . import audit, calibrate as cal, harness, kernel as k, protocol as q

HERE = Path(__file__).parent
FILES = ("freeze.json", "study.py", "audit.py", "protocol.py", "harness.py", "trainer.py",
         "worker.py", "../hidden_federated/wire.py", "../hidden_clustering/run_workers.py")
LOCK = "8418725c5448ae9774b2c420024913d6da7589ed4c6139512b06ea722d7fdd0c"


def summarize(name, trials, panels, feature_bytes, freeze):
    stages = []
    for stage in range(6):
        items = [run["stages"][stage]["stats"][name] for run in trials.values()]
        first = items[0]
        if any(first[key] != row[key] for key in ("traffic", "cache", "total", "head") for row in items):
            raise ValueError("variable task traffic")
        traffic = first["traffic"]
        stages.append(dict(bytes=traffic["down"]+traffic["up"], calls=traffic["exchanges"],
                           ms=float(np.median([r["ms"] for r in items])),
                           solve_ms=float(np.median([r["solve_ms"] for r in items])),
                           verified=all(v["verified"] for v in items),
                           both=all(panel[name][stage]["delta"]["fresh_bp"] >= -.03
                                    for panel in panels.values()),
                           cache=first["cache"], total=first["total"], head=first["head"]))
    elapsed = [sum(item["stats"][name]["ms"] for item in trial["stages"]) for trial in trials.values()]
    med = float(np.median(elapsed))
    one_time = freeze["split_ms"]+freeze["arms"][name]["calibration_ms"]
    return dict(steps=stages, median_ms=med, range_ms=[min(elapsed), max(elapsed)],
                bytes=sum(v["bytes"] for v in stages), mapping=feature_bytes,
                prototype_bytes=q.prototype_bytes(name), one_time_ms=one_time,
                initial_calibrated_ms=one_time+stages[0]["ms"],
                full_calibrated_ms=one_time+med, all_ok=all(s["verified"] for s in stages),
                passed=sum(s["both"] for s in stages))


def execute(repo):
    start = perf_counter_ns()
    sources = {f: c.digest((HERE/f).read_bytes()) for f in FILES}
    if sources["freeze.json"] != LOCK:
        raise ValueError("different calibration")
    freeze = json.loads((HERE/"freeze.json").read_bytes())
    options = cal.options(freeze)
    history = json.loads((HERE/"../hidden_stream/results.json").read_bytes())
    for f, digest in history["sources"].items():
        if c.digest((HERE/"../hidden_stream"/f).read_bytes()) != digest:
            raise ValueError("historical reference drift")
    data = prior_data.Data(repo)
    for key, value in history["input"].items():
        if key != "prepare_ms" and value != data.meta[key]:
            raise ValueError("input drift")
    u, *_, identity = cal.initial(data)
    if identity != freeze["input"]:
        raise ValueError("calibration drift")
    centers, geometry = {}, {}
    for name in k.ARMS:
        if "nys" in name:
            mark = perf_counter_ns()
            centers[name] = k.dictionary(u, k.basis(name))
            geometry[name] = cal.duration(mark)
            if c.digest(centers[name].tobytes()) != freeze["arms"][name]["prototypes"]:
                raise ValueError("prototype drift")
    config = q.encode(options, centers)
    output = dict(input=data.meta, sources=sources, rebuild_dictionary_ms=geometry)
    models, records, inputs = {}, {}, {}
    directions = ((False, "forward"), (True, "reverse"))
    for reverse, key in directions:
        models[key], records[key] = {}, {}
        for seed in h.SEEDS:
            trial, heads, x = harness.simulate(data, seed, reverse, config)
            records[key][str(seed)], models[key][seed], inputs[key] = trial, heads, x
    mark = perf_counter_ns()
    panels = prior_audit.tests(data, repo)
    finals = {}
    for reverse, key in directions:
        report = {tag: {} for tag in panels}
        summary, finals[key] = {}, {}
        for arm in k.ARMS:
            forecast, storage = audit.inspect(inputs[key], data.domains, reverse, arm, options[arm],
                                             centers, records[key], models[key], panels)
            for tag, (_, y, groups) in panels.items():
                report[tag][arm] = audit.score(forecast[tag], y, groups, tag, reverse,
                                               history[key]["panels"][tag])
            finals[key][arm] = forecast["known"][:, 4]
            summary[arm] = summarize(arm, records[key], report, storage, freeze)
        output[key] = dict(trials=records[key], panels=report, summary=summary)
    output["arrival_order_changes"] = {
        arm: int((finals["forward"][arm] != finals["reverse"][arm]).sum()) for arm in k.ARMS}
    output.update(audit_ms=cal.duration(mark), elapsed_ms=cal.duration(start),
                  parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  max_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(execute(parser.parse_args().repo)).decode())
