"""Independent allocation of existing fit and validation trials without copying."""
from dataclasses import dataclass

import numpy as np

from ..compact.fields import N, narrow
from ..policy import Inputs, Panel, count, fit
from ..robust.partitions import DOMAINS, allocate, receivers
from ..selector import K, check, decode, encode


SEEDS = tuple(range(2412394, 2412402))
REGIMES = ("balanced", "fit_skew", "both", "missing")


def allocation(mode, seed, domain, phase, n):
    check(mode in REGIMES and 0 <= domain < 3 and phase in (0, 1) and n >= 16, "ownership")
    position = np.random.default_rng([seed, domain, 940]).permutation(16)
    heavy = int(position[0])
    rng = np.random.default_rng([seed, domain, phase, 941])
    order = rng.permutation(n)
    if mode == "balanced" or (mode == "fit_skew" and phase):
        plan = [[(int(j), int(trial)) for j in tasks for trial in trials]
                for tasks, trials in allocate("shared", order, 0)]
    else:
        plan = [[] for _ in range(16)]
        for j, task in enumerate(order):
            draw = int(rng.integers(4))
            for trial in range(4):
                single = j < 15 and trial == draw
                skip = phase and mode == "missing" and j < 8
                client = int(position[j+1]) if single and not skip else heavy
                plan[client].append((int(task), trial))
    assigned = sorted(item for group in plan for item in group)
    check(assigned == [(j, t) for j in range(n) for t in range(4)], "lost or copied trial")
    return plan, heavy


def sample(panels, records):
    if not records:
        return None
    raw, bins, ids, labels = [], [], [], []
    for i, (task, trial) in enumerate(records):
        original = panels[trial]
        rows = np.flatnonzero(original.inputs.task == task)
        check(len(rows) > 0, "empty trial")
        raw.extend(original.inputs.raw[j] for j in rows)
        bins.append(original.inputs.bins[rows])
        ids.extend([i]*len(rows))
        labels.append(original.y[rows])
    return Panel(Inputs(tuple(raw), np.concatenate(bins), np.array(ids), len(records)),
                 np.concatenate(labels))


def validation_weights(panel, records):
    # h_i trials of distinct task i each have mass 1 / (#tasks * h_i).
    task, multiplicity = np.unique([k for k, _ in records], return_counts=True)
    per_trial = np.array([multiplicity[np.searchsorted(task, k)] for k, _ in records])
    index = panel.inputs.task
    sizes = np.bincount(index)
    check(len(sizes) == len(records) and (sizes > 0).all(), "empty validation trial")
    weights = 1. / (len(task) * sizes[index] * per_trial[index])
    check(abs(weights.sum()-1) < 1e-12, "invalid task weights")
    return weights


def private_packet(model, validation, records):
    if not records:
        check(validation is None, "unexpected validation")
        return encode(model.prior, np.zeros(K), np.zeros(K))
    q, s = model.predict(validation.inputs)
    w = validation_weights(validation, records)
    bins = validation.inputs.bins
    return encode(model.prior, count(bins, w*(validation.y-q)*s, K), count(bins, w*s*s, K))


@dataclass(frozen=True)
class Group:
    models: tuple
    refits: tuple
    packets: tuple
    local: tuple
    fit_trials: np.ndarray
    validation_tasks: np.ndarray
    heavy: np.ndarray
    coverage: dict


def prepare(training, mode, seed):
    local_models, refits, packets = [None]*N, [None]*N, [None]*N
    fit_trials = np.zeros(N, dtype=int)
    valid_tasks = np.zeros(N, dtype=int)
    heavy = np.zeros(N, dtype=bool)
    coverage = {}
    for d, name in enumerate(DOMAINS):
        pairs = training[4*d:4*d+4]
        sources = list(zip(*pairs, strict=True))
        choices, metadata = [], {}
        for j, key in enumerate(("fit", "validation")):
            n = sources[j][0].inputs.n
            plan, owner = allocation(mode, seed, d, j, n)
            choices.append(plan)
            metadata[key] = dict(tasks=n, trials=4*n, actions=0,
                                 task_counts=[len(set(t for t, _ in records)) for records in plan],
                                 trial_counts=list(map(len, plan)))
        ids = receivers(d)
        if mode != "balanced":
            heavy[ids[owner]] = True
        for k, i in enumerate(ids):
            fit_rows, val_rows = choices[0][k], choices[1][k]
            train = sample(sources[0], fit_rows)
            validation = sample(sources[1], val_rows)
            check(train is not None, "no fit data")
            metadata["fit"]["actions"] += len(train.y)
            if validation is not None:
                metadata["validation"]["actions"] += len(validation.y)
            fit_trials[i] = len(fit_rows)
            valid_tasks[i] = len(set(t for t, _ in val_rows))
            model = local_models[i] = fit(train)
            refits[i] = fit(train, validation) if validation is not None else model
            packets[i] = private_packet(model, validation, val_rows)
        for j, key in enumerate(("fit", "validation")):
            check(metadata[key]["actions"] == sum(len(panel.y) for panel in sources[j]),
                  "changed action inventory")
        coverage[name] = metadata
    return Group(tuple(local_models), tuple(refits), tuple(packets), tuple(narrow(decode(x)) for x in packets),
                 fit_trials, valid_tasks, heavy, coverage)
