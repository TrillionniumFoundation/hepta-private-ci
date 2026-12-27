"""Predeclared synthetic transcript. No filesystem or model access."""
from itertools import product
from random import Random
from struct import pack

Q = 1 << 32
H = Q // 2
LO, HI = -(1 << 63), (1 << 63) - 1
ZERO = bytes(32)
SEED = 790205


def tag(i):
    return i.to_bytes(32, 'little')


def products():
    edges = [LO, LO+1, LO+2, HI, HI-1, HI-2, -Q-1, -Q, -Q+1, -H-1, -H, -H+1,
             -65537, -65536, -65535, -7, -5, -3, -1, 0, 1, 3, 5, 7,
             65535, 65536, 65537, H-1, H, H+1, Q-1, Q, Q+1]
    yield from product(edges, repeat=2)
    for x in range(-1023, 1024, 2):
        for y in (-3*H, -H, H, 3*H):
            yield from ((x, y-1), (x, y), (x, y+1))
    # Exactly half a grid point past the endpoint magnitudes, then adjacent inputs.
    for a, b in ((Q+1, H*(Q-1)), (274177*H, 67280421310721)):
        for sign in (-1, 1):
            for y in (b-1, b, b+1):
                yield sign*a, y
                yield y, sign*a
    r = Random(SEED)
    for bits in (16, 32, 47, 48, 63):
        for _ in range(12000):
            yield r.randrange(-2**bits, 2**bits), r.randrange(-2**bits, 2**bits)
    for _ in range(12000):
        yield r.randrange(LO, HI+1), r.randint(-Q, Q)


def valid():
    x = ((Q//2, 3435973837), (Q//4, 3435973837))
    yield 'signed', (x, Q, -8*Q, 8*Q)
    yield 'signed', (tuple((-a, d) for a, d in x), -Q, -8*Q, 8*Q)
    yield 'clipped', (x, Q, -8*Q, Q)
    for y in (LO, HI):
        yield 'wide', ([(y, Q)]*512, y, LO, HI)
    for n in (2, 512):
        x = [(0, Q), (0, H)]*(n//2)
        yield 'unit', (x, HI, LO, HI)
        x[-1] = (1, 0)
        yield 'zero', (x, HI, LO, HI)
    for lo, hi in ((-4, 4), (-10, -2), (2, 10), (LO, HI)):
        domain = range(lo, hi+1) if hi-lo < 9 else [
            LO, LO+1, LO+2, -Q-1, -Q, -3, -1, 0, 1, 3, Q, Q+1, HI-2, HI-1, HI]
        for instant, terminal, d in product(domain, domain, (0, 1, H-1, H, H+1, Q-1, Q)):
            yield 'one', ([(instant, d)], terminal, lo, hi)
    r = Random(SEED+1)
    for n in range(1, 513):
        lo, hi = [(LO, HI), (-1, 1), (-Q, 16*Q), (1, HI), (LO, -1)][n % 5]
        ev = []
        for i in range(n):
            d = r.randint(0, Q) if i % 4 else r.choice([0, 1, H-1, H, H+1, Q-1, Q])
            x = r.randint(lo, hi) if i % 6 else r.choice([lo, hi])
            ev.append((x, d))
        yield 'horizons', (ev, r.randint(lo, hi), lo, hi)


def invalid():
    yield ([], 0, -1, 1)
    yield ([(0, 0)]*513, 0, -1, 1)
    for lo, hi in ((1, 1), (1, 0), (LO, LO), (HI, HI)):
        yield ([(lo, H)], lo, lo, hi)
    for x in (LO, -2, 2, HI):
        yield ([(0, Q)], x, -1, 1)
        yield ([(x, Q)], 0, -1, 1)
    for d in (LO, -1, Q+1, HI):
        yield ([(0, d)], 0, -1, 1)
    for k in (0, 1, 255, 510, 511):
        for event in ((0, -1), (2, Q), (2, -1)):
            ev = [(0, Q)] * 512
            ev[k] = event
            yield (ev, 0, -1, 1)


def identity(n):
    return [(i, tag(i), tag(1000)) for i in range(1, n+1)]


CONTEXT = tuple(tag(i) for i in range(2001, 2006))


def cases():
    for label, p in valid():
        yield label, p, CONTEXT, identity(len(p[0]))
    for p in invalid():
        yield 'domain', p, CONTEXT, identity(len(p[0]))
    common = ([(1, Q), (0, H)], 0, -1, 1)
    for i in range(5):
        yield 'identity', common, CONTEXT[:i]+(ZERO,)+CONTEXT[i+1:], identity(2)
    for j in (0, 1):
        for k, x in ((0, 0), (0, 2**64-1), (1, ZERO), (2, ZERO)):
            ids = identity(2)
            ids[j] = tuple(x if k == i else a for i, a in enumerate(ids[j]))
            yield 'identity', common, CONTEXT, ids
    ids = identity(2)
    ids[1] = (2, ids[0][1], tag(999))
    yield 'identity', common, CONTEXT, ids
    # Legal repeated preferences, repeated context, shared ids across namespaces and swaps.
    for ctx, rows in (([tag(1)]*5, identity(2)), (CONTEXT, [(1,tag(2),tag(1)), (2,tag(1),tag(1))])):
        yield 'structural_ok', common, ctx, rows
    # Cross earlier and later faults. T=2 is outside the interval, ctx=0 breaks context.
    for t, bad_context, first, second in product((0, 2), (False, True), range(8), range(9)):
        ids, rows = identity(2), list(common[0])
        ctx = CONTEXT if not bad_context else (ZERO,)+CONTEXT[1:]
        for k, fault in enumerate((first, second)):
            seq, e, p = ids[k]
            if fault in (1, 7):
                seq = 0
            if fault in (2, 7):
                e = ZERO
            if fault == 3:
                p = ZERO
            if fault == 8:
                e = ids[0][1]
            if fault in (4, 6, 7, 8):
                rows[k] = (2, Q)
            if fault in (5, 6, 7, 8):
                rows[k] = (rows[k][0], -1)
            ids[k] = (seq, e, p)
        yield 'precedence', (rows, t, -1, 1), ctx, ids


def encode(path):
    events, t, lo, hi = path
    return pack('<Iqqq', len(events), t, lo, hi) + b''.join(pack('<qq', *row) for row in events)


def wire(pairs, paths):
    data = bytearray(pack('<4sII', b'NDU1', len(pairs), len(paths)))
    for row in pairs:
        data += pack('<qq', *row)
    for _, path, ctx, ids in paths:
        data += encode(path)
        data += b''.join(ctx)
        for seq, event, pref in ids:
            data += pack('<Q', seq) + event + pref
    return bytes(data)
