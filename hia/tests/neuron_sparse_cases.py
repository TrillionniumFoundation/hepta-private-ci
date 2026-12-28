"""Deterministic raw successor cases; all arithmetic expected values come from Rust."""

import random
import struct

Q, H, E = 1 << 24, 8 << 24, 4 << 24
WORD_MAX = (1 << 64)-1


def words(*values):
    return struct.pack("<" + "Q"*len(values), *(value & WORD_MAX for value in values))


def request(width=5, top_k=1, previous=False, rates=(Q//2, Q//2, Q//2, Q//2, Q//2, Q//2),
            minimum=-H, maximum=H, vectors=None, edges=()):
    if vectors is None:
        vectors = [[0]*width for _ in range(7)]
    assert len(vectors) == 7 and all(len(row) == width for row in vectors)
    return words(1, width, top_k, len(edges), int(previous), *rates, minimum, maximum,
                 *(value for row in vectors for value in row),
                 *(value for edge in edges for value in edge))


def valid_edges(width, rng, maximum=4096):
    result = []
    for target in range(width):
        sources = list(range(width))
        sources.remove(target)
        rng.shuffle(sources)
        count = min(rng.randrange(0, min(width, 18)), maximum-len(result))
        remaining = Q
        for source in sources[:count]:
            weight = rng.randrange(remaining+1)
            result.append((source, target, weight))
            remaining -= weight
    return result


def cases():
    widths = (5, 6, 9, 10, 17, 63, 64, 100, 127, 128, 255, 256)
    profiles = ((0,)*6, (Q,)*6, (Q//2,)*6, (1,)*6,
                (Q-1,)*6, (Q//2-1, Q//2+1, Q//2, 0, Q, Q//2+1),
                (Q, 0, Q, Q, 0, Q), (0, Q, 0, 0, Q, 0))
    for width in widths:
        for top_k in sorted({(width+99)//100, width//5, ((width+99)//100+width//5)//2}):
            for rates in profiles:
                for previous in (False, True):
                    vectors = [
                        [(-H, -Q, -1, 0, 1, Q, H)[i % 7] for i in range(width)],
                        [(H, Q, 1, 0, -1, -Q, -H)[i % 7] for i in range(width)],
                        [(H, -H, 3, -3, Q, -Q)[i % 6] for i in range(width)],
                        [H if i % 3 == 0 else Q if i % 3 == 1 else 0 for i in range(width)],
                        [0 if i % 2 else Q for i in range(width)],
                        [(-H, 0, H)[i % 3] for i in range(width)],
                        [(-E, -3, 0, 3, E)[i % 5] for i in range(width)],
                    ]
                    edges = [((i+1) % width, i, Q) for i in range(width)]
                    yield request(width, top_k, previous, rates, vectors=vectors, edges=edges)
            for value in (-H, -Q, -1, 0, 1, Q, H):
                for minimum, maximum in ((-H, H), (-Q, -Q), (Q, Q), (0, 0)):
                    vectors = [[value]*width, [-value]*width,
                               [0]*width, [0]*width, [0]*width,
                               [0]*width, [0]*width]
                    yield request(width, top_k, minimum=minimum, maximum=maximum, vectors=vectors)
    for decay in (Q//2-1, Q//2, Q//2+1):
        for old in (-7, -5, -3, -1, 0, 1, 3, 5, 7):
            for drive in (-3, -1, 0, 1, 3):
                vectors = [[drive]*5, [0]*5, [old]*5, [1]*5, [1]*5, [0]*5, [old]*5]
                yield request(previous=True, rates=(decay,)*6, vectors=vectors)
    dense = [((target+delta) % 256, target, Q//16)
             for target in range(256) for delta in range(1, 17)]
    for previous in (False, True):
        for sign in (-1, 1):
            vectors = [[sign*H]*256, [-sign*H]*256, [sign*H]*256,
                       [H]*256, [Q]*256, [-H]*256, [sign*E]*256]
            yield request(256, 51, previous, rates=(Q,)*6, vectors=vectors, edges=dense)
    # The raw frame admits duplicate edges and per-row sums above Q. Public
    # SparseConfig rejects these before invocation. Exercise the larger bounded
    # raw domain without representing these inputs as valid product configs.
    expanded = [(0, 1, Q)]*4096
    yield request(5, 1, True, rates=(Q,)*6,
                  vectors=[[H]*5, [0]*5, [H]*5, [H]*5, [Q]*5, [-H]*5, [E]*5],
                  edges=expanded)
    rng = random.Random(0x4E4555524F4E5F535041525345)
    for index in range(1400):
        width = rng.choice(widths)
        top_k = rng.randint((width+99)//100, width//5)
        minimum, maximum = sorted((rng.randint(-H, H), rng.randint(-H, H)))
        rates = tuple(rng.choice((0, 1, Q//2-1, Q//2, Q//2+1, Q-1, Q, rng.randrange(Q+1)))
                      for _ in range(6))
        vectors = [[rng.randint(-H, H) for _ in range(width)] for _ in range(7)]
        vectors[3] = [rng.randint(0, H) for _ in range(width)]
        vectors[4] = [rng.randint(0, Q) for _ in range(width)]
        vectors[5] = [rng.randint(minimum, maximum) for _ in range(width)]
        vectors[6] = [rng.randint(-E, E) for _ in range(width)]
        yield request(width, top_k, bool(index % 2), rates, minimum, maximum,
                      vectors, valid_edges(width, rng))
