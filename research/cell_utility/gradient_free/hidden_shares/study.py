"""Two membership allocations, two arrival orders, five splits and four withdrawals."""
import argparse
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

import hybrid as h
from .. import clinc as c
from ..hidden_kernel import kernel as k
from ..hidden_packed import calibrate as cal, codec as q, study as frozen
from ..hidden_stream import harness as original, audit as old
from . import shares as s, audit, harness

HERE = Path(__file__).parent
FILES = ("PLAN.md", "shares.py", "audit.py", "study.py", "harness.py", "process.py",
         "../hidden_packed/freeze.json", "../hidden_packed/study.py",
         "../hidden_packed/results.json", "../hidden_kernel/audit.py", "../hidden_federated/wire.py",
         "../hidden_stream/protocol.py", "../hidden_stream/harness.py", "../hidden_stream/audit.py")


def initial(repo):
    record = json.loads((HERE/"../hidden_packed/freeze.json").read_bytes())
    if (c.digest((HERE/"../hidden_packed/freeze.json").read_bytes()) != frozen.LOCK
            or record["sources"] != cal.sources() or cal.choose(record["candidates"]) != record["winner"]):
        raise ValueError("incorrect packed selection")
    choice = record["candidates"][record["winner"]]
    data = original.Data(repo)
    u, *_, identity = cal.parent.initial(data)
    expected, sigma2 = cal.source_config()
    if identity != expected or identity != record["input"] or sigma2 != record["sigma2"]:
        raise ValueError("different initial input")
    cfg = q.Config(choice["m"], choice["bits"], sigma2, .1)
    packet = q.center_packet(k.dictionary(u, cfg.m))
    if c.digest(packet) != record["geometry"][str(cfg.m)]["digest"]:
        raise ValueError("dictionary mismatch")
    return data, cfg, packet


def score(arms, test, direction, history):
    report = {tag: {} for tag in test}
    gates = {}
    for arm in arms[h.SEEDS[0]]:
        for tag, (_, y, groups) in test.items():
            forecast = np.array([arms[seed][arm][tag] for seed in h.SEEDS])
            accuracies = old.accuracies(forecast, y, groups)
            stages = []
            for j, (live, _, gone) in enumerate(s.schedule(direction)):
                ids = sorted({t for t, member in live}) if tag == "known" else list(range(len(groups)))
                vals = accuracies[:, j, ids].mean(axis=1)
                entry = dict(macro=float(vals.mean()), minimum=float(vals.min()), maximum=float(vals.max()))
                if not gone:
                    entry["delta_bp"] = entry["macro"]-history[tag]["fresh_bp"][j]["macro"]
                else:
                    change = accuracies[:, j, ids]-accuracies[:, j-1, ids]
                    entry["delta"] = float(change.mean())
                    entry["worst_task"] = float(change.mean(axis=0).min())
                stages.append(entry)
            report[tag][arm] = stages
        gates[arm] = [all(panel[arm][j]["delta_bp"] >= -.03 for panel in report.values())
                      for j in range(5)]
    return report, gates


def summarize(trials):
    rows = list(trials.values())
    def median(fn):
        return float(np.median([fn(v) for v in rows]))
    stage_times = [median(lambda v: v["steps"][j]["ms"]) for j in range(9)]
    return dict(verified=all(v["verified"] for record in rows for v in record["steps"]),
                under_limit=all(r["bytes"] < q.LIMIT for r in rows),
                launch_ms=median(lambda r: r["launch_ms"]), e2e_ms=median(lambda r: r["e2e_ms"]),
                training_ms=median(lambda r: sum(v["training_ms"] for v in r["steps"])),
                additions_ms=median(lambda r: sum(v["ms"] for v in r["steps"][1:5])),
                withdrawal_ms=median(lambda r: sum(v["ms"] for v in r["steps"][5:])),
                stages_ms=stage_times)


def execute(repo):
    start = perf_counter_ns()
    data, cfg, packet = initial(repo)
    config = cfg.serialize(packet)
    history = json.loads((HERE/"../hidden_stream/results.json").read_bytes())
    methods = ("balanced", "skewed")
    directions = ("forward", "reverse")
    report = dict(input=data.meta, preparation_ms=harness.ms(start),
                  sources={f: c.digest((HERE/f).read_bytes()) for f in FILES})
    traces = {}
    for i, seed in enumerate(h.SEEDS):
        for skew in (bool(i % 2), not bool(i % 2)):
            for reverse in (bool(i % 2), not bool(i % 2)):
                traces[skew, reverse, seed] = harness.simulate(seed, reverse, skew, data, cfg, config)
    begin = perf_counter_ns()
    feature = q.Map.restore(cfg, packet)
    test = {tag: (feature.transform(x), y, groups)
            for tag, (x, y, groups) in old.tests(data, repo).items()}
    for skew, name in enumerate(methods):
        result = {}
        order = {}
        for reverse, direction in enumerate(directions):
            logs, predictions = {}, {}
            for seed in h.SEEDS:
                log, x, models, checks, indices = traces[skew, reverse, seed]
                predictions[seed] = audit.inspect(reverse, x, indices, data.domains, feature,
                                                  test, models, checks, log["steps"])
                logs[str(seed)] = log
            panels, gates = score(predictions, test, reverse, history[direction]["panels"])
            result[direction] = dict(trials=logs, panels=panels, gate=gates, summary=summarize(logs))
            order[reverse] = np.array([predictions[seed]["shares"]["known"][4:] for seed in h.SEEDS])
        result["common_state_changes"] = int(np.sum(order[0] != order[1]))
        report[name] = result
    report.update(audit_ms=harness.ms(begin), elapsed_ms=harness.ms(start),
                  parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  max_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(execute(parser.parse_args().repo)).decode())
