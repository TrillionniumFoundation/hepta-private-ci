"""Tiny exhaustive examples. No archive or evaluations."""
from functools import lru_cache
from itertools import product
import unittest

from .codec import (MAPS, REASONS, Quotient, lengths, words, unpack_map, encode,
                    decode_stream, pack, token)


@lru_cache(None)
def optimal(weights):
    if len(weights) == 1:
        return 0
    # Every nondegenerate binary tree has a bipartition at its root.
    candidates = []
    for split in range(1, 1 << (len(weights)-1)):
        a = tuple(w for i, w in enumerate(weights) if (1 << i) & split)
        b = tuple(w for i, w in enumerate(weights) if not (1 << i) & split)
        candidates.append(optimal(a)+optimal(b))
    return sum(weights)+min(candidates)


class Codec(unittest.TestCase):
    def test_prefix(self):
        for n in range(1, 6):
            for weights in product(range(3), repeat=n):
                depth = lengths(weights)
                symbols = words(depth)
                self.assertEqual(sum(n*f for n, f in zip(depth, weights)), optimal(weights))
                for k, z in symbols.items():
                    self.assertFalse(any(i != k and z.startswith(t) for i, t in symbols.items()))

    def test_roundtrip(self):
        for data in ({r: [0]*8 for r in REASONS},
                     {r: [x+(r-1)*8 for x in range(8)] for r in REASONS},
                     {r: [x & (1 << (r-1)) for x in range(8)] for r in REASONS}):
            q = Quotient(data, {r: [1, 0, 1, 1, 0, 0, 0, 0] for r in REASONS})
            for k in MAPS:
                mapping = unpack_map(k, q.encoder[k])
                encoded = []
                contexts = []
                for r in REASONS:
                    sender = None if k == "blind" else r
                    decoder = None if k == "sender" else r
                    for x, label in enumerate(data[r]):
                        word = encode(mapping, k, sender, x)
                        self.assertEqual(q.recover(k, decoder, token(k, word)), (label, word))
                        encoded.append(word)
                        contexts.append(decoder)
                wire = pack("".join(encoded))
                self.assertEqual(decode_stream(q, k, contexts, wire), encoded)

    def test_different_simulator(self):
        old = {r: [x & 1 for x in range(8)] for r in REASONS}
        new = {r: [(x >> 2) & 1 for x in range(8)] for r in REASONS}
        q = Quotient(old, {r: [1]*8 for r in REASONS})
        for k in MAPS:
            self.assertEqual(encode(q.codes[k], k, 1, 0), encode(q.codes[k], k, 1, 4))
            self.assertNotEqual(new[1][0], new[1][4])
            # Every old cell splits evenly under the new rule; no new decoder can recover it.
            count = sum(max(sum(encode(q.codes[k], k, r, x) == word and new[r][x] == y
                                for x in range(8)) for y in (0, 1))
                        for r in REASONS for word in set(encode(q.codes[k], k, r, x) for x in range(8)))
            self.assertEqual(count, 12)

    def test_side_information(self):
        data = {r: [int(bool(x & (1 << (r-1)))) for x in range(8)] for r in REASONS}
        q = Quotient(data, {r: [1]*8 for r in REASONS})
        self.assertEqual(q.structure["sizes"], [2, 2, 2])
        self.assertEqual(q.structure["blind"], 8)
        self.assertEqual(q.structure["sender"], 2)
