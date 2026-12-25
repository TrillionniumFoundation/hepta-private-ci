"""Ordered single-connection snapshots. Every empty body has a full header."""
from collections import Counter
from struct import Struct

import numpy as np

from ..selector import check
from .fields import N


HEADER = Struct("<2sc8sHHI")
MAX_BODY = 4096


def change(old, value):
    if old is None or len(old) != len(value):
        return b"F", value
    if old == value:
        return b"=", b""
    x = np.frombuffer(value, np.uint8)
    mask = np.frombuffer(old, np.uint8) != x
    patch = np.packbits(mask, bitorder="little").tobytes() + x[mask].tobytes()
    return (b"D", patch) if len(patch) < len(value) else (b"F", value)


def apply(old, op, data):
    if op == b"F":
        check(data, "empty snapshot")
        return data
    check(old is not None, "missing basis")
    if op == b"=":
        check(not data, "nonempty reuse")
        return old
    check(op == b"D" and len(data) < len(old), "patch mode")
    size = (len(old) + 7) // 8
    check(len(data) > size, "empty patch")
    flags = np.unpackbits(np.frombuffer(data[:size], np.uint8), bitorder="little")
    check(not flags[len(old):].any() and flags.sum() == len(data) - size, "patch mask")
    result = np.frombuffer(old, np.uint8).copy()
    result[flags[:len(old)].astype(bool)] = np.frombuffer(data[size:], np.uint8)
    return result.tobytes()


class Link:
    def __init__(self, token, role):
        check(len(token) == 8 and role in (b"U", b"D", b"B"), "channel")
        self.token, self.tag = token, b"C" + role
        self.previous, self.epoch = None, 0

    def encode(self, epoch, data):
        check(epoch == self.epoch and 0 < len(data) <= MAX_BODY, "send order or size")
        op, payload = change(self.previous, data)
        header = HEADER.pack(self.tag, op, self.token, N, epoch, len(payload))
        self.epoch += 1
        self.previous = data
        return header + payload

    def parse(self, header, epoch):
        check(len(header) == HEADER.size, "short header")
        tag, op, token, n, step, size = HEADER.unpack(header)
        check((tag, token, n) == (self.tag, self.token, N) and
              self.epoch == step == epoch and size <= MAX_BODY, "wrong stream, order or length")
        return op, size

    def decode(self, epoch, frame):
        op, size = self.parse(frame[:HEADER.size], epoch)
        payload = frame[HEADER.size:]
        check(len(payload) == size, "length")
        value = apply(self.previous, op, payload)
        check(change(self.previous, value) == (op, payload), "noncanonical patch")
        self.previous = value
        self.epoch += 1
        return value


class Traffic:
    """One persistent encoder/decoder pair per directed link per protocol."""
    def __init__(self):
        self.links = {}
        self.counters = Counter()
        self.epoch = 0

    def exchange(self, role, index, body):
        key = role, index
        if key not in self.links:
            self.links[key] = Link(b"replay02", role), Link(b"replay02", role)
        tx, rx = self.links[key]
        frame = tx.encode(self.epoch, body)
        received = rx.decode(self.epoch, frame)
        check(received == body, "different snapshot")
        direction = {b"U": "up", b"D": "down", b"B": "direct"}[role]
        self.counters[direction] += len(frame)
        self.counters[direction + "_cold"] += HEADER.size + len(body)
        self.counters[{b"F": "fresh", b"D": "patch", b"=": "reuse"}[frame[2:3]]] += 1
        self.counters.update(frames=1, bytes=len(frame), cold=HEADER.size + len(body))
        return received

    def end(self):
        check(self.counters["frames"] == len(self.links), "missing link")
        result = dict(self.counters)
        self.counters.clear()
        self.epoch += 1
        return result
