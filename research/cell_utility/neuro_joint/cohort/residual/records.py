"""Visible service metadata from completed calls only. There is no wall clock."""
from dataclasses import dataclass

import numpy as np

from prefix import root
from transfer_domain.dialogue import events
from ..hierarchy.panels import documents
from ..samples import check

SEED = 26122922
SPLITS = ("train", "test", "dev")
TASKS = ("actual", "positive", "null")
K = 26


def extract(row):
    """Align the system label after constructing metadata from earlier turns."""
    regular, _, key, _, _ = events.parse(row)
    labels, phase, calls, indices = [], [], [], []
    i = 0
    user = False
    for turn in row["turns"]:
        if turn["speaker"] == "USER":
            user = True
            continue
        if user:
            if calls:
                labels.append(calls[-1])
                phase.append(int(calls[-1] != calls[-2]) if len(calls) >= 2 and len(indices) >= 4 else -1)
                indices.append(i)
            i += 1
        # The new call may only affect later predictions.
        calls.extend(f["service"] for f in turn["frames"] if f.get("service_call") is not None)
        user = False
    check(i == len(regular) and len(labels), "turn alignment")
    x = np.empty((len(labels), 321))
    y = np.empty(len(labels))
    for j, idx in enumerate(indices):
        s, v, y[j] = regular[idx]
        x[j, :64], x[j, 64:320], x[j, -1] = s, v, 1.
    return key, x, y, labels, phase


def age(start):
    positions = np.arange(len(start))
    check(start[0], "history boundary")
    return positions-np.maximum.accumulate(positions*start)


def previous(a, start):
    """Strictly earlier steps only. No cross-dialogue state, including roundoff."""
    out = np.zeros_like(a)
    breaks = np.r_[np.flatnonzero(start), len(a)]
    for i, j in zip(breaks[:-1], breaks[1:], strict=True):
        if j > i+1:
            out[i+1:j] = a[i:j-1].cumsum(axis=0)
    return out


@dataclass
class Batch:
    x: np.ndarray
    real: np.ndarray
    service: np.ndarray
    phase: np.ndarray
    group: np.ndarray
    first: np.ndarray
    reset: np.ndarray
    w: np.ndarray
    keys: np.ndarray
    names: np.ndarray
    info: dict


def load(repo, split, seen, trained=()):
    labels, phases, design, real, keys, lengths, files = [], [], [], [], [], [], {}
    stream = events.data(repo, split) if split == "train" else documents(repo, split)
    for name, digest, rows in stream:
        files[name] = digest
        for row in rows:
            key, x, y, assigned, phase = extract(row)
            check(key not in seen, "duplicate history")
            seen.add(key)
            keys.append(key)
            lengths.append(len(y))
            design.append(x)
            real.append(y)
            labels += assigned
            phases += phase
    names = list(trained)+sorted(set(labels)-set(trained))
    names_map = {k: j for j, k in enumerate(names)}
    service = np.array([names_map[k] for k in labels], int)
    phase = np.array(phases)
    lengths = np.array(lengths)
    group = np.repeat(np.arange(len(lengths)), lengths)
    first = np.r_[True, np.diff(group) != 0]
    reset = first | np.r_[True, np.diff(service) != 0]
    w = 1/lengths[group]
    coverage = [(16142, 29860, 30764), (4201, 5971, 10905), (2482, 4121, 4829)]
    stable, switch = int((phase == 0).sum()), int((phase == 1).sum())
    check((len(keys), stable, switch) == coverage[SPLITS.index(split)], "pinned counts")
    meta = dict(files=root(files), history=root(keys), dialogues=len(keys), total=len(group),
                stable=stable, switch=switch, names=root(names), services=len(set(labels)))
    return Batch(np.vstack(design), np.concatenate(real), service, phase, group, first, reset, w,
                 np.array(keys), np.array(names), meta)


def levels(batch):
    check(len(batch.names) == K, "train services")
    rates = np.bincount(batch.service, weights=batch.real)/np.bincount(batch.service)
    p = np.full(K, .2)
    p[np.argsort(rates, kind="stable")[K//2:]] = .8
    return p


def targets(batch, probability, split):
    n = len(batch.service)
    p = np.r_[probability, .5][np.minimum(batch.service, K)]
    u = np.random.default_rng([SEED, SPLITS.index(split)]).random(n)
    return np.column_stack([batch.real, u < p, u < .5]), np.column_stack([batch.real, p, np.full(n, .5)])


def adjust(base, y, start):
    return np.clip(base+previous(y-base, start)/(8+age(start))[:, None], 0., 1.)


def profile(x, start):
    return (previous(x, start)+x)/(1+age(start))[:, None]
