"""Isolated peer cohorts first. Audit the resulting probabilities afterwards."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..runtime.worker import check
from .fixture import execute
from .peer import MODES
from .verify import audit


def change(a, b):
    delta = a - b
    size = np.isfinite(delta[:, :, 0]).sum(axis=1)
    draws = np.random.default_rng(2412267).integers(0, len(a), (4000, len(a)))
    sampled = np.nansum(delta[:, :, 0], axis=1)[draws].sum(axis=1) / size[draws].sum(axis=1)
    lo, hi = np.quantile(sampled, [.025, .975])
    diff = np.nanmean(delta, axis=(0, 1))
    return dict(delta=float(diff[0]), accuracy_delta=float(diff[1]), interval=[float(lo), float(hi)],
                passes=bool(diff[0] < 0 and hi < 0 and diff[1] >= 0))


def summarize(data, start, mode, cut):
    idx = np.s_[:, start:start + 4]
    scores = data[mode, cut][idx]
    result = {}
    for j, name in enumerate(("self", "projected", "blend")):
        loss, acc = np.nanmean(scores[:, :, j], axis=(0, 1))
        result[name] = dict(brier=float(loss), accuracy=float(acc))
    if mode != "self":
        blend = scores[:, :, 2]
        result["vs_self"] = change(blend, scores[:, :, 0])
        if mode != "periodic":
            result["vs_periodic"] = change(blend, data["periodic", cut][idx][:, :, 2])
        if cut:
            result["vs_intact"] = change(blend, data[mode, False][idx][:, :, 2])
    return result


def experiment(tasks):
    runs = {}
    for mode in MODES:
        for cut in ((False,) if mode == "self" else (False, True)):
            start = perf_counter()
            runs[mode, cut] = execute(tasks, mode, cut)
            print(f"{mode} cut={cut} {perf_counter() - start:.3f}s", file=sys.stderr)
    data, reports = {}, {}
    for (mode, cut), output in runs.items():
        scores, report = audit(tasks, mode, cut, output)
        data[mode, cut] = scores
        reports[mode, cut] = report
        check(np.allclose(scores[:, :, 0], data["self", False][:, :, 0],
                          equal_nan=True, atol=1e-12, rtol=0), "self drift")
        if not cut and mode not in ("self", "dense"):
            check(report["frames"] == 784, "budget")
    conditions = {}
    for (mode, cut), report in reports.items():
        sources = {name: summarize(data, j, mode, cut) for name, j in (("o4", 0), ("gpt", 4))}
        report["sources"] = sources
        conditions[mode + ("_cut" if cut else "")] = report
    primary = conditions["butterfly"]["sources"]
    passes = all(src[comparison]["passes"] for src in primary.values()
                 for comparison in ("vs_self", "vs_periodic"))
    return dict(tasks=len(tasks), rows=sum(len(x) for batch in tasks for x, _ in batch),
                primary_pass=passes, conditions=conditions)


def run(chain, hepta, compiler, train, target, binaries):
    from ..study import fit, stream
    start = perf_counter()
    maps, heads, _ = fit(chain, hepta, compiler, train, binaries)
    roster, a = stream(target, "o4", binaries, maps, heads)
    other, b = stream(target, "gpt", binaries, maps, heads)
    check(roster == other and len(roster) == 114, "roster")
    print(f"native preparation {perf_counter() - start:.3f}s", file=sys.stderr)
    result = experiment([x + y for x, y in zip(a, b, strict=True)])
    earlier = json.loads((Path(__file__).parents[1] / "runtime/results.json").read_bytes())
    for name, source in result["conditions"]["self"]["sources"].items():
        check(all(abs(v - earlier["clean"]["sources"][name]["self"][k]) < 1e-12
                  for k, v in source["self"].items()), "local baseline mismatch")
    return result


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, indent=2, allow_nan=False))
