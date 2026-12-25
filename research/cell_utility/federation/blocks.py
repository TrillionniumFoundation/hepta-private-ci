"""Binary sufficient statistics for the fixed student profile. No raw-row transport."""
import hashlib
from pathlib import Path

import numpy as np

from moments import quantize, solve
from prefix import root
from student.retail import check

SRC = Path(__file__).resolve().parents[1]
HERE = SRC / "federation"
NODES = 8
SOURCES = ("gpt", "claude")
TRI = np.triu_indices(65)
WIDTH = len(TRI[0]) + 65 * 8
SIZE = 3 * WIDTH * 2
LIMIT = 32767


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bucket(key):
    return int(key[:8], 16) % NODES


def empty():
    return np.zeros((3, WIDTH), np.int64)


def stats(records):
    out = empty()
    check(len(records) <= LIMIT, "row cap")
    for stage in range(3):
        group = [r for r in records if r[1] == stage]
        if not group:
            continue
        x = np.asarray([tuple(r[2]) + (1,) for r in group], dtype=np.int64)
        y = np.eye(8, dtype=np.int64)[[r[3] for r in group]]
        out[stage] = np.r_[(x.T @ x)[TRI], (x.T @ y).ravel()]
    check(count(out) == len(records), "missing stage")
    return out


def count(block):
    return int(block[:, len(TRI[0]) - 1].sum())


def expand(block):
    g = np.zeros((65, 65), dtype=np.int64)
    g[TRI] = block[:len(TRI[0])]
    g[(TRI[1], TRI[0])] = g[TRI]
    b = block[len(TRI[0]):].reshape(65, 8)
    return g, b


def validate(block):
    check(block.shape == (3, WIDTH) and block.dtype == np.int64 and
          np.all((0 <= block) & (block <= LIMIT)) and count(block) <= LIMIT, "block range")
    for row in block:
        g, b = expand(row)
        check(np.array_equal(g.diagonal(), g[:, -1]) and
              np.array_equal(b.sum(axis=1), g[:, -1]) and
              np.all(g <= g[:, -1:]), "nonbinary moments")


def pack(block):
    validate(block)
    return block.astype("<u2").tobytes()


def unpack(data):
    check(type(data) is bytes and len(data) == SIZE, "block size")
    block = np.frombuffer(data, dtype="<u2").reshape(3, WIDTH).astype(np.int64)
    validate(block)
    return block


def solve_heads(block):
    validate(block)
    return [quantize(solve(*expand(row))) for row in block]


def shard(source, slot, records):
    check(source in SOURCES and type(slot) is int and 0 <= slot < NODES and
          all(bucket(r[0]) == slot for r in records), "assignment")
    body = pack(stats(records))
    meta = dict(source=source, slot=slot, rows=len(records), tasks=len(set(r[0] for r in records)),
                records=root(records), block=digest(body))
    return meta, body


class Assembly:
    """Check against the registered slot roster, independent of arrival order."""

    def __init__(self, manifest):
        self.pin = root(manifest)
        self.expected = {(r["source"], r["slot"]): r for r in manifest["slots"]}
        check(len(self.expected) == len(manifest["slots"]) == NODES * len(SOURCES), "slot count")
        self.parts = {}
        self.removed = set()

    def ingest(self, node, identity, meta, body):
        key = (meta["source"], node)
        check(identity == self.pin and key in self.expected and
              root(meta) == root(self.expected[key]) and digest(body) == meta["block"], "slot identity")
        check(key[0] not in self.removed, "withdrawn slot")
        block = unpack(body)
        check(count(block) == meta["rows"], "row mismatch")
        if key in self.parts:
            return False
        self.parts[key] = block
        return True

    def withdraw(self, source):
        check(source in SOURCES and source not in self.removed, "withdrawal")
        self.removed.add(source)
        self.parts = {k: b for k, b in self.parts.items() if k[0] != source}

    def aggregate(self):
        wanted = {key for key in self.expected if key[0] not in self.removed}
        check(wanted and set(self.parts) == wanted, "missing contributions")
        total = sum(self.parts.values(), start=empty())
        validate(total)
        return total
