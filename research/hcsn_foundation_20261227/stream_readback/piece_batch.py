"""Offline batching for known, ordered, immutable byte-range requests.

The caller supplies trusted piece identities for one snapshot and consumes
each completed batch before starting the next. No network or publication.
"""
from hashlib import sha256

MAX_REQUESTS = 2048
MAX_SEGMENTS = 32768
MAX_STAGED = 32 << 20
MAX_PIECE = 16 << 20


def _check(ok):
    if not ok:
        raise ValueError("piece batch bounds or identity")


def _parts(extents, width, sizes, pins):
    for file, start, length in extents:
        _check(all(type(v) is int and v >= 0 for v in (file, start, length)))
        _check(file < len(sizes) and start + length <= sizes[file])
        cursor = start
        while cursor < start + length:
            slot, offset = divmod(cursor, width)
            key = pins[file, slot]
            size, digest = key
            _check(type(size) is int and size == min(width, sizes[file] - slot * width))
            _check(type(digest) is bytes and len(digest) == 32)
            n = min(size - offset, start + length - cursor)
            yield key, file, slot, offset, n
            cursor += n


def _limits(width, sizes, budget):
    _check(type(width) is int and 0 < width <= MAX_PIECE)
    _check(type(budget) is int and 0 < budget <= MAX_STAGED)
    _check(len(sizes) <= 4096 and all(type(n) is int and n >= 0 for n in sizes))


def partition(requests, width, sizes, pins, budget):
    """Minimize whole-piece payload, then batch count, for contiguous cold batches."""
    _limits(width, sizes, budget)
    _check(len(requests) <= MAX_REQUESTS)
    keys, lengths = [], []
    total = 0
    for row in requests:
        _check(0 < len(row) <= 2)
        seen = set()
        length = 0
        for key, _, _, _, n in _parts(row, width, sizes, pins):
            total += 1
            length += n
            _check(total <= MAX_SEGMENTS and length <= budget)
            seen.add(key)
        keys.append(seen)
        lengths.append(length)
    costs = [(0, 0, 0)]
    for end in range(1, len(keys) + 1):
        seen = set()
        charge = used = 0
        best = None
        for start in range(end - 1, -1, -1):
            used += lengths[start]
            if used > budget:
                break
            for key in keys[start]:
                if key not in seen:
                    seen.add(key)
                    charge += key[0]
            previous, count, _ = costs[start]
            choice = (previous + charge, count + 1, start)
            if best is None or choice < best:
                best = choice
        _check(best is not None)
        costs.append(best)
    groups = []
    end = len(keys)
    while end:
        start = costs[end][2]
        groups.append((start, end))
        end = start
    return costs[-1][0], tuple(reversed(groups))


def gather(requests, width, sizes, pins, budget, fetch):
    """Return per-request bytearrays in original order and actual piece accounting.

    A single request is a tuple of one or two (file, byte offset, length)
    triples. The caller keeps requests, sizes and pins immutable. The budget
    covers output bytearrays only. One scratch piece and metadata are extra.
    """
    _limits(width, sizes, budget)
    _check(len(requests) <= MAX_REQUESTS)
    outputs, routes = [], {}
    total = used = 0
    for i, row in enumerate(requests):
        _check(0 < len(row) <= 2)
        length = 0
        for key, file, slot, offset, n in _parts(row, width, sizes, pins):
            total += 1
            used += n
            _check(total <= MAX_SEGMENTS and used <= budget)
            routes.setdefault(key, (file, slot, []))[2].append((i, length, offset, n))
            length += n
        outputs.append(bytearray(length))
    loaded = 0
    for (size, digest), (file, slot, destinations) in routes.items():
        data = fetch(file, slot)
        _check(type(data) is bytes and len(data) == size and sha256(data).digest() == digest)
        loaded += size
        for i, pos, offset, n in destinations:
            outputs[i][pos:pos+n] = memoryview(data)[offset:offset+n]
        del data
    return outputs, loaded, len(routes)
