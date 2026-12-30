"""Exhaustive row checks and synthetic graph tests. No data dependencies."""
from collections import Counter
from itertools import combinations
import random
import unittest

if __package__:
    from . import graph_cert as g
else:
    import graph_cert as g


class Probe:
    def __init__(self, n, graph):
        self.rows = [[] for _ in range(n + 1)]
        for i, j in graph:
            assert 1 <= i < j <= n and j not in self.rows[i]
            self.rows[i].append(j)
            self.rows[j].append(i)
        self.degrees = tuple(len(row) for row in self.rows[1:])
        self.calls = {}
        self.bits = 0

    def ask(self, i, k):
        assert 1 <= i < len(self.rows) and 1 <= k <= 5
        assert self.calls.get(i, 0) + 1 == k
        self.calls[i] = k
        answer = sum(x ** k for x in self.rows[i])
        self.bits += max(1, answer.bit_length())
        return answer


def paired(n, prior, truth):
    records = {}
    for method in ("static", "separator", "exact", "hybrid"):
        probe = Probe(n, truth)
        stats = {}
        old = prior if method in ("separator", "hybrid") else None
        result = g.recover(probe.degrees, probe.ask, old=old, method=method, stats=stats)
        assert result == truth
        records[method] = (probe, stats)
    base, sep, exact, hybrid = (records[name][0].calls for name in records)
    assert list(base) == list(sep) == list(exact) == list(hybrid)
    assert all(exact[i] == hybrid[i] <= sep[i] <= base[i] for i in base)
    return records


def blind_four():
    # Disjoint five-element spectra with equal first four moments.
    a, b = (0, 4, 8, 16, 17), (1, 2, 10, 14, 18)
    left = [(1 + x, group) for group, block in enumerate((a, b)) for x in block]
    right = [(20 + x, group) for group, block in enumerate((a, b)) for x in block]
    prior = {(x, y) for x, i in left for y, j in right if i != j}
    truth = {(x, y) for x, i in left for y, j in right if i == j}
    return 38, prior, truth


def sparse(n, rng):
    edges = set()
    for i in range(1, n):
        for j in rng.sample(range(i + 1, n + 1), rng.randrange(min(5, n-i) + 1)):
            edges.add((i, j))
    return edges


class Checks(unittest.TestCase):
    def test_shortest_prefix_exhaustive(self):
        samples = [tuple(range(1, 13)), (1, 2, 4, 5, 7, 9, 12, 15, 22, 23, 249, 256)]
        rng = random.Random(7257)
        for labels in samples:
            for d in range(1, 6):
                rows = list(combinations(labels, d))
                powers = {row: tuple(sum(x**k for x in row) for k in range(1, d+1))
                          for row in rows}
                counts = Counter(v[:k] for v in powers.values() for k in range(1, d+1))
                for target, v in powers.items():
                    minimum = next(k for k in range(1, d+1) if counts[v[:k]] == 1)
                    for old, method in ((set(target), "hybrid"),
                                        (set(rng.choice(rows)), "hybrid"),
                                        (None, "exact")):
                        asked = []

                        def read(k):
                            asked.append(k)
                            return v[k-1]

                        row, _ = g._row(labels, d, read, old, method)
                        self.assertEqual(row, target)
                        self.assertEqual(asked, list(range(1, minimum + 1)))

    def test_separator(self):
        labels = (1, 2, 3, 6, 9, 10, 18, 51, 256)
        for d in range(1, 6):
            for subset in combinations(labels, d):
                old = set(subset)
                c = g.separator(labels, old)
                changes = sum((i in old) != (j in old) for i, j in zip(labels, labels[1:]))
                self.assertEqual(changes, len(c)-1)
                for x in labels:
                    value = sum(w*x**k for k, w in enumerate(c))
                    self.assertTrue(value < 0 if x in old else value > 0)

    def test_exhaustive_small(self):
        edges = list(combinations(range(1, 5), 2))
        graphs = [{e for k, e in enumerate(edges) if mask >> k & 1} for mask in range(64)]
        for truth in graphs:
            for old in graphs:
                paired(4, old, truth)

    def test_prior_arbitrary(self):
        rng = random.Random(5621)
        for i in range(100):
            n = rng.randrange(6, 48)
            truth = sparse(n, rng)
            prior = {pair for pair in combinations(range(1, n+1), 2)
                     if rng.random() < (0.15 if i % 2 else 0.7)}
            paired(n, prior, truth)
        paired(1, set(), set())
        paired(256, set(), set(combinations(range(1, 257), 2)))

    def test_fourth_insufficient(self):
        n, prior, truth = blind_four()
        x, y = Probe(n, prior), Probe(n, truth)
        self.assertNotEqual(prior, truth)
        self.assertEqual(x.degrees, y.degrees)
        self.assertEqual(x.degrees.count(5), 20)
        for i in range(1, n+1):
            for k in range(1, 5):
                self.assertEqual(x.ask(i, k), y.ask(i, k))
            self.assertEqual(x.ask(i, 5) != y.ask(i, 5), x.degrees[i-1] != 0)
        paired(n, prior, prior)
        for probe, _ in paired(n, prior, truth).values():
            self.assertEqual(probe.calls[1], 5)

    def test_bad_input(self):
        full = {(i, j) for i in range(1, 7) for j in range(7, 13)}
        for method in ("static", "separator", "exact", "hybrid"):
            p = Probe(12, full)
            with self.assertRaises(g.Refusal):
                g.recover(p.degrees, p.ask, old=full, method=method)
            self.assertFalse(p.calls)
            with self.assertRaises(g.Refusal):
                g.recover((2, 2, 2, 2), lambda i, k: 0, method=method)
            with self.assertRaises(g.Refusal):
                g.recover((2, 2, 2, 2), lambda i, k: 10**99, method=method)
        with self.assertRaises(ValueError):
            g.recover((1, 1), lambda i, k: 0, old=[(1, 2), (2, 1)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
