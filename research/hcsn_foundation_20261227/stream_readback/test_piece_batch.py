from hashlib import sha256
from itertools import product
import unittest

from piece_batch import gather, partition


class Pieces(unittest.TestCase):
    def setUp(self):
        self.data = (b"abcdefghabc", b"abcdxy", b"ijklmnop")
        self.sizes = tuple(map(len, self.data))
        self.calls = []
        self.keys = {}
        for i, src in enumerate(self.data):
            for j in range(0, len(src), 4):
                piece = src[j:j+4]
                self.keys[i, j//4] = (len(piece), sha256(piece).digest())
        self.args = (4, self.sizes, self.keys)

    def fetch(self, i, j):
        self.calls.append((i, j))
        return self.data[i][4*j:4*j+4]

    def test_same_content_and_crossing(self):
        rows = [((0, 1, 10), (1, 3, 3)), ((1, 0, 4),)]
        arrays, size, count = gather(rows, *self.args, 17, self.fetch)
        self.assertEqual(arrays, [b"bcdefghabcdxy", b"abcd"])
        self.assertEqual((size, count, len(self.calls)), (13, 4, 4))

    def test_all_local_ranges(self):
        for i, src in enumerate(self.data):
            for a in range(len(src)+1):
                for b in range(a, len(src)+1):
                    rows = [((i, a, b-a),)]
                    arrays, size, _ = gather(rows, *self.args, len(src), self.fetch)
                    self.assertEqual(arrays, [src[a:b]])
                    self.assertEqual(partition(rows, *self.args, len(src)), (size, ((0, 1),)))

    def test_empty_trace(self):
        self.assertEqual(partition([], *self.args, 1), (0, ()))
        self.assertEqual(gather([], *self.args, 1, self.fetch), ([], 0, 0))

    def test_preflight(self):
        for row in [((1, 2, 5),), ((2, -1, 1),), ((2, 0, 5),), ((True, 0, 1),)]:
            with self.assertRaises(ValueError):
                gather([row], *self.args, 4, self.fetch)
            with self.assertRaises(ValueError):
                partition([row], *self.args, 4)
        self.assertEqual(self.calls, [])

    def test_incomplete_fetch(self):
        for data in (b"", b"xy", b"1234"):
            with self.assertRaises(ValueError):
                gather([((0, 0, 1),)], *self.args, 1, lambda i, j: data)

    def test_optimal_cuts(self):
        # Exhaust all 16 partitions of each length-five trace, with a short tail.
        for seq in product(((0, 0, 1), (1, 1, 2), (0, 8, 3)), repeat=5):
            rows = [(item,) for item in seq]
            for budget in (3, 5, 8):
                best = []
                for mask in range(16):
                    cuts = [0]+[k+1 for k in range(4) if mask >> k & 1]+[5]
                    groups = [seq[i:j] for i, j in zip(cuts, cuts[1:])]
                    if all(sum(n for _, _, n in group) <= budget for group in groups):
                        sets = [{self.data[i][a//4*4:a//4*4+4] for i, a, _ in g} for g in groups]
                        best.append((sum(sum(map(len, s)) for s in sets), len(groups)))
                value, parts = partition(rows, *self.args, budget)
                self.assertEqual((value, len(parts)), min(best))
                self.assertEqual([k for a,b in parts for k in range(a,b)], list(range(5)))
                self.assertEqual(value, sum(gather(rows[a:b], *self.args, budget, self.fetch)[1]
                                            for a,b in parts))


if __name__ == "__main__":
    unittest.main()
