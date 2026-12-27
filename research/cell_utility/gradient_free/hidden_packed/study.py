"""Contemporaneous, independently launched sessions and serial counterfactual checks."""
import argparse
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

import hybrid as h
from .. import clinc as c
from ..hidden_kernel import audit as metrics, kernel as k
from ..hidden_stream import audit as old, harness as prior
from . import audit, calibrate as cal, codec as q, harness, process

HERE = Path(__file__).parent
LOCK = "f015707f5247a1d924bf57ac8bd7968e923209022a194ad7c8967e1aeacff506"
FILES = ("freeze.json", "study.py", "audit.py", "process.py", "harness.py", "../hidden_kernel/audit.py",
         "../hidden_federated/wire.py", "../hidden_stream/trainer.py", "../hidden_stream/local.py")


def timing(rows):
    def stat(func):
        values = [func(r) for r in rows]
        return dict(median=float(np.median(values)), minimum=min(values), maximum=max(values))
    return dict(launch=stat(lambda r: r["setup"]["launch_ms"]),
                initial=stat(lambda r: r["steps"][0]["ms"]),
                additions=stat(lambda r: sum(v["ms"] for v in r["steps"][1:5])),
                withdrawal=stat(lambda r: r["steps"][-1]["ms"]),
                change_total=stat(lambda r: sum(v["ms"] for v in r["steps"][1:])),
                active=stat(lambda r: sum(v["ms"] for v in r["steps"])),
                training=stat(lambda r: sum(v["training_ms"] for v in r["steps"])),
                e2e=stat(lambda r: r["e2e_ms"]))


def execute(repo):
    start = perf_counter_ns()
    sources = {f: c.digest((HERE/f).read_bytes()) for f in FILES}
    locked = json.loads((HERE/"freeze.json").read_bytes())
    if sources["freeze.json"] != LOCK or cal.sources() != locked["sources"]:
        raise ValueError("packed calibration drift")
    choice = cal.choose(locked["candidates"])
    if choice != locked["winner"]:
        raise ValueError("selection drift")
    input_id, sigma2 = cal.source_config()
    data = prior.Data(repo)
    u, *_, identity = cal.parent.initial(data)
    if identity != locked["input"] or identity != input_id or sigma2 != locked["sigma2"]:
        raise ValueError("input drift")
    history = json.loads((HERE/"../hidden_stream/results.json").read_bytes())
    mark = perf_counter_ns()
    row = locked["candidates"][choice]
    config = q.Config(row["m"], row["bits"], sigma2, .1)
    linear = q.Config(0, 12, sigma2, 10.)
    centers = k.dictionary(u, config.m)
    raw_centers = q.center_packet(centers)
    packets = dict(unit=linear.serialize(b""), packed=config.serialize(raw_centers), replay_bp=b"")
    rebuild_ms = harness.ms(mark)
    if c.digest(raw_centers) != locked["geometry"][str(config.m)]["digest"]:
        raise ValueError("dictionary drift")
    report = dict(input=data.meta, sources=sources, rebuild_ms=rebuild_ms, order=[])
    models, records, checks, inputs = {}, {}, {}, {}
    directions = ((False, "forward"), (True, "reverse"))
    for _, key in directions:
        for table in (models, records, checks):
            table[key] = {arm: {} for arm in process.ARMS}
    for i, seed in enumerate(h.SEEDS):
        for reverse, key in (reversed(directions) if i % 2 else directions):
            start_at = (i+int(reverse)) % 3
            methods = process.ARMS[start_at:]+process.ARMS[:start_at]
            report["order"].append(dict(direction=key, seed=seed, methods=methods))
            for arm in methods:
                log, heads, raw, digests = harness.simulate(arm, seed, reverse, data, packets[arm])
                records[key][arm][str(seed)] = log
                models[key][arm][seed] = heads
                checks[key][arm][seed] = digests
                inputs[key] = raw
    mark = perf_counter_ns()
    panels = old.tests(data, repo)
    final = {}
    for reverse, key in directions:
        raw = inputs[key]
        methods = records[key]
        final[key] = {}
        predictions = {"replay_bp": audit.replay(raw, data.domains, reverse, panels,
                                       models[key]["replay_bp"], methods["replay_bp"])}
        evidence = {}
        for arm, cfg, center, packet in (("packed", config, centers, raw_centers),
                                         ("unit", linear, None, b"")):
            result, evidence[arm] = audit.kernels(raw, data.domains, reverse, cfg, q.Map.restore(cfg, packet),
                                      q.Map(cfg, center), panels, models[key][arm],
                                      methods[arm], checks[key][arm])
            predictions[arm] = result.pop("compressed")
            if arm == "packed":
                predictions.update(result)
        scored, gates = {tag: {} for tag in panels}, {}
        for name, forecast in predictions.items():
            final[key][name] = forecast["known"][:, 4]
            for tag, (_, y, groups) in panels.items():
                scored[tag][name] = metrics.score(forecast[tag], y, groups, tag, reverse,
                                                   history[key]["panels"][tag])
            gates[name] = [all(v[name][j]["delta"]["fresh_bp"] >= -.03 for v in scored.values())
                           for j in range(6)]
        summaries = {}
        for arm, trials in methods.items():
            rows = list(trials.values())
            summaries[arm] = dict(ms=timing(rows), verified=all(step["verified"] for log in rows
                                    for step in log["steps"]), under_limit=all(
                                    log["bytes"] < q.LIMIT for log in rows))
        report[key] = dict(trials=methods, panels=scored, gate=gates, summary=summaries,
                           diagnostics=evidence)
    report["arrival_order_changes"] = {
        arm: int((v != final["reverse"][arm]).sum()) for arm, v in final["forward"].items()}
    report.update(audit_ms=harness.ms(mark), elapsed_ms=harness.ms(start),
                  parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  max_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(execute(parser.parse_args().repo)).decode())
