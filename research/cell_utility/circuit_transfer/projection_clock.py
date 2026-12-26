"""Single-thread time for locked updates and a shared empty-cache forward pass."""
import gc
import json
from statistics import median
import sys
from time import perf_counter_ns

from projection_select import (HERE, Network, Tokens, PROTECT, p, selected, studies, inputs,
                               train_rows, tr)


def measure(m, t, study, target, enc, key, lock):
    a, _, spec, _ = inputs(study, target, enc)
    z = p.language(m, t, PROTECT).x
    picked = {name: lock[key][name]["selected"] for name in p.GRIDS}
    expected = {name: p.digest(selected(lock, key, spec, name, a, enc.u, z)) for name in p.GRIDS}
    rows = train_rows(study, target)
    times = {name: [] for name in [*p.GRIDS, "shared"]}
    for trial in range(-1, 11):
        sequence = ("direct", "bp") if trial % 2 == 0 else ("bp", "direct")
        for name in sequence:
            start = perf_counter_ns()
            d = p.fit(name, picked[name], a, enc.u, z)
            dt = perf_counter_ns()-start
            tr.require(p.digest(d) == expected[name], "timed update differs")
            if trial >= 0:
                times[name].append(dt)
        if trial in (-1, 0, 5, 10):
            start = perf_counter_ns()
            cold = p.ActionEncoder(m, t, study.domain, study.actions)
            fresh = cold.batch(rows)
            protect = p.language(m, t, PROTECT)
            dt = perf_counter_ns()-start
            tr.require(p.digest(fresh.x) == p.digest(a.x) and p.digest(protect.x) == p.digest(z),
                       "timed features differ")
            if trial >= 0:
                times["shared"].append(dt)
    c, b, f = (median(times[k]) for k in ("direct", "bp", "shared"))
    return dict(ns=times, median_ns=dict(direct=c, bp=b, shared=f),
                cached=b/c, inclusive=(f+b)/(f+c), qualified=5*(f+b) >= 6*(f+c))


def main(root, raw):
    lock = json.loads((HERE/"projection_lock.json").read_bytes())
    m, t = Network(root), Tokens(root)
    gc.disable()
    out = {}
    for key, study, target, enc in studies(raw, m, t):
        out[key] = measure(m, t, study, target, enc, key, lock)
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(*sys.argv[1:])
