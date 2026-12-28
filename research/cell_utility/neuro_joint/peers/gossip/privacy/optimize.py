"""Batch the existing ring objective and defer near-ties to its exact ordering."""
from io import BytesIO
from itertools import combinations

import numpy as np

from ..formation.audit import edges
from ..formation.choose import BOUNDARY, K, N, SERVICE, assignment, choose
from ..formation.endpoint import coordinate, receive
from ..order_study import cycles
from ...runtime.worker import check, send
from .release import SCALE


ORDERS, CROSSED, _ = cycles()
FALLBACK = len(ORDERS)
PAIRS = list(combinations(range(N), 2))
LEFT, RIGHT = np.array(PAIRS).T
LOOKUP = {edges(route): k for k, route in enumerate(ORDERS)}
INCIDENCE = np.zeros((len(PAIRS), FALLBACK))
for edge_set, index in LOOKUP.items():
    for pair in edge_set:
        INCIDENCE[PAIRS.index(pair), index] = 1.


def scalar(packets, wire=False):
    raw = [row.tobytes() for row in packets]
    route, _ = choose(raw)
    if wire:
        # Exercise the byte parser at the post-processing boundary. In the
        # two-release case the service already has the two incoming packets.
        key = b"fixture1"
        channels = {}
        for slot, body in enumerate(raw):
            stream = BytesIO()
            send(stream, b"C", key, slot, SERVICE, BOUNDARY, body)
            stream.seek(0)
            channels[slot] = stream, BytesIO()
        coordinate(key, channels)
        for slot, (_, stream) in channels.items():
            stream.seek(0)
            reply = receive(stream, b"R", key, SERVICE, slot, BOUNDARY)
            check(reply == assignment(route, slot) and not stream.read(1), "selector reply")
    return FALLBACK if route is None else LOOKUP[edges(route)]


def select(packets):
    check(packets.shape[1:] == (N, K) and packets.dtype == np.dtype("<u2"), "payload")
    selected = []
    slow = 0
    for start in range(0, len(packets), 256):
        raw = packets[start:start + 256]
        loss = raw / SCALE
        prior = np.exp(-.5 * BOUNDARY * loss)
        prior /= prior.sum(axis=2, keepdims=True)
        cost = ((loss[:, LEFT] - loss[:, RIGHT]) * (prior[:, RIGHT] - prior[:, LEFT])).sum(axis=2)
        values = cost @ INCIDENCE
        r = np.arange(len(raw))
        best = values.argmin(axis=1)
        minimum = values[r, best]
        values[r, best] = np.inf
        repeats = (raw[:, LEFT] == raw[:, RIGHT]).all(axis=2).any(axis=1)
        uncertain = (values.min(axis=1) - minimum < 1e-10) | repeats
        slow += int(uncertain.sum())
        for j in np.flatnonzero(uncertain):
            best[j] = scalar(raw[j])
        check(best[0] == scalar(raw[0], wire=(start == 0)), "scalar drift")
        selected.extend(best.tolist())
    return np.asarray(selected), slow
