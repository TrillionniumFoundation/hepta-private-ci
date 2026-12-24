"""Reassign fit and validation clusters. Each trial is charged exactly once."""
from dataclasses import dataclass

import numpy as np

from ..compact.fields import N, narrow
from ..policy import PINS, Inputs, Panel, fit, packet
from ..selector import N as TRIALS, check, decode


SCENARIOS = ("shared", "skew", "exclusive")
SEEDS = tuple(range(2412386, 2412394))
DOMAINS = tuple(PINS)


def endpoint(domain, k):
    return k//4 * TRIALS + 4*domain + k%4


def receivers(domain):
    return [endpoint(domain, k) for k in range(16)]


def permutations(seed, domain, sizes):
    rng = np.random.default_rng([seed, domain])
    return [rng.permutation(n) for n in sizes], int(rng.integers(4))


def allocate(mode, order, heavy):
    n = len(order)
    check(n >= 16 and np.array_equal(np.sort(order), np.arange(n)), "task allocation")
    check(mode in SCENARIOS, "ownership mode")
    if mode == "exclusive":
        return [(tasks, tuple(range(4))) for tasks in np.array_split(order, 16)]
    if mode == "shared":
        groups = np.array_split(order, 4)
    else:
        sizes = np.ones(4, dtype=int)
        sizes[heavy] = n-3
        groups = np.split(order, np.cumsum(sizes)[:-1])
    return [(subset, (trial,)) for subset in groups for trial in range(4)]


def extract(trials, tasks, chosen):
    # Equal per (task, trial), including all four trials of exclusive owners.
    # The requested task order serves only to define a contiguous local index.
    lut = np.full(trials[0].inputs.n, -1, dtype=int)
    lut[tasks] = np.arange(len(tasks))
    raw, slots, ids, labels = [], [], [], []
    for j, t in enumerate(chosen):
        panel = trials[t]
        inp = panel.inputs
        check(inp.n == len(lut), "unaligned trials")
        take = np.flatnonzero(lut[inp.task] >= 0)
        raw.extend(inp.raw[k] for k in take)
        slots.append(inp.bins[take])
        ids.append(len(chosen) * lut[inp.task[take]] + j)
        labels.append(panel.y[take])
    x = Inputs(tuple(raw), np.concatenate(slots), np.concatenate(ids), len(tasks)*len(chosen))
    check((np.bincount(x.task, minlength=x.n) > 0).all(), "empty task")
    return Panel(x, np.concatenate(labels))


@dataclass(frozen=True)
class Owners:
    models: tuple
    refits: tuple
    packets: tuple
    local: tuple
    tasks: np.ndarray
    coverage: dict


def owners(training, mode, seed):
    copies = mode == "repeat"
    records = [None]*N
    coverage = {}
    sizes = np.empty((N, 2), dtype=int)
    for d, domain in enumerate(DOMAINS):
        pairs = training[d*4:d*4+4]
        bundles = list(zip(*pairs, strict=True))
        orders, heavy = permutations(seed, d, [x[0].inputs.n for x in bundles])
        coverage[domain] = {}
        for phase, (title, bundle) in enumerate(zip(("fit", "validation"), bundles, strict=True)):
            n = bundle[0].inputs.n
            plan = ([(np.arange(n), (k%4,)) for k in range(16)]
                    if copies else allocate(mode, orders[phase], heavy))
            seen = np.zeros((n, 4), dtype=int)
            rows, fanout = [], np.zeros(n, dtype=int)
            for i, (tasks, chosen) in zip(receivers(d), plan, strict=True):
                sizes[i, phase] = len(tasks)
                if not phase:
                    records[i] = []
                acquired = extract(bundle, tasks, chosen)
                records[i].append(acquired)
                rows.append(len(acquired.y))
                seen[np.ix_(tasks, chosen)] += 1
                fanout[tasks] += 1
            repeats = 4 if copies else 1
            check((seen == repeats).all() and sum(rows) == repeats*sum(len(p.y) for p in bundle),
                  "dropped or repeated task trials")
            check(len(set(fanout)) == 1, "different replication factors")
            coverage[domain][title] = dict(
                tasks=n, actions=sum(rows)//repeats, replicas=repeats,
                owners_per_task=int(fanout[0]), endpoint_actions=rows,
                endpoint_tasks=[len(subset) for subset, _ in plan])
    models = tuple(fit(pair[0]) for pair in records)
    refits = tuple(fit(*pair) for pair in records)
    raw = tuple(packet(model, pair[1]) for model, pair in zip(models, records, strict=True))
    if copies:
        check(raw == raw[:TRIALS]*4, "replica independence")
    return Owners(models, refits, raw, tuple(narrow(decode(x)) for x in raw), sizes, coverage)
