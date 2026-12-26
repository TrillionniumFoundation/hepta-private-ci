"""Only the participant's own training moments and test inputs are needed here."""
import struct
import zlib

import numpy as np
from scipy.linalg import cho_factor, cho_solve

from energy import DEN, F, STEP, leverage, pair_upper
from laplace import D, MU, Local, require
from tree_messages import LOWER, NLOWER, orient

# job, graph, direction, sender, receiver, precision, classes, coupling
STAMP = struct.Struct("<4sIBBBBBBH")
COUNTS = struct.Struct("<II")
KINDS = ("map", "model", "error_up", "error_down", "counts")


def q32(a, bits):
    require(type(bits) is int and bits in (27, 29), "fixed format")
    z = np.rint((1 << bits)*a)
    require(np.isfinite(z).all() and ((z >= -(1 << 31)) & (z < (1 << 31))).all(), "i32")
    return z.astype(np.int64)


def nearest(n, bits):
    """Signed integer round-to-nearest with even ties and no addition to n."""
    base = n >> bits
    rest = n & ((1 << bits)-1)
    half = 1 << (bits-1)
    return base+((rest > half) | ((rest == half) & ((base & 1) != 0)))


def affine(pair, parent, bits):
    c, d = pair
    require(c.dtype == d.dtype == parent.dtype == np.int64
            and all(((w >= -(1 << 31)) & (w < 1 << 31)).all() for w in (c, d, parent)),
            "map domain")
    require(int(abs(c).sum(1).max())*int(abs(parent).max()) < 1 << 63, "map headroom")
    # D is already on the grid. The rounding convention applies to C times parent.
    result = nearest(c@parent, bits)+d
    require(((result >= -(1 << 31)) & (result < 1 << 31)).all(), "child range")
    return result


def ceiling(value):
    require(type(value) is int and value >= 0, "natural bound")
    shift = max(0, value.bit_length()-9)
    require(shift < 64, "bound too large")
    mantissa = (value+(1 << shift)-1) >> shift
    return (shift << 10) | mantissa


def restore(code):
    require(type(code) is int and 0 <= code < 65536, "upper code")
    return (code & 1023) << (code >> 10)


def pack_bounds(bound):
    codes = [ceiling(int(v)) for v in bound[np.tril_indices(len(bound), -1)]]
    return np.array(codes, dtype="<u2").tobytes()


def parse_bounds(raw, classes):
    require(len(raw) == classes*(classes-1), "contrast shape")
    indices = np.tril_indices(classes, -1)
    values = np.array([restore(int(z)) for z in np.frombuffer(raw, "<u2")], dtype=object)
    a = np.zeros((classes, classes), dtype=object)
    a[indices] = values
    a[(indices[1], indices[0])] = values
    return a


def pack_i32(v):
    require(((v >= -(1 << 31)) & (v < 1 << 31)).all(), "payload")
    raw = np.ascontiguousarray(v, dtype="<i4").view(np.uint8).reshape(-1, 4).T.tobytes()
    small = zlib.compress(raw, level=1)
    return b"\1"+small if len(small) < len(raw) else b"\0"+raw


def parse_i32(payload, n):
    require(1 < len(payload) <= 1+4*n and payload[0] in (0, 1), "payload shape")
    raw = payload[1:]
    if payload[0]:
        z = zlib.decompressobj()
        raw = z.decompress(raw, 4*n+1)
        require(z.eof and not z.unused_data and not z.unconsumed_tail, "planes")
    require(len(raw) == 4*n, "incomplete data")
    return np.frombuffer(np.frombuffer(raw, np.uint8).reshape(4, n).T.tobytes(), "<i4").astype(np.int64)


def packed_map(pair):
    c, d = pair
    return pack_i32(np.concatenate((c[LOWER], d.ravel())))


def restore_map(raw, classes):
    z = parse_i32(raw, NLOWER+D*classes)
    c = np.zeros((D, D), np.int64)
    c[LOWER] = z[:NLOWER]
    c[(LOWER[1], LOWER[0])] = z[:NLOWER]
    return c, z[NLOWER:].reshape(D, classes)


def local_residual(data, state, neighbors, mu, bits):
    gram, rhs = data
    require(gram.max() <= 65536 and rhs.max() <= 65536 and len(neighbors) <= 3, "source")
    m = state << (36-bits)
    require(abs(m).max() <= 8*F, "weight")
    r = gram@m+(4+mu*len(neighbors))*m-F*rhs
    for value in neighbors:
        peer = value << (36-bits)
        require(abs(peer).max() <= 8*F, "adjacent weight")
        r -= mu*peer
    return m, r


def can_select(x, lev, z, upper):
    q = nearest(z, 12)
    result, high = x@q, x@z
    y = result.argmax(1)
    gaps = np.take_along_axis(high, y[:, None], axis=1)-high-x.sum(1)[:, None]*STEP
    # Use unbounded integer products to compare with squared gaps.
    accepted = (gaps > 0) & ((gaps.astype(object)**2)*(4*DEN) > upper[y]*lev.astype(object)[:, None])
    accepted[np.arange(len(x)), y] = True
    return q, accepted.all(axis=1)


def participant(owner, data, x, links, spec):
    job, order, graph, mu, offset, bits = spec
    require(bits in (27, 29) and (mu in MU if graph else mu == 0), "profile")
    parents = orient(order, graph, offset)
    parent = parents[owner]
    children = sorted(k for k, v in parents.items() if v == owner)
    source = Local.from_raw(data)
    classes = source.b.shape[1]
    tx, rx = [0]*5, [0]*5
    def tag(kind, a, b):
        return STAMP.pack(b"HB01", job, graph, kind, a, b, bits, classes, mu)
    def send(to, kind, payload):
        wire = tag(kind, owner, to)+payload
        links[to].send_bytes(wire)
        tx[kind] += len(wire)
    def receive(src, kind):
        require(links[src].poll(30), "missing peer")
        wire = links[src].recv_bytes(maxlength=STAMP.size+1+4*(NLOWER+D*classes))
        require(wire[:STAMP.size] == tag(kind, src, owner), "mismatched receipt")
        rx[kind] += len(wire)
        return wire[STAMP.size:]
    a, b = source.a, source.b
    a.flat[::D+1] += mu*(len(children)+int(parent is not None))
    maps = {}
    for child in children:
        c, d = maps[child] = restore_map(receive(child, 0), classes)
        a -= mu*c/(1 << bits)
        b += mu*d/(1 << bits)
    factor = cho_factor(a)
    adjacent = []
    if parent is None:
        state = q32(cho_solve(factor, b), bits)
    else:
        u = q32(cho_solve(factor, np.column_stack((mu*np.eye(D), b))), bits)
        packet = packed_map((u[:, :D], u[:, D:]))
        send(parent, 0, packet)
        other = parse_i32(receive(parent, 1), D*classes).reshape(D, classes)
        adjacent.append(other)
        state = affine(restore_map(packet, classes), other, bits)
    for child in children:
        send(child, 1, pack_i32(state))
        adjacent.append(affine(maps[child], state, bits))
    z, r = local_residual(data, state, adjacent, mu, bits)
    totals = pair_upper(data[0], r)
    for child in children:
        totals += parse_bounds(receive(child, 2), classes)
    if parent is None:
        packet = pack_bounds(totals)
    else:
        send(parent, 2, pack_bounds(totals))
        packet = receive(parent, 3)
    for child in children:
        send(child, 3, packet)
    envelope = parse_bounds(packet, classes)
    require((envelope >= totals).all(), "downward bound")
    q, ok = can_select(x, leverage(data[0], x), z, envelope)
    n, good = len(ok), int(ok.sum())
    for child in children:
        a0, b0 = COUNTS.unpack(receive(child, 4))
        require(b0 <= a0, "subtree count")
        n += a0
        good += b0
    if parent is not None:
        send(parent, 4, COUNTS.pack(n, good))
    return dict(z=z, q=q, residual=r, flags=ok, count=(n, good) if parent is None else None,
                tx=tx, rx=rx)
