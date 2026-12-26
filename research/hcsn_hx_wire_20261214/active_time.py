"""Retrospective development-quality clocks. See ACTIVE_TIME_ZH.md."""

from pathlib import Path
from time import perf_counter, thread_time
import json

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import softmax
from threadpoolctl import threadpool_limits

from active_edit import Native, bench, exp, forward, paired_design, readout


TARGETS = ("accuracy", "train_ce", "raw_ce", "scale_floor")
SLACK = (0.0, 0.01, 0.02)


def stamp():
    return np.array([perf_counter(), thread_time()])


def scale(logits, y):
    return float(minimize_scalar(lambda s: exp.ce(s * logits, y),
                                 bounds=(0, 100), method="bounded").x)


def stats(dev, labels, train_scale):
    # The development-set scalar is discarded immediately. Its objective
    # value is solely an optimistic sensitivity check on scale mismatch.
    floor_scale = scale(dev, labels)
    return dict(acc=float(np.mean(dev.argmax(1)==labels)),
                raw_ce=exp.ce(dev, labels),
                train_scale=train_scale,
                train_ce=exp.ce(dev*train_scale, labels),
                scale_floor=exp.ce(dev*floor_scale, labels))


def train_direct(engine, data):
    (x, y, _), (v, labels, _), (test, _, _) = data
    start = stamp()
    Y = np.eye(10)[y]
    p, F, _ = paired_design(engine, x, Y)
    p["out"], p["bias"] = readout(F, Y, 0.002, "lda")
    train_factor = scale(F @ p["out"] + p["bias"], y)
    dev = forward(engine, p, v)[0]
    test_logits = forward(engine, p, test)[0]
    _ = train_factor*test_logits
    record = stats(dev, labels, train_factor)
    wall, thread = stamp()-start
    record.update(s=float(wall), cpu=float(thread))
    return record


def train_adam(engine, data, seed):
    (x, y, _), (v, labels, _), _ = data
    start = tick = stamp()
    p = bench.initial(x.shape[-1], seed)
    rng = np.random.default_rng(1000+seed)
    mom, vel = [{k: np.zeros_like(a) for k, a in p.items()} for _ in range(2)]
    step = 0
    training = np.zeros(2)
    trace = []
    for epoch in range(1, 31):
        order = rng.permutation(len(y))
        for i in range(0, len(y), 48):
            idx = order[i:i+48]
            logits, tape, _ = forward(engine, p, x[idx])
            dy = softmax(logits, axis=1)
            dy[np.arange(len(idx)), y[idx]] -= 1
            grads = bench.backward(engine, p, tape, dy / len(idx))
            step += 1
            exp.adam(p, grads, mom, vel, step)
        training += stamp()-tick
        # No measured outcome affects this optimizer or its 30-epoch horizon.
        train_factor = scale(forward(engine, p, x)[0], y)
        dev = forward(engine, p, v)[0]
        record = stats(dev, labels, train_factor)
        wall, cpu = stamp()-start
        trace.append(dict(record, epoch=epoch, update=step, s=float(training[0]),
                          cpu=float(training[1]), observed_s=float(wall), observed_cpu=float(cpu)))
        tick = stamp()
    return trace


def first_passage(block, tolerance, metric):
    target = block["direct"]
    for point in block["adam"]:
        if point["acc"] + tolerance + 1e-12 < target["acc"]:
            continue
        if metric != "accuracy" and point[metric] > target[metric]+1e-12:
            continue
        break
    else:
        point = None
    entry = point if point is not None else block["adam"][-1]
    return dict(seed=block["seed"], censored=point is None,
                epoch=entry["epoch"] if point else None,
                training_s=entry["s"], observed_s=entry["observed_s"],
                ratio=entry["s"]/target["s"], cpu_ratio=entry["cpu"]/target["cpu"])


def summarize(blocks):
    summaries = {}
    for metric in TARGETS:
        groups = []
        for delta in SLACK:
            records = [first_passage(b, delta, metric) for b in blocks]
            hits = [r for r in records if not r["censored"]]
            groups.append(dict(slack=delta, events=records,
                               reached=len(hits), right_censored=len(blocks)-len(hits),
                               median_hit_epoch=float(np.median([r["epoch"] for r in hits])) if hits else None,
                               median_hit_ratio=float(np.median([r["ratio"] for r in hits])) if hits else None,
                               median_ratio_lower=float(np.median([r["ratio"] for r in records])),
                               median_cpu_lower=float(np.median([r["cpu_ratio"] for r in records])),
                               earlier_adam=sum(r["ratio"]<1 for r in hits),
                               earlier_direct_lower=sum(r["ratio"]>1 for r in records)))
        summaries[metric] = groups
    # Added after seeing heavy right censoring. Same unmodified measurements.
    summaries["absolute_accuracy"] = []
    for threshold in (0.75, 0.80, 0.85):
        records = [first_passage(b, b["direct"]["acc"] - threshold, "accuracy") for b in blocks]
        summaries["absolute_accuracy"].append(dict(
            threshold=threshold, events=records,
            reached=sum(not r["censored"] for r in records),
            earlier_adam=sum(r["ratio"] < 1 and not r["censored"] for r in records),
            median_ratio_lower=float(np.median([r["ratio"] for r in records]))))
    return summaries


def compare(task, engine):
    data = exp.load_data(task, Path(__file__).resolve().parent.parent/"audio")
    records = []
    # Five retained paired blocks. Alternate first runner after warmup.
    for j, seed in enumerate([7, *exp.SEEDS]):
        block = dict(seed=seed)
        order = ["direct", "adam"] if j%2 == 0 else ["adam", "direct"]
        for name in order:
            block[name] = train_adam(engine, data, seed) if name == "adam" else train_direct(engine, data)
        if j:
            records.append(block)
    # Verify we actually traversed the same optimizer path as the main study.
    locked = json.loads(Path(__file__).with_name("runs.json").read_text())
    for r in records:
        ref = locked[f"{task}_{r['seed']}_hx"]
        if task == "digits":
            expected = [epoch["val_ce"] for epoch in ref["epochs"]]
            np.testing.assert_allclose([p["raw_ce"] for p in r["adam"]], expected, atol=1e-8, rtol=0)
        else:
            np.testing.assert_allclose(r["adam"][-1]["raw_ce"], ref["dev"]["ce"], atol=1e-8, rtol=0)
        for metric in ("acc", "raw_ce", "train_ce", "scale_floor"):
            np.testing.assert_allclose(r["direct"][metric], records[0]["direct"][metric], atol=1e-10, rtol=0)
    summary = summarize(records)
    result = dict(blocks=records, direct_median_s=float(np.median([r["direct"]["s"] for r in records])),
                  summary=summary)
    print(task, records[0]["direct"], result["direct_median_s"], flush=True)
    for m, rows in summary.items():
        print(m, [([r["epoch"] for r in q["events"]], q["median_ratio_lower"]) for q in rows], flush=True)
    return result


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        start = perf_counter()
        native = Native()
        results = dict(compile_s=perf_counter()-start)
        for dataset in ("digits", "audio"):
            results[dataset] = compare(dataset, native)
    Path(__file__).with_suffix(".json").write_text(json.dumps(results, indent=2, allow_nan=False)+"\n",
                                                  encoding="utf-8")
