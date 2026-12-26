"""One tree pass. Integers are reduced exactly after local prior quantization."""
from typing import NamedTuple

import numpy as np

from ..compact.fields import D, N, pack, unpack
from ..compact.version import HEADER
from ..directions.reduce import children
from ..projection.equal import SIZES
from ..selector import check
from ..support.protocol import DEFAULT_UP, KEEP, OMIT, eligible


CAP = (1 << 14) - 1
WIDTH = (14, 22, 14, 14)
FIELDS = dict(equal=(0,), weighted=(1,), counts=(2, 3), joint=(0, 1, 2, 3))
RULES = tuple(FIELDS)


class Packet(NamedTuple):
    x: np.ndarray
    mass: int
    wide: bool


def validate(item, rule, size):
    x, mass, wide = item
    check(rule in FIELDS and 1 <= size <= N and x.shape == (4, D) and
          x.dtype == np.int64 and (x >= 0).all(), "shape or negative field")
    chosen = FIELDS[rule]
    check(all(i in chosen or not row.any() for i, row in enumerate(x)), "extra field")
    check((size <= mass <= CAP) if rule != "equal" else mass == 0, "mass outside envelope")
    check((x[0] <= 255*size).all() and (x[1] <= 255*mass).all(), "prior overflow")
    if 2 in chosen:
        check(x[2].sum() == mass and (x[3] <= x[2]).all(), "invalid counts")
    if not wide:
        check(not x[2:, OMIT].any() and
              (0 not in chosen or (x[0, OMIT] == DEFAULT_UP*size).all()) and
              (1 not in chosen or (x[1, OMIT] == DEFAULT_UP*mass).all()), "missing omitted fields")


def own(prior, counts, rule, force=False):
    check(rule in FIELDS and counts.shape == (2, D) and counts.dtype == np.int64 and
          (counts[1] >= 0).all() and (counts[1] <= counts[0]).all(), "local counts")
    mass = int(counts[0].sum())
    check(1 <= mass <= CAP, "local envelope")
    witness = sum(1 << int(j) for j in np.flatnonzero(counts[0]))
    wide = not eligible(prior, witness) or force
    q = np.rint(prior * 255).astype(np.int64)
    rows = np.stack((q, q*mass, *counts))
    for j in range(4):
        if j not in FIELDS[rule]:
            rows[j] = 0
    result = Packet(rows, 0 if rule == "equal" else mass, wide)
    validate(result, rule, 1)
    return result


def merge(items, rule, size):
    x = np.stack([row.x for row in items]).sum(axis=0)
    mass = sum(row.mass for row in items)
    packet = Packet(x, mass, any(row.wide for row in items))
    validate(packet, rule, size)
    return packet


def tag(rule, wide):
    return b"EWKJ"[RULES.index(rule):RULES.index(rule)+1] + (b"W" if wide else b"S")


def width(rule, wide):
    cols = D if wide else int(KEEP.sum())
    return sum(WIDTH[i] for i in FIELDS[rule])*cols//8 + 2*int(rule == "weighted")


def encode(token, step, rule, down, size, data):
    validate(data, rule, size)
    x = data.x if data.wide else data.x[:, KEEP]
    payload = b"".join(pack(x[i], WIDTH[i]) for i in FIELDS[rule])
    if rule == "weighted":
        payload += data.mass.to_bytes(2, "little")
    check(len(payload) == width(rule, data.wide), "wire length")
    return HEADER.pack(tag(rule, data.wide), b"D" if down else b"U", token, N, step, len(payload)) + payload


def parse(token, step, rule, down, head):
    check(len(head) == HEADER.size, "short header")
    kind, role, key, n, epoch, length = HEADER.unpack(head)
    wide = kind[1:] == b"W"
    check((kind, role, key, n, epoch, length) ==
          (tag(rule, wide), b"D" if down else b"U", token, N, step, width(rule, wide)), "bad frame")
    return length, wide


def decode(token, step, rule, down, size, raw):
    length, wide = parse(token, step, rule, down, raw[:HEADER.size])
    body = raw[HEADER.size:]
    check(len(body) == length, "short or extra body")
    used = np.ones(D, dtype=bool) if wide else KEEP
    rows = np.zeros((4, D), dtype=np.int64)
    start = 0
    for i in FIELDS[rule]:
        stop = start + int(used.sum())*WIDTH[i]//8
        rows[i, used] = unpack(body[start:stop], WIDTH[i])
        start = stop
    mass = int.from_bytes(body[start:], "little") if rule == "weighted" else int(rows[2].sum())
    if not wide:
        if 0 in FIELDS[rule]:
            rows[0, OMIT] = DEFAULT_UP * size
        if 1 in FIELDS[rule]:
            rows[1, OMIT] = DEFAULT_UP * mass
    item = Packet(rows, mass, wide)
    validate(item, rule, size)
    return item


def same(a, b):
    return a.mass == b.mass and a.wide == b.wide and np.array_equal(a.x, b.x)


def replay(priors, counts, rule, forced=()):
    check(len(priors) == len(counts) == N and counts[:, 0].sum() <= CAP, "epoch envelope")
    token, step = b"stats001", RULES.index(rule)
    bill = dict(up=0, down=0, frames=0, wide=0)
    def transfer(i, down, packet):
        size = N if down else SIZES[i]
        raw = encode(token, step, rule, down, size, packet)
        bill["down" if down else "up"] += len(raw)
        bill["frames"] += 1
        bill["wide"] += int(packet.wide)
        result = decode(token, step, rule, down, size, raw)
        check(same(packet, result), "lossy reduction")
        return result
    nodes = [own(p, c, rule, j in forced) for j, (p, c) in enumerate(zip(priors, counts, strict=True))]
    expected = merge(nodes, rule, N)
    for i in range(N-1, -1, -1):
        items = [nodes[i], *(nodes[c] for c in children(i))]
        result = merge(items, rule, SIZES[i])
        nodes[i] = transfer(i, False, result) if i else result
    for i in range(1, N):
        nodes[i] = transfer(i, True, nodes[(i-1)//2])
    check(all(same(x, expected) for x in nodes), "reduction mismatch")
    bill["total"] = bill["up"] + bill["down"]
    return nodes[0], bill
