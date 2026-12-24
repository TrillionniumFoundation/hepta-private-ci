"""Identical objective, identical first accepted target, cold and warm native clocks."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from ..amplitude import signals as s, optimizer as opt
from ..profile_edit import train as ref
from . import engine as en

HERE = Path(__file__).parent
FILES = ("PLAN.md", "engine.cpp", "engine.py", "study.py", "../profile_edit/results.json",
         "../profile_edit/groups.py", "../profile_edit/train.py", "../amplitude/signals.py",
         "../amplitude/optimizer.py", "../adaptive/adaptive.rs", "../../replay.rs")
TARGETS = (5407.748134030447, 5407.230716625589)
GATES = ("edit", "full", "reduced")
LINEAR = ("lag", "join", "expand")
CLOCKS = ("wall_ms", "cpu_ms")


def cache_input(batch):
    return np.ascontiguousarray(np.stack(batch.channels(), axis=1))


def summarize(records):
    return {k: dict(min=min(r[k] for r in records), median=float(np.median([r[k] for r in records])),
                    worst=max(r[k] for r in records)) for k in CLOCKS}


def native_check(dll, batch, x, y):
    rng = np.random.default_rng(425)
    errors = {k: 0. for k in ("objective", "gradient", "head")}
    with en.Engine(dll) as app:
        app.add(x, y)
        app.start(False)
        for reduced in (False, True):
            probe = rng.normal(size=320 if reduced else 385)*.2
            a = app.evaluate(probe)
            b = opt.backprop(batch, y, probe, reduced)
            for k, left, right in zip(errors, a, b, strict=True):
                errors[k] = max(errors[k], float(np.max(np.abs(left-right))))
    s.check(max(errors.values()) < 1e-7)
    reference = ref.direct(batch, y, True, True, resolve=True)
    # Diagnostic full sweep, even when production comparison would already have stopped.
    model, record = en.fit(dll, x, y, "edit", -1.)
    s.check(np.max(np.abs(reference.gate.ravel()-model[:320])) < 1e-7
            and np.max(np.abs(reference.w-model[320:])) < 1e-7
            and abs(record["objective"]-reference.report["loss"]) < 1e-6)
    return dict(errors=errors, full_gate_gap=float(np.max(np.abs(reference.gate.ravel()-model[:320]))),
                full_head_gap=float(np.max(np.abs(reference.w-model[320:]))),
                full_loss_gap=abs(record["objective"]-reference.report["loss"]), full=record)


def add_source(dll, x, y, theta, spans):
    cuts = np.cumsum([0]+spans)
    records = []
    maxgap = 0.
    for _ in range(5):
        sizes, times, heads = [], [], []
        with en.Engine(dll) as app:
            for left, right in zip(cuts[:-1], cuts[1:], strict=True):
                start = en.mark()
                app.add(x[left:right], y[left:right])
                built = en.duration(start)
                mark = en.mark()
                heads.append(app.frozen(theta))
                times.append(dict(cache=built, merge=en.duration(mark)))
                sizes.append(app.stats()["array_bytes"])
        for i, stop in enumerate(cuts[1:]):
            with en.Engine(dll) as fresh:
                mark = en.mark()
                fresh.add(x[:stop], y[:stop])
                head = fresh.frozen(theta)
                times[i]["fresh"] = en.duration(mark)
                maxgap = max(maxgap, float(np.max(np.abs(heads[i]-head))))
            batch = opt.Inputs(*(x[:stop, i] for i in range(4)))
            z = opt.augment(batch.transform(theta.reshape(64, 5))[0])
            maxgap = max(maxgap, float(np.max(np.abs(heads[i]-opt.ridge(z, y[:stop])))))
        records.append(times)
    s.check(maxgap < 1e-7)
    return dict(max_weight_gap=maxgap, bytes=sizes, spans=spans, stages=[
        {tag: summarize([trial[i][tag] for trial in records]) for tag in ("cache", "merge", "fresh")}
        for i in range(len(spans))])


def profile(dll, batch, y, spans):
    x = cache_input(batch)
    check = native_check(dll, batch, x, y)
    measures, models = {}, {}
    for k, target in enumerate(TARGETS):
        print("Independent common objective", k+1, file=sys.stderr)
        trials = {tag: [] for tag in GATES+LINEAR}
        winners = {}
        for rep in range(5):
            order = GATES+LINEAR
            shift = (rep+k) % len(order)
            for name in order[shift:]+order[:shift]:
                if name in GATES:
                    model, result = en.fit(dll, x, y, name, target)
                    actual = opt.objective(batch, y, model[:320].reshape(64, 5), model[320:])
                else:
                    model, result = en.linear(dll, x, y, name)
                    basis = opt.augment(batch.previous) if name == "lag" else batch.wide(name == "expand")
                    actual = opt.fixed(basis, y)[1]
                s.check(abs(actual-result["objective"]) < 1e-6)
                if name in winners:
                    s.check(np.max(np.abs(model-winners[name])) < 1e-7)
                else:
                    winners[name] = model
                trials[name].append(result)
        detail = {}
        for name, records in trials.items():
            record = records[0]
            stats = {}
            for field in (("cache", "cold", "warm") if name in GATES else ("timing",)):
                stats[field] = summarize([item[field] for item in records])
            detail[name] = dict(record, **stats)
        hit = [arm for arm in GATES[1:] if detail[arm]["reached"]]
        speed = {}
        for phase in ("cold", "warm"):
            speed[phase] = bool(hit) and detail["edit"]["reached"] and all(
                detail["edit"][phase][key]["median"] < detail[arm][phase][key]["median"]
                for arm in hit for key in CLOCKS)
        name = ("primary", "strict")[k]
        measures[name] = dict(methods=detail, threshold=target, reached_by_bp=hit, faster=speed)
        models[name] = winners
    incremental = add_source(dll, x, y, models["primary"]["edit"][:320], spans)
    return models, dict(audit=check, measures=measures, incremental=incremental)


def score(models, y, keys, batch, replay):
    unique, ids, n = np.unique(keys, return_inverse=True, return_counts=True)
    rng = np.random.default_rng(24122612)
    draws = rng.integers(0, len(unique), (4000, len(unique)))
    weights = np.zeros_like(draws, dtype=float)
    np.add.at(weights, (np.arange(len(draws))[:, None], draws), 1.)
    weights = np.vstack((np.ones(len(unique)), weights))
    pos = weights @ np.bincount(ids, weights=y)
    size = weights @ n
    results = {}
    for level, arms in models.items():
        rates = {}
        for name, model in arms.items():
            if name in GATES:
                h, _ = batch.transform(model[:320].reshape(64, 5))
                w = model[320:]
                if name == "edit" and level == "primary":
                    checked = s.replay(replay, h, w)
            else:
                h = batch.previous if name == "lag" else batch.wide(name == "expand")[:, :-1]
                w = model
            success = ((h @ w[:-1]+w[-1])*(2*y-1)) > 0.
            total = np.bincount(ids, weights=success)
            tp = weights @ np.bincount(ids, weights=success*y)
            hit = weights @ total
            rates[name] = np.vstack((hit/size, .5*(tp/pos+(hit-tp)/(size-pos)), weights @ (total/n)/len(n)))
        panel = {}
        for name, items in rates.items():
            gap = rates["edit"]-items
            panel[name] = {tag: dict(rate=float(values[0]), edit_minus=float(difference[0]),
                                     interval=np.quantile(difference[1:], [.025, .975]).tolist())
                           for tag, values, difference in zip(("hit","balanced","macro"), items, gap, strict=True)}
        quality = all(item["edit_minus"] >= -.01 for arm in GATES[1:] for item in panel[arm].values())
        results[level] = dict(quality=quality, scores=panel)
    return dict(results, native=checked, tasks=len(n), rows=len(y))


def run(archive, folder, binaries):
    start = en.mark()
    previous = json.loads((HERE/"../profile_edit/results.json").read_bytes())["training"]
    s.check(TARGETS == (previous["old"], previous["updated"]))
    with en.compile_engine() as (dll, build):
        seq, y, keys, spans = s.source(archive)
        edges = s.earlier.edge_map(seq)
        views, initial = s.signals(binaries/"adaptive", seq, edges, "train")
        inputs = opt.Inputs.from_views(views, s.MAIN)
        del seq, views
        models, train = profile(dll, inputs, (2*y-1).astype(float), spans)
        del inputs
    panels = {}
    for teacher in ("o4", "gpt"):
        print("Checking", teacher, file=sys.stderr)
        seq, y, tasks = s.target(folder, teacher)
        s.check(not set(tasks) & set(keys))
        views, meta = s.signals(binaries/"adaptive", seq, edges, teacher)
        inputs = opt.Inputs.from_views(views, s.MAIN)
        panels[teacher] = dict(score(models, y, tasks, inputs, binaries/"replay"), rust_ms=meta["native_ms"])
        del seq, views, inputs
    passed = train["measures"]["primary"]["faster"]["cold"] and all(
        v["primary"]["quality"] for v in panels.values())
    return dict(build=build, report=train, panels=panels, passed=passed, train_rust_ms=initial["native_ms"],
                total=en.duration(start), peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES},
                binaries={k:sha256((binaries/k).read_bytes()).hexdigest() for k in ("adaptive","replay")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, allow_nan=False, default=lambda x:x.item()))
