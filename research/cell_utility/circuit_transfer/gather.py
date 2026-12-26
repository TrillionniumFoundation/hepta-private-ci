"""Exchange compressed integer statistics, solved heads and counts on local pipes."""
import struct
import zlib

import numpy as np

from laplace import D, Local, require
from root_round import solve_root
from tree_messages import LOWER, NLOWER, orient

HEADER = struct.Struct("<4sIBBBBBBH")
COUNTS = struct.Struct("<II")
ROUTES = ("direct", "tree")


def pack(rows, width):
    require(width in (2, 4) and len(rows), "format")
    values = np.concatenate([a.ravel() for a in rows])
    limit = (0, 65536) if width == 2 else (-(1 << 31), 1 << 31)
    require(values.dtype == np.int64 and ((values >= limit[0]) & (values < limit[1])).all(), "range")
    tag = "<u2" if width == 2 else "<i4"
    planes = values.astype(tag).view(np.uint8).reshape(-1, width).T.tobytes()
    zipped = zlib.compress(planes, level=1)
    return b"\1"+zipped if len(zipped) < len(planes) else b"\0"+planes


def unpack(body, n, width):
    size = n*width
    require(width in (2, 4) and 0 < n <= 4*(NLOWER+D*16)
            and 1 < len(body) <= 1+size and body[0] in (0, 1), "length")
    raw = body[1:]
    if body[0]:
        z = zlib.decompressobj()
        raw = z.decompress(raw, size+1)
        require(z.eof and not z.unused_data and not z.unconsumed_tail, "compressed payload")
    require(len(raw) == size, "record shape")
    data = np.frombuffer(raw, np.uint8).reshape(width, n).T.tobytes()
    return np.frombuffer(data, "<u2" if width == 2 else "<i4").astype(np.int64)


def stats(row):
    g, b = row
    return np.concatenate((g[LOWER], b.ravel()))


def parse_stats(flat, c):
    g = np.empty((D, D), np.int64)
    g[LOWER] = flat[:NLOWER]
    g[(LOWER[1], LOWER[0])] = flat[:NLOWER]
    out = g, flat[NLOWER:].reshape(D, c)
    Local.from_raw(out)
    return out


def layout(order, graph, offset, route):
    require(route in ROUTES, "route")
    parents = orient(order, graph, offset)
    def path(i):
        while i is not None:
            yield i
            i = parents[i]
    if route == "direct":
        parents = {i: None if parents[i] is None else list(path(i))[-1] for i in order}
    groups = {i: [j for j in order if i in set(path(j))] for i in order}
    return parents, groups


def participate(owner, data, x, links, job):
    version, order, graph, mu, offset, route = job
    parent_of, subtrees = layout(order, graph, offset, route)
    parent = parent_of[owner]
    children = [i for i in order if parent_of[i] == owner]
    tx, rx = [0]*3, [0]*3
    c = data[1].shape[1]
    def mark(src, dst, kind):
        return HEADER.pack(b"HR01", version, graph, src, dst, kind, ROUTES.index(route), c, mu)
    def send(dst, kind, body):
        wire = mark(owner, dst, kind)+body
        links[dst].send_bytes(wire)
        tx[kind] += len(wire)
    def get(src, kind):
        require(links[src].poll(30), "response missing")
        raw = links[src].recv_bytes(maxlength=HEADER.size+1+8*(NLOWER+D*c))
        require(raw[:HEADER.size] == mark(src, owner, kind), "job mismatch")
        rx[kind] += len(raw)
        return raw[HEADER.size:]
    bank = {owner: data}
    for child in children:
        rows = subtrees[child]
        flat = unpack(get(child, 0), len(rows)*(NLOWER+D*c), 2)
        for i, item in zip(rows, np.split(flat, len(rows)), strict=True):
            bank[i] = parse_stats(item, c)
    order_here = subtrees[owner]
    require(sorted(bank) == order_here, "source coverage")
    if parent is None:
        heads, report = solve_root(bank, graph, mu)
        ok = (report["missing"] == 0)
    else:
        send(parent, 0, pack([stats(bank[i]) for i in order_here], 2))
        response = get(parent, 1)
        require(response and response[0] in (0, 1), "qualification")
        ok, report = bool(response[0]), None
        flat = unpack(response[1:], len(order_here)*D*c, 4).reshape(len(order_here), D, c)
        heads = dict(zip(order_here, flat, strict=True))
    for child in children:
        send(child, 1, bytes((ok,))+pack([heads[i] for i in subtrees[child]], 4))
    q = heads[owner]
    pred = (x@q).argmax(1)
    n, count = len(pred), len(pred)*int(ok)
    for child in children:
        more, accepted = COUNTS.unpack(get(child, 2))
        require(more >= accepted and accepted == more*int(ok), "component acceptance")
        n += more
        count += accepted
    if parent is not None:
        send(parent, 2, COUNTS.pack(n, count))
    return dict(tx=tx, rx=rx, q=q, pred=pred, report=report,
                counts=None if parent is not None else (n, count))
