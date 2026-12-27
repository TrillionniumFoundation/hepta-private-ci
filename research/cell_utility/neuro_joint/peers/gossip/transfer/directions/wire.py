"""Tree routing and price accounting. Each centroid's map travels one edge."""
from collections import Counter

import numpy as np

from ..compact.fields import D, N, pack, unpack
from ..compact.version import HEADER
from ..projection.equal import SIZES
from ..selector import check
from ..support.protocol import KEEP, OMIT
from .reduce import (DOWN, GROUPS, LIVE, UP, Frame, children, count, gather, own,
                     root, route)


def body_size(i, down, wide, pool):
    check(0 < i < N, "edge")
    d = D if wide else int(KEEP.sum())
    if pool:
        return d * 4
    if down:
        return GROUPS * (1 + 6*d//8) + (count(i)+1)//2
    return count(i) * (1 + d)


def validate(frame, i, down, pool):
    x, m, wide, mapping = frame
    if pool:
        check(x.shape == (2, D) and (x >= 0).all() and (x <= 65535).all() and
              (x[1] <= x[0]).all() and (wide or not x[:, OMIT].any()), "bad counts")
        return
    k = GROUPS if down else count(i)
    top = DOWN if down else UP
    check(x.shape == (k, D) and (x >= 0).all() and (x <= top).all() and
          (wide or (x[:, OMIT] == (top+1)//2).all()), "bad means")
    check(m.shape == (k,) and (m > 0).all() and m.sum() == (N if down else SIZES[i]), "bad masses")
    if down:
        check(mapping.shape == (count(i),) and (mapping >= 0).all() and
              (mapping < GROUPS).all(), "bad child map")


def encode(token, step, i, down, data, pool):
    validate(data, i, down, pool)
    x, m, wide, mapping = data
    matrix = x if wide else x[:, KEEP]
    if pool:
        body = matrix.astype("<u2").tobytes()
    else:
        body = m.astype("u1").tobytes() + pack(matrix.ravel(), 6 if down else 8)
        if down:
            body += pack(np.pad(mapping, (0, len(mapping) % 2)), 4)
    check(len(body) == body_size(i, down, wide, pool), "body length")
    magic = (b"P" if pool else b"C") + (b"W" if wide else b"S")
    return HEADER.pack(magic, b"D" if down else b"U", token, N, step, len(body)) + body


def parse(token, step, i, down, raw, pool):
    check(len(raw) == HEADER.size, "missing header")
    magic, role, key, n, version, length = HEADER.unpack(raw)
    check(magic[:1] == (b"P" if pool else b"C") and magic[1:] in (b"W", b"S") and
          (role, key, n, version) == (b"D" if down else b"U", token, N, step), "bad header")
    wide = magic[1:] == b"W"
    check(length == body_size(i, down, wide, pool), "format or subtree size")
    return length, wide


def decode(token, step, i, down, raw, pool):
    length, wide = parse(token, step, i, down, raw[:HEADER.size], pool)
    body = raw[HEADER.size:]
    check(len(body) == length, "short frame")
    cols = D if wide else int(KEEP.sum())
    mapping = None
    if pool:
        m = None
        x = np.frombuffer(body, dtype="<u2").astype(np.int64).reshape(2, cols)
    else:
        k = GROUPS if down else count(i)
        m = np.frombuffer(body[:k], dtype="u1").astype(np.int64)
        width = 6 if down else 8
        stop = k + k*width*cols//8
        x = unpack(body[k:stop], width).reshape(k, cols)
        if down:
            entries = unpack(body[stop:], 4)
            check(not entries[count(i):].any(), "mapping padding")
            mapping = entries[:count(i)]
    if not wide:
        fill = 0 if pool else ((DOWN if down else UP)+1)//2
        full = np.full((len(x), D), fill, dtype=np.int64)
        full[:, KEEP] = x
        x = full
    result = Frame(x, m, wide, mapping)
    validate(result, i, down, pool)
    return result


def replay(p, counts, rule, seed):
    pool = rule == "pool"
    token = b"replay06"
    step = LIVE.index((rule, seed)) if (rule, seed) in LIVE else len(LIVE)
    bill = Counter(up=0, down=0, wide_up=0, wide_down=0, frames=0)
    def exchange(i, down, message):
        frame = encode(token, step, i, down, message, pool)
        label = "down" if down else "up"
        bill[label] += len(frame)
        bill["wide_" + label] += int(message.wide)
        bill["frames"] += 1
        result = decode(token, step, i, down, frame, pool)
        check(all(np.array_equal(x, y) for x, y in zip(result, message, strict=True)), "codec")
        return result
    tree, routing, groups = [None]*N, [None]*N, [None]*N
    for i in range(N-1, -1, -1):
        item = own(p[i], counts[i], rule)
        tree[i], routing[i] = gather(i, item, [tree[c] for c in children(i)], rule, seed)
        if i:
            tree[i] = exchange(i, False, tree[i])
    tree[0] = root(tree[0])
    for i in range(N):
        groups[i], outgoing = route(i, routing[i], tree[i])
        for child, packet in zip(children(i), outgoing, strict=True):
            tree[child] = exchange(child, True, packet)
    if not pool:
        check(np.array_equal(np.bincount(groups, minlength=GROUPS), tree[0].counts), "mapping")
    check(all(np.array_equal(t.values, tree[0].values) for t in tree), "table agreement")
    bill["total"] = bill["up"] + bill["down"]
    return tree[0], np.array(groups), dict(bill)
