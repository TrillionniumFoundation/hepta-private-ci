"""Two ordered reductions on the same binary tree. No topology selection from validation."""
import numpy as np

from ..compact.fields import D, N, pack, unpack
from ..compact.version import HEADER
from ..directions.reduce import (Frame, GROUPS, UP, children, count, gather, own, route)
from ..directions.wire import decode as decode8, encode as encode8, parse as parse8
from ..projection.equal import SIZES
from ..selector import check
from ..support.protocol import KEEP, OMIT


DOWN = 15
BINS = 4
AMAX = 2047
GMAX = 1023
SHIFT = 1 << 16
WIDTH = 17


def root(packet):
    values = (2*packet.values*DOWN+UP)//(2*UP)
    return Frame(values, packet.counts, packet.wide, np.arange(GROUPS))


def candidates(p, assigned, table):
    m = table.counts.copy()
    sums = m[:, None] * table.values / DOWN
    m[assigned] -= 1
    sums[assigned] -= np.rint(p*UP)/UP
    live = m > 0
    check(m.sum() == N-1 and (m >= 0).all(), "group mass")
    return m[live], np.clip(sums[live]/m[live, None], 0., 1.)


def check_down(table, edge):
    x, m, wide, labels = table
    check(x.shape == (GROUPS, D) and ((0 <= x) & (x <= DOWN)).all()
          and (wide or (x[:, OMIT] == 8).all()), "centroids")
    check(m.shape == (GROUPS,) and (m > 0).all() and m.sum() == N, "group counts")
    check(labels.shape == (count(edge),) and ((0 <= labels) & (labels < GROUPS)).all(), "route")


def down_size(edge, wide):
    return GROUPS*(1+(D if wide else int(KEEP.sum()))//2) + (count(edge)+1)//2


def centroid_encode(key, step, edge, down, packet):
    if not down:
        return encode8(key, step, edge, False, packet, False)
    check_down(packet, edge)
    x, m, wide, labels = packet
    x = x if wide else x[:, KEEP]
    data = m.astype("u1").tobytes()+pack(x.ravel(), 4)+pack(np.pad(labels, (0, len(labels)%2)), 4)
    check(len(data) == down_size(edge, wide), "down length")
    return HEADER.pack(b"4W" if wide else b"4S", b"D", key, N, step, len(data))+data


def centroid_header(key, step, edge, down, head):
    if not down:
        return parse8(key, step, edge, False, head, False)
    check(len(head) == HEADER.size, "short header")
    tag, role, token, n, version, size = HEADER.unpack(head)
    wide = tag == b"4W"
    check(tag in (b"4W", b"4S") and (role, token, n, version, size) ==
          (b"D", key, N, step, down_size(edge, wide)), "centroid header")
    return size, wide


def centroid_decode(key, step, edge, down, raw):
    if not down:
        return decode8(key, step, edge, False, raw, False)
    size, wide = centroid_header(key, step, edge, True, raw[:HEADER.size])
    body = raw[HEADER.size:]
    check(len(body) == size, "centroid length")
    m = np.frombuffer(body[:GROUPS], dtype="u1").astype(np.int64)
    used = np.ones(D, dtype=bool) if wide else KEEP
    end = GROUPS + int(used.sum())*GROUPS//2
    x = np.full((GROUPS, D), 8, dtype=np.int64)
    x[:, used] = unpack(body[GROUPS:end], 4).reshape(GROUPS, -1)
    labels = unpack(body[end:], 4)
    check(not labels[count(edge):].any(), "route padding")
    packet = Frame(x, m, wide, labels[:count(edge)])
    check_down(packet, edge)
    return packet


def centroids(p, counters, rule, seed, forced=()):
    key, step = b"gate0001", 1
    bills = dict(up=0, down=0, frames=0, wide=0)

    def exchange(edge, down, data):
        msg = centroid_encode(key, step, edge, down, data)
        bills["down" if down else "up"] += len(msg)
        bills["frames"] += 1
        bills["wide"] += int(data.wide)
        restored = centroid_decode(key, step, edge, down, msg)
        check(all(np.array_equal(a, b) for a,b in zip(data, restored, strict=True)), "codec drift")
        return restored

    stack, routes, labels = [None]*N, [None]*N, [None]*N
    for i in range(N-1, -1, -1):
        local = own(p[i], counters[i], "fallback" if i in forced else rule)
        packet, routes[i] = gather(i, local, [stack[j] for j in children(i)], rule, seed)
        stack[i] = exchange(i, False, packet) if i else root(packet)
    for i in range(N):
        labels[i], out = route(i, routes[i], stack[i])
        for c, item in zip(children(i), out, strict=True):
            stack[c] = exchange(c, True, item)
    check(np.array_equal(np.bincount(labels, minlength=GROUPS), stack[0].counts) and
          all(np.array_equal(x.values, stack[0].values) for x in stack), "tree disagreement")
    bills["total"] = bills["up"] + bills["down"]
    return stack[0], np.array(labels), bills


def local(bucket, A, G):
    check(0 <= bucket < BINS and 0 <= A <= 1 and abs(G) <= 1, "held moments")
    rows = np.zeros((2, BINS), dtype=np.int64)
    rows[:, bucket] = np.rint([A*AMAX, G*GMAX]).astype(np.int64)
    return rows


def validate(rows, size):
    check(rows.dtype == np.int64 and rows.shape == (2, BINS) and
          ((rows[0] >= 0) & (rows[0] <= size*AMAX)).all() and rows[0].sum() <= size*AMAX
          and (np.abs(rows[1]) <= size*GMAX).all() and np.abs(rows[1]).sum() <= size*GMAX,
          "gate envelope")


def optimal(A, G):
    return np.clip(.5 + np.divide(G, 2*A, out=np.zeros_like(A, dtype=float), where=A > 0), 0., 1.)


def coefficients(totals):
    validate(totals, N)
    x, g = totals
    return np.rint(255*optimal(x/AMAX, g/GMAX)).astype(np.int64)


def gate_encode(key, step, i, down, item):
    if down:
        check(item.shape == (BINS,) and ((item >= 0) & (item <= 255)).all(), "gate weights")
        payload = item.astype("u1").tobytes()
    else:
        validate(item, SIZES[i])
        payload = pack(np.concatenate((item[0], item[1]+SHIFT)), WIDTH)
    return HEADER.pack(b"GT", b"D" if down else b"U", key, N, step, len(payload))+payload


def gate_header(key, step, down, head):
    check(len(head) == HEADER.size, "gate header")
    expect = BINS if down else WIDTH
    check(HEADER.unpack(head) == (b"GT", b"D" if down else b"U", key, N, step, expect),
          "wrong gate frame")
    return expect


def gate_decode(key, step, i, down, raw):
    size = gate_header(key, step, down, raw[:HEADER.size])
    body = raw[HEADER.size:]
    check(len(body) == size, "gate length")
    if down:
        return np.frombuffer(body, dtype="u1").astype(np.int64)
    values = unpack(body, WIDTH).reshape(2, BINS)
    values[1] -= SHIFT
    validate(values, SIZES[i])
    return values


def reduce_gate(rows):
    key, step = b"gate0002", 2
    bills = dict(up=0, down=0, frames=0)

    def exchange(i, down, data):
        msg = gate_encode(key, step, i, down, data)
        bills["down" if down else "up"] += len(msg)
        bills["frames"] += 1
        restored = gate_decode(key, step, i, down, msg)
        check(np.array_equal(data, restored), "gate packet")
        return restored

    stack = rows.copy()
    for i in range(N-1, 0, -1):
        validate(rows[i], 1)
        stack[(i-1)//2] += exchange(i, False, stack[i])
    validate(rows[0], 1)
    check(np.array_equal(stack[0], rows.sum(axis=0)), "additivity")
    gates = [coefficients(stack[0])]
    for i in range(1, N):
        gates.append(exchange(i, True, gates[(i-1)//2]))
    check(np.all(np.stack(gates) == gates[0]), "gate disagreement")
    bills["total"] = bills["up"]+bills["down"]
    return gates[0], bills
