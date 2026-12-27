"""Fixed Rust amplitudes, two exact conditional updates, and matched neural-gate BP."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

from . import optimizer as opt
from .signals import HERE, MAIN, STATES, Q, check, earlier, ms, replay, root, signals, source, target

FILES = ("PLAN.md", "signals.py", "study.py", "optimizer.py", "../adaptive/compare.py",
         "../adaptive/adaptive.rs", "../adaptive/results.json", "../../prefix.py", "../../moments.py",
         "../../transfer_domain/freeze.py", "../../transfer_domain/score.py",
         "../../transfer_domain/visibility.py", "../../replay.rs")
RATES = ("hit", "balanced", "macro")
LINEAR = ("join", "expand")


def fixed(z, y):
    times = []
    for _ in range(3):
        start = perf_counter_ns()
        w, loss = opt.fixed(z, y)
        times.append(ms(start))
    return w, dict(ms=float(np.median(times)), loss=loss, parameters=len(w))


def train(values, y, spans):
    signed = (2*y-1).astype(float)
    report = dict(fixed={}, gates={})
    models = {}
    for name, ticks in values.items():
        z = opt.augment(ticks/Q)
        w, info = fixed(z, signed)
        info.update(opt.verify_integer(ticks, signed, spans, w))
        report["fixed"][name] = info
        models[name] = w
    for mode in STATES:
        print("Gate", mode, file=sys.stderr, flush=True)
        batch = opt.Inputs.from_views(values, mode)
        group, detail = opt.timed(batch, signed)
        for arm in LINEAR:
            started = []
            for _ in range(3):
                mark = perf_counter_ns()
                z = batch.wide(arm == "expand")
                w, loss = opt.fixed(z, signed)
                started.append(ms(mark))
            group[arm] = w
            detail[arm] = dict(ms=float(np.median(started)), loss=loss, parameters=len(w))
        models["gate_"+mode] = group
        report["gates"][mode] = detail
    return report, models


def correct(x, y, w):
    return ((x @ w[:-1]+w[-1])*(2*y-1)) > 0.


def comparisons(labels, tasks, methods):
    groups, ids, n = np.unique(tasks, return_inverse=True, return_counts=True)
    cnt = np.bincount(ids, weights=labels, minlength=len(groups))
    rng = np.random.default_rng(24122612)
    draws = rng.integers(0, len(groups), size=(4000, len(groups)))
    weights = np.zeros_like(draws, dtype=float)
    np.add.at(weights, (np.arange(len(draws))[:, None], draws), 1.)
    weights = np.vstack((np.ones(len(groups)), weights))
    pos, neg = weights @ cnt, weights @ (n-cnt)
    check(np.min(pos) > 0 and np.min(neg) > 0)
    scores, rates = {}, {}
    for name, ok in methods.items():
        total = np.bincount(ids, weights=ok, minlength=len(groups))
        good = np.bincount(ids, weights=ok*labels, minlength=len(groups))
        hit, tp = weights @ total, weights @ good
        arr = np.stack((hit/(pos+neg), .5*(tp/pos+(hit-tp)/neg), weights @ (total/n)/len(groups)))
        scores[name] = arr
        rates[name] = {k: float(arr[i, 0]) for i, k in enumerate(RATES)}
    main = MAIN+"-direct"
    arms = {MAIN: [MAIN+"_mask", "raw", "lag", "ema", "trace", "home", "learned", "ring_home"],
            main: [MAIN+"-"+k for k in (*opt.METHODS[1:], *LINEAR)]
            +[k+"-direct" for k in STATES if k != MAIN]+["raw", "lag", "ema", MAIN]}
    paired = {}
    for start, controls in arms.items():
        paired[start] = {}
        for other in controls:
            gaps = scores[start]-scores[other]
            paired[start][other] = {name: dict(gap=float(row[0]), interval=np.quantile(row[1:], [.025,.975]).tolist())
                                    for name, row in zip(RATES, gaps, strict=True)}
    passed = all(paired[MAIN][control][metric]["gap"] >= 0 for control in (MAIN+"_mask","raw","lag","ema")
                 for metric in RATES) and paired[MAIN][MAIN+"_mask"]["balanced"]["interval"][0] > 0
    competitive = all(paired[main][MAIN+"-"+method][metric]["gap"] >= -.01
                      for method in opt.METHODS[1:] for metric in RATES)
    return dict(tasks=len(groups), scores=rates, paired=paired, amplitude_pass=bool(passed),
                gate_metric_pass=bool(competitive))


def panel(values, y, keys, models, binary, teacher):
    methods, native = {}, {}
    started = perf_counter_ns()
    previous = json.loads((HERE/"../adaptive/results.json").read_bytes())["panels"][teacher]["stats"]
    differences = {}
    for k, ticks in values.items():
        x = ticks/Q
        methods[k] = correct(x, y, models[k])
        old = k.removesuffix("_mask")
        if old in ("raw", "priority") or k.endswith("_mask"):
            differences[k] = int(methods[k].sum())-previous[old]["hit"]
    elapsed = 0.
    for state in STATES:
        dataset = opt.Inputs.from_views(values, state)
        group = models["gate_"+state]
        for arm, model in group.items():
            name = state+"-"+arm
            if arm in LINEAR:
                methods[name] = correct(dataset.wide(arm == "expand")[:, :-1], y, model)
            else:
                x, _ = dataset.transform(model.gate)
                methods[name] = correct(x, y, model.weights)
                if state == MAIN:
                    mark = perf_counter_ns()
                    native[name] = replay(binary, x, model.weights)
                    elapsed += ms(mark)
    evaluation = ms(started)
    return dict(comparisons(y, keys, methods), n=len(y), calls=int(y.sum()), native=native,
                native_ms=elapsed, evaluation_ms=evaluation, previous_fixed_hit_delta=differences)


def run(archive, folder, binaries):
    start = perf_counter_ns()
    tick = binaries/"adaptive"
    seq, y, keys, spans = source(archive)
    edges = earlier.edge_map(seq)
    check(root(edges) == json.loads((HERE/"../adaptive/results.json").read_bytes())["edge_inventory"])
    views, checks = signals(tick, seq, edges, "train")
    report, models = train(views, y, spans)
    report.update(train_inputs=checks, spans=spans, train_tasks=len(set(keys)))
    taskset = set(keys)
    del views, seq, y, keys
    panels = {}
    for teacher in ("o4", "gpt"):
        print("Evaluation", teacher, file=sys.stderr, flush=True)
        seq, y, keys = target(folder, teacher)
        check(not (set(keys) & taskset))
        v, audit = signals(tick, seq, edges, teacher)
        panels[teacher] = dict(panel(v, y, keys, models, binaries/"replay", teacher), inputs=audit)
        del seq, y, keys, v
    train_main = report["gates"][MAIN]
    primary = dict(amplitude=all(p["amplitude_pass"] for p in panels.values()),
                   bp_quality=all(p["gate_metric_pass"] for p in panels.values()),
                   bp_objective=all(train_main["direct"]["loss"] <= 1.01*train_main[k]["loss"]
                                    for k in opt.METHODS[1:]),
                   bp_time=all(train_main["direct"]["ms"] < train_main[k]["ms"] for k in opt.METHODS[1:]))
    primary["substitution"] = all(primary[k] for k in ("bp_quality", "bp_objective", "bp_time"))
    return dict(panels=panels, training=report, primary=primary, total_ms=ms(start),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES},
                binaries={k: sha256((binaries/k).read_bytes()).hexdigest() for k in ("adaptive", "replay")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, allow_nan=False,
                         default=lambda x: x.item()))
