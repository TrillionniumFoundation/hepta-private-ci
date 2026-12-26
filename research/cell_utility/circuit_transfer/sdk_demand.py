"""Order-invariant demand extraction from the SDK fixture's existing moments."""
from dataclasses import dataclass
from hashlib import sha256

import numpy as np

from teachers import moments, prefix, require

NAMES = prefix.ACTIONS["retail"]
Q = prefix.Q
CUES = prefix.CUES
METHODS = ("unique", "first", "bag", "union", "manual")


def coordinates(cues):
    return [CUES.index(cue) for cue in cues]


def bag_system(total, allowed):
    """Exactly one initial user event per accepted trace and immutable cues."""
    require(total.shape == (2, 65, 65+len(NAMES)) and total.dtype == np.int64, "matrix")
    cols = [65 + NAMES.index(tool) for tool in allowed]
    return total[0, 40:64, 40:64].copy(), total[:, 40:64, :].sum(axis=0)[:, cols]


def check_system(total, allowed, examples):
    gram, cross = bag_system(total, allowed)
    z = np.zeros((len(examples), len(CUES)), dtype=np.int64)
    y = np.zeros((len(examples), len(allowed)), dtype=np.int64)
    for i, (cues, executed) in enumerate(examples):
        z[i, coordinates(cues)] = 1
        for tool in executed:
            y[i, allowed.index(tool)] += 1
    require(np.array_equal(gram, z.T@z) and np.array_equal(cross, z.T@y), "demand check")


def singleton(examples):
    table = {}
    for cues, executed in examples:
        if len(cues) == 1:
            key = cues[0]
            target = frozenset(executed)
            require(key not in table or table[key] == target, "singleton conflict")
            table[key] = target
    return table


@dataclass(frozen=True)
class Fit:
    tools: tuple
    stage: tuple
    counts: np.ndarray
    table: dict
    received: int

    @property
    def bag_id(self):
        return sha256(self.counts.astype("<i8").tobytes()).hexdigest()


def fit(total, allowed, table):
    gram, cross = bag_system(total, allowed)
    weights = np.asarray(moments.quantize(moments.solve(gram, cross)), dtype=np.int64)
    heads = tuple(np.asarray(moments.quantize(moments.solve(s[:, :65], s[:, 65:])),
                             dtype=np.int64) for s in total)
    return Fit(tuple(allowed), heads, weights, table, int(total[0, 64, 64]))


def choose(model, mode, cues, seen, *, mapping=None):
    """Return a proposed local function name, reply, or the empty refusal."""
    require(mode in METHODS and all(n in model.tools for n in seen)
            and len(set(seen)) == len(seen), "policy")
    order = lambda name: NAMES.index(name)
    if mode == "manual":
        wanted = sorted({mapping[c] for c in cues if c in mapping}, key=order)
    elif model.received == 0:
        return None
    elif mode == "union":
        wanted = sorted(set().union(*(model.table.get(c, ()) for c in cues)), key=order)
    elif mode == "bag":
        scores = model.counts[:, coordinates(cues)].sum(axis=1)
        wanted = sorted((name for name, score in zip(model.tools, scores) if score >= Q//2),
                        key=lambda name: (-int(scores[model.tools.index(name)]), order(name)))
    else:
        history = prefix.Prefix()
        history.observe_user(" ".join(cues))
        for name in seen:
            history.observe_action(NAMES.index(name), False)
        x = np.array((*history.before("tool" if seen else "user"), 1), dtype=np.int64)
        scores = model.stage[int(bool(seen))] @ x
        winners = np.flatnonzero(scores == scores.max())
        if len(winners) != 1 and mode == "unique":
            return None
        name = NAMES[int(winners[0])]
        return name if (name == "reply" or name in model.tools) and name not in seen else None
    return next((name for name in wanted if name not in seen), "reply")
