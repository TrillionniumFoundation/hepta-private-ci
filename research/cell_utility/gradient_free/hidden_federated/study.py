"""Measure application-level CPU IPC and compare four-worker training with frozen serial fits."""
import argparse
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

import hybrid as h
from .. import clinc as c
from ..hidden_fit import projection as p
from ..hidden_transfer import corpus, study as transfer
from . import wire, server, verify

HERE = Path(__file__).parent
HISTORY = HERE.parent/"hidden_transfer"
METHODS = ("projection", "bp", "full", "sync_bp", "short", "sparse", "local_bp")
CLIENTS = 4


def prepare(repo, frozen):
    if transfer.source_digests() != frozen["sources"]:
        raise ValueError("transfer code drift")
    raw = corpus.read(repo, "train")
    rows, _ = corpus.parse(raw)
    labels, held, partition = corpus.partition(rows)
    selected = corpus.select(rows, labels, held, False)
    train = [text for text, _ in selected]
    y = np.eye(10)[[labels[name] for _, name in selected]]
    state, x = c.fit_features(train, y)
    if (frozen["features"] != c.feature_digest(state) or frozen["split"] != partition
            or frozen["raw_sha256"] != c.digest(raw) or x.shape != (6076, wire.D)):
        raise ValueError("different frozen training inputs")
    return x, y, state, train, labels, held


def run_method(pool, x, y, shards, method, seed):
    pool.reset()
    start = perf_counter_ns()
    if method == "projection":
        model, trace = p.train(x, y, seed)
    elif method == "bp":
        model, trace = c.endpoint(x, y, seed, method), None
    elif method in server.P_MODES:
        model, trace = server.project(pool, x, y, shards, method, seed)
    else:
        model, trace = server.gradients(pool, len(x), list(map(len, shards)), method, seed)
    elapsed = p.elapsed(start)
    traffic = dict(pool.traffic)
    if traffic != server.budget(method, len(x), len(shards)):
        raise ArithmeticError("frame count mismatch")
    b, w = model
    z = h.hidden(x, b)
    stats = dict(model_ms=elapsed, traffic=traffic, loss=h.loss(z, y, b, w))
    if method in server.P_MODES:
        index = trace["selected"]
        step, scale, loss, _ = trace["candidates"][index]
        if abs(stats["loss"]-loss) >= 1e-9:
            raise ArithmeticError("wrong distributed objective")
        stats.update(selected=index, step=step, scale=scale, code_ms=trace["code_ms"],
                     surrogate_increases=int((np.diff(trace["surrogate"]) > 1e-11).sum()))
    elif method == "projection":
        stats["selected"] = trace["selected"]
    return model, stats, trace


def measure(x, y, frozen):
    shards = [np.arange(i, len(x), CLIENTS) for i in range(CLIENTS)]
    models, records, traces = {}, {}, {}
    start = perf_counter_ns()
    with wire.Pool(CLIENTS) as pool:
        launch, hello = p.elapsed(start), pool.traffic.copy()
        pool.reset()
        start = perf_counter_ns()
        pool.install(x, y, shards)
        install, initial = p.elapsed(start), pool.traffic.copy()
        for seed in h.SEEDS:
            models[seed], traces[seed], stats = {}, {}, {}
            order = np.random.default_rng(16100+seed).permutation(METHODS).tolist()
            for method in order:
                model, stats[method], trace = run_method(pool, x, y, shards, method, seed)
                models[seed][method] = model
                if method in ("projection", "bp"):
                    if c.model_hash(model) != frozen["models"][str(seed)][method]:
                        raise ArithmeticError("wrong serial model")
                if method in ("full", "sync_bp"):
                    traces[seed][method] = trace
            records[str(seed)] = dict(order=order, stats=stats)
    clocks = dict(worker_start_ms=launch, bootstrap=hello, install_ms=install, initial=initial)
    return models, traces, records, clocks


def check(x, y, traces, records):
    take = np.random.default_rng(16101).choice(len(x), 128, replace=False)
    keep = np.ones(len(x), dtype=bool)
    keep[take] = False
    for seed in h.SEEDS:
        record = records[str(seed)]
        record["withdraw"] = server.assign_change(x, y, seed, keep)
        record["projection"] = verify.projection(x, y, seed, traces[seed]["full"],
                                                record["stats"]["projection"]["selected"])
        record["sync_bp"] = verify.gradients(x, y, seed, traces[seed]["sync_bp"])


def summary(records, panels):
    output = {}
    for key in METHODS:
        stats = [records[str(seed)]["stats"][key] for seed in h.SEEDS]
        timings = [item["model_ms"] for item in stats]
        traffic = stats[0]["traffic"]
        if any(v["traffic"] != traffic for v in stats):
            raise ArithmeticError("variable frame accounting")
        total = traffic["up"]+traffic["down"]
        one = CLIENTS*2*(wire.HEAD.size+8*wire.WEIGHTS)
        output[key] = dict(model_ms=float(np.median(timings)), min_ms=min(timings), max_ms=max(timings),
                           bytes=total, traffic=traffic, equivalent_bp_rounds=total/one,
                           fit=float(np.mean([s["loss"] for s in stats])),
                           both_accuracies=all(p["scores"][key]["delta_bp"] >= -.03 for p in panels.values()))
    numerical = all(v["projection"]["passed"] and v["sync_bp"]["passed"] for v in records.values())
    same_actions = all(panel["comparisons"][tag]["total"] == 0 for panel in panels.values()
                       for tag in ("full", "sync_bp"))
    return dict(methods=output, exact_checks=numerical and same_actions)


def run(repo):
    overall = perf_counter_ns()
    identity = json.loads((HISTORY/"freeze.json").read_bytes())["identity"]
    scored = json.loads((HISTORY/"results.json").read_bytes())
    start = perf_counter_ns()
    x, y, state, texts, labels, held = prepare(repo, identity)
    prep_ms = p.elapsed(start)
    models, traces, records, clocks = measure(x, y, identity)
    start = perf_counter_ns()
    check(x, y, traces, records)
    raw = corpus.read(repo, "test")
    if c.digest(raw) != scored["test_sha256"]:
        raise ValueError("different SLURP test data")
    test, _ = corpus.parse(raw)
    templates = c.Templates(texts)
    panels = {tag: verify.panel(test, labels, held, templates, state, models, scored["results"][tag], novel)
              for tag, novel in (("novel", True), ("known", False))}
    check_ms = p.elapsed(start)
    files = ("PLAN.md", "server.py", "wire.py", "worker.py", "study.py", "verify.py",
             "../hidden_transfer/freeze.json", "../hidden_transfer/results.json",
             "../hidden_fit/projection.py", "../hidden_transfer/study.py",
             "../hidden_transfer/corpus.py", "../g1.py", "../clinc.py", "../../hybrid.py")
    info = [{k: item[k] for k in ("internal_api", "num_threads", "version")}
            for item in threadpool_info()]
    if any(t["num_threads"] != 1 for t in info):
        raise RuntimeError("coordinator thread budget")
    return dict(clients=CLIENTS, rows=len(x), preparation_ms=prep_ms, setup=clocks,
                records=records, panels=panels, summary=summary(records, panels),
                check_ms=check_ms, experiment_ms=p.elapsed(overall), threads=info,
                sources={name: c.digest((HERE/name).read_bytes()) for name in files},
                peak_parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                max_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.repo)).decode())
