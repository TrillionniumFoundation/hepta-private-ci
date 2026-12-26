"""Immutable assignments. No future feature vectors or row labels in trainer metadata."""
from struct import Struct

import numpy as np

from ..hidden_federated import wire as w

INITIAL = tuple(range(10))
BATCHES = (tuple(range(10, 14)), tuple(range(14, 18)), tuple(range(18, 22)), tuple(range(22, 27)))
ARMS = ("linear", "fixed", "refresh", "frozen", "new_bp", "mix_bp", "replay_bp", "fresh_bp")
BP = ARMS[4:]
GRAM, FIXED, INPUT, READ, HEAD = range(30, 35)
SIZE = Struct("!BH")
ITEM = Struct("!BBH")
U = Struct("!I")
I2 = np.dtype("<i2")
SHIFT = 24


def owner(key):
    if key not in range(27):
        raise ValueError("unknown task")
    return (key if key < 10 else key-10) % 4


def batches(reverse):
    return (INITIAL, *(reversed(BATCHES) if reverse else BATCHES))


def stages(reverse):
    ordered = batches(reverse)
    live = []
    for i, new in enumerate(ordered):
        live.extend(new)
        yield tuple(live), new, ()
    yield tuple(t for t in live if t not in ordered[1]), (), ordered[1]


def block(xs, ys):
    return np.concatenate(((xs.T @ xs)[np.triu_indices(xs.shape[1])], (xs.T @ ys).ravel()))


def encode(values):
    maximum = float(np.max(np.abs(values)))
    if not np.isfinite(maximum):
        raise ValueError("nonfinite")
    exponent = max(-SHIFT, int(np.ceil(np.log2(maximum/32767.)))) if maximum > 0. else -SHIFT
    if exponent > 15:
        raise OverflowError("fixed-point limit")
    q = np.rint(np.ldexp(values, -exponent))
    if np.max(np.abs(q)) > 32767:
        raise OverflowError("rounding limit")
    return bytes([exponent+SHIFT])+q.astype(I2).tobytes()


def decode(packet, count):
    if len(packet) != 1+2*count or packet[0] > SHIFT+15:
        raise ValueError("invalid integer contribution")
    numbers = np.frombuffer(packet, I2, offset=1)
    if (numbers == -32768).any():
        raise ValueError("invalid fixed-point value")
    return numbers.astype(np.int64) << packet[0]


def choices(schedule, key, seed, steps, mixed):
    """Return ordered (task, draw count). Zero means full, omitted tasks have no draws."""
    live, added = key
    if not mixed or len(live) == len(added):
        return [(j, 0) for j in added]
    past = tuple(j for j in live if j not in added)
    units = sum(schedule[t] for t in added)
    rng = np.random.default_rng([seed, steps, 18881])
    out = []
    for batch, count in ((added, (units+1)//2), (past, units//2)):
        size = np.array([schedule[t] for t in batch])
        allocation = rng.multinomial(count, size/size.sum())
        out.extend((j, int(m)) for j, m in zip(batch, allocation, strict=True) if m)
    return out


def draw(n, count, seed, step, key):
    return np.random.default_rng([seed, step, key, 18882]).integers(n, size=count)
