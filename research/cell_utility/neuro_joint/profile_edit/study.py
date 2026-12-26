"""Time-to-target on the primary Hepta state with exact repeat grouping and explicit maintenance."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from ..amplitude import optimizer as opt, signals as s
from . import train as t
from .groups import Groups

HERE = Path(__file__).parent
FILES = ("PLAN.md", "TIE_PLAN.md", "study.py", "train.py", "groups.py", "../amplitude/results.json",
         "../amplitude/optimizer.py", "../amplitude/signals.py", "../adaptive/compare.py", "../adaptive/adaptive.rs")
CLOCKS = ("cpu_ms", "wall_ms")
BPS = ("raw_bp", "raw_head", "pooled_bp", "pooled_head", "pooled_long")


def medians(entries):
    return {key: float(np.median([item[key] for item in entries])) for key in CLOCKS}


def group_audit(batch, y):
    grouped = Groups(batch, y)
    rng = np.random.default_rng(273)
    theta = rng.normal(size=(batch.x.shape[1], 5))
    diff = np.max(np.abs(grouped.transform(theta)[0]-opt.augment(batch.transform(theta)[0])))
    worst_grad, worst_loss, worst_readout = 0., 0., 0.
    for reduced in (False, True):
        z = theta.ravel() if reduced else np.r_[theta.ravel(), rng.normal(size=(batch.x.shape[1]+1))]
        raw = opt.backprop(batch, y, z, reduced)
        fast = grouped.backprop(y, z, reduced)
        worst_loss = max(worst_loss, abs(raw[0]-fast[0]))
        worst_grad = max(worst_grad, float(np.max(np.abs(raw[1]-fast[1]))))
        worst_readout = max(worst_readout, float(np.max(np.abs(raw[2]-fast[2]))))
    s.check(max(worst_grad, worst_loss, worst_readout, diff) < 1e-7)
    return dict(grouped.description(), forward_gap=float(diff), loss_gap=worst_loss,
                gradient_gap=worst_grad, readout_gap=worst_readout)


def maintenance(batch, y, fit, spans):
    """After freezing the final gate, merge four source statistics and delete each in turn."""
    times, worst = [], 0.
    ends = np.cumsum([0]+spans)
    for _ in range(3):
        start = t.mark()
        partial = []
        total = np.zeros((65, 66))
        for lo, hi in zip(ends[:-1], ends[1:], strict=True):
            piece = opt.Inputs(*(a[lo:hi] for a in batch.channels()))
            z = opt.augment(piece.transform(fit.gate)[0])
            block = np.column_stack((z.T @ z, z.T @ y[lo:hi]))
            partial.append(block)
            total += block
            head = np.linalg.solve(total[:, :-1]+4*np.eye(65), total[:, -1])
        elapsed = t.duration(start)
        s.check(np.max(np.abs(head-fit.w)) < 1e-7)
        cut = t.mark()
        removed = []
        for block in partial:
            active = total-block
            removed.append(np.linalg.solve(active[:, :-1]+4*np.eye(65), active[:, -1]))
        times.append(dict(add=elapsed, remove=t.duration(cut)))
        z = opt.augment(batch.transform(fit.gate)[0])
        for i, trial in enumerate(removed):
            include = np.r_[0:ends[i], ends[i+1]:ends[-1]]
            gap = float(np.max(np.abs(trial-opt.ridge(z[include], y[include]))))
            worst = max(worst, gap)
    return dict(merge=medians([v["add"] for v in times]), delete_four=medians([v["remove"] for v in times]),
                max_delete_difference=worst, bytes_per_source=total.nbytes, frozen=True)


def equivalence(a, b):
    gate_gap = float(np.max(np.abs(a.gate-b.gate)))
    w_gap = float(np.max(np.abs(a.w-b.w)))
    loss = abs(a.report["loss"]-b.report["loss"])
    return dict(gate_gap=gate_gap, head_gap=w_gap, objective_gap=loss,
                passed=max(gate_gap, w_gap) < 1e-7 and loss < 1e-6)


def summarize(values, target):
    hits = [m.first(target) for m in values]
    if not all(hits):
        return None
    return dict(medians(hits), work={k: hits[1][k] for k in hits[1] if k not in CLOCKS})


def train(batch, y, spans):
    info = group_audit(batch, y)
    samples = {name: [] for name in t.METHODS}
    for rep in range(3):
        print("Repetition", rep+1, file=sys.stderr, flush=True)
        start = rep*4
        for name in t.METHODS[start:]+t.METHODS[:start]:
            fit = t.train(batch, y, name)
            if fit.gate is not None:
                actual = opt.objective(batch, y, fit.gate, fit.w)
                s.check(abs(fit.report["loss"]-actual) < 1e-6)
            if rep:
                s.check(np.allclose(fit.w, samples[name][0].w, rtol=0., atol=1e-7))
            samples[name].append(fit)
    for fits in samples.values():
        fits.sort(key=lambda x: x.report["total"]["wall_ms"])
    chosen = {name: group[1] for name, group in samples.items()}
    initial = chosen["refine"].report["initial"]
    lowest = min(f.report["loss"] for f in chosen.values() if f.gate is not None)
    target = initial-.9*(initial-lowest)
    summary = {}
    for name, values in samples.items():
        fit = chosen[name]
        own = fit.report
        summary[name] = dict(own, total=medians([v.report["total"] for v in values]),
                             trials=[v.report["total"] for v in values],
                             old=summarize(values, t.OLD), current=summarize(values, target))
    prior = json.loads((HERE/"../amplitude/results.json").read_bytes())
    old = prior["training"]["gates"][s.MAIN]
    s.check(abs(old["target"]-t.OLD) < 1e-8 and abs(old["direct"]["loss"]-summary["raw_direct"]["loss"]) < 1e-6)
    audit = t.direct(batch, y, False, False, diagnostic=True)
    s.check(equivalence(chosen["raw_direct"], audit)["passed"])
    comparisons = dict(original=equivalence(chosen["raw_direct"], chosen["pooled_direct"]),
                       tied=equivalence(chosen["raw_tie"], chosen["pooled_tie"]),
                       inspection=audit.report["diagnostic"])
    fast = {}
    for key in ("old", "current"):
        best = summary["refine"][key]
        met = [name for name in BPS if summary[name][key] is not None]
        fast[key] = dict(reached=best is not None, bp_reached=met,
                         faster=best is not None and bool(met) and all(best[k] < summary[m][key][k]
                                                                       for k in CLOCKS for m in met))
    return chosen, dict(groups=info, measures=summary, comparisons=comparisons, speed=fast,
                        old=t.OLD, updated=target, reference=lowest,
                        maintenance=maintenance(batch, y, chosen["refine"], spans))


def compare(labels, ids, predictions):
    keys, rows, counts = np.unique(ids, return_inverse=True, return_counts=True)
    rng = np.random.default_rng(24122612)
    sample = rng.integers(0, len(keys), size=(4000, len(keys)))
    weights = np.zeros_like(sample, dtype=float)
    np.add.at(weights, (np.arange(len(sample))[:, None], sample), 1.)
    weights = np.vstack((np.ones(len(keys)), weights))
    pos = weights @ np.bincount(rows, weights=labels)
    size = weights @ counts
    table, out = {}, {}
    for k, x in predictions.items():
        ok = x == 2*labels-1
        hit = np.bincount(rows, weights=ok)
        total = weights @ hit
        tp = weights @ np.bincount(rows, weights=ok*labels)
        table[k] = np.vstack((total/size, .5*(tp/pos+(total-tp)/(size-pos)), weights @ (hit/counts)/len(keys)))
    for k, arr in table.items():
        diff = table["refine"]-arr
        out[k] = {metric: dict(rate=float(arr[i, 0]), delta=float(diff[i, 0]),
                               interval=np.quantile(diff[i, 1:], [.025, .975]).tolist())
                  for i, metric in enumerate(("hit", "balanced", "macro"))}
    bound = min(v["delta"] for k in ("raw_bp", "raw_head") for v in out[k].values())
    return dict(scores=out, tasks=len(keys), quality_met=bool(bound >= -.01),
                raw_flips=int((predictions["raw_direct"] != predictions["pooled_direct"]).sum()),
                tie_flips=int((predictions["raw_tie"] != predictions["pooled_tie"]).sum()))


def run(archive, target, binary):
    start = t.mark()
    seq, y, keys, spans = s.source(archive)
    edges = s.earlier.edge_map(seq)
    values, audit = s.signals(binary/"adaptive", seq, edges, "train")
    data = opt.Inputs.from_views(values, s.MAIN)
    del seq, values
    fits, training = train(data, (2*y-1).astype(float), spans)
    del data
    panels = {}
    for name in ("o4", "gpt"):
        print("Panel", name, file=sys.stderr)
        seq, y, ids = s.target(target, name)
        s.check(not set(keys) & set(ids))
        values, inputs = s.signals(binary/"adaptive", seq, edges, name)
        data = opt.Inputs.from_views(values, s.MAIN)
        del seq, values
        predictions, checked = {}, {}
        for arm, fit in fits.items():
            if fit.gate is not None:
                h = data.transform(fit.gate)[0]
            else:
                h = data.previous if arm == "lag" else data.wide(arm == "expand")[:, :-1]
            if arm == "refine":
                checked = s.replay(binary/"replay", h, fit.w)
            predictions[arm] = np.sign(h @ fit.w[:-1]+fit.w[-1])
        panels[name] = dict(compare(y, ids, predictions), rust=checked, native_ms=inputs["native_ms"])
    return dict(training=training, panels=panels, timing=t.duration(start), rust_train_ms=audit["native_ms"],
                passed=training["speed"]["old"]["faster"] and all(v["quality_met"] for v in panels.values()),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES},
                binaries={k: sha256((binary/k).read_bytes()).hexdigest() for k in ("adaptive","replay")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, allow_nan=False, default=lambda x:x.item()))
