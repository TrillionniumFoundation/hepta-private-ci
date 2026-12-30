"""Synthetic only, independent raw sum oracle. Run python -B graph_delta_checks.py."""
import itertools
import random
import unittest

if __package__:
    from . import graph_delta as g
else:
    import graph_delta as g


class Probe:
    def __init__(self, n, edges):
        self.adj = [[] for _ in range(n + 1)]
        for x, y in edges:
            assert 1 <= x < y <= n and x not in self.adj[y]
            self.adj[x].append(y)
            self.adj[y].append(x)
        self.degrees = tuple(map(len, self.adj[1:]))
        self.calls = {}
        self.bits = 0

    def ask(self, i, k):
        assert 1 <= i < len(self.adj) and 1 <= k <= 5
        assert self.calls.get(i, 0) == k - 1
        self.calls[i] = k
        x = sum(v ** k for v in self.adj[i])
        self.bits += max(1, x.bit_length())
        return x


def replay(n, target, **kw):
    p = Probe(n, target)
    decoded = g.recover(p.degrees, p.ask, **kw)
    assert decoded == target
    return p


def switch(graph, a, b, c, d):
    before = {tuple(sorted(pair)) for pair in [(a, b), (c, d)]}
    after = {tuple(sorted(pair)) for pair in [(a, c), (b, d)]}
    assert len({a, b, c, d}) == 4 and before <= graph and not (after & graph)
    return (graph - before) | after


def balanced_collision(level):
    # Even/odd binary digit sums cancel for powers 0..level on each half.
    m = 1 << (level + 1)
    cross = [(1 + i, 1 + m + j, (i.bit_count() + j.bit_count()) % 2)
             for i in range(m) for j in range(m)]
    old = {(i, j) for i, j, b in cross if b}
    target = {(i, j) for i, j, b in cross if not b}
    return 2 * m, old, target


class Checks(unittest.TestCase):
    def test_exhaustive_n4(self):
        edges = list(itertools.combinations(range(1, 5), 2))
        graphs = [{e for i, e in enumerate(edges) if code >> i & 1} for code in range(64)]
        for y in graphs:
            replay(4, y)
            for x in graphs:
                m = len(x ^ y)
                replay(4, y, old=x, max_changes=m)
                replay(4, y, old=x, strict_min=False, max_changes=max(5, m))

    def test_random_general(self):
        rng = random.Random(23589)
        for trial in range(260):
            n = rng.randrange(6, 35)
            all_edges = list(itertools.combinations(range(1, n + 1), 2))
            p = rng.random()
            old = {e for e in all_edges if rng.random() < p}
            target = old ^ set(rng.sample(all_edges, rng.randrange(6)))
            replay(n, target, old=old, max_changes=5, strict_min=False)
            # >5 changes allowed under the LOCAL promise only.
            labels = list(range(1, n + 1))
            rng.shuffle(labels)
            changes = {tuple(sorted((labels[i], labels[(i + j) % n])))
                       for i in range(n) for j in (1, 2)}
            replay(n, old ^ changes, old=old, local_limit=4, strict_min=False)

    def test_rational_orders(self):
        # Exercise every signed decomposition with a+b <= 5, both orientations.
        rng = random.Random(254)
        for a in range(6):
            for b in range(6 - a):
                for _ in range(80):
                    labels = rng.sample(range(1, 257), 22)
                    previous, available = set(labels[11:]), set(labels)
                    drops, adds = set(labels[11:11 + b]), set(labels[:a])
                    signed = [sum(x**k for x in adds) - sum(y**k for y in drops)
                              for k in range(1, 6)]
                    self.assertEqual(g._propose(a - b, min(a, b), signed[:a+b],
                                                previous, available), (previous - drops) | adds)
                    for smaller in range(min(a, b)):
                        self.assertIsNone(g._propose(a - b, smaller,
                                                    signed[:max(a, b) + smaller],
                                                    previous, available))

    def test_boundaries(self):
        replay(1, set())
        replay(256, set(itertools.combinations(range(1, 257), 2)), order_cap=0)
        full = {(i, j) for i in range(1, 7) for j in range(7, 13)}
        target = switch(full, 1, 7, 2, 8)
        with self.assertRaises(g.Refusal):
            replay(12, full)
        with self.assertRaises(g.Refusal):
            replay(12, target, old=full, max_changes=4)
        p = replay(12, target, old=full, max_changes=4, strict_min=False)
        self.assertLessEqual(max(p.calls.values()), 2)
        self.assertEqual(replay(12, full, old=full, max_changes=3,
                                strict_min=False).calls, {})
        with self.assertRaises(g.Refusal):
            replay(12, target, old=full, max_changes=4, strict_min=False, order_cap=1)

    def test_two_switches_balanced_budget9(self):
        full = {(i, j) for i in range(1, 9) for j in range(9, 17)}
        target = switch(switch(full, 1, 9, 2, 10), 1, 11, 3, 12)
        self.assertEqual(len(full ^ target), 8)
        self.assertEqual(Probe(16, full).degrees, Probe(16, target).degrees)
        p = replay(16, target, old=full, max_changes=9, order_cap=4, strict_min=False)
        self.assertLessEqual(max(p.calls.values()), 4)

    def test_invisible(self):
        for level in (1, 5):
            n, old, target = balanced_collision(level)
            before, after = Probe(n, old), Probe(n, target)
            self.assertNotEqual(old, target)
            self.assertEqual(before.degrees, after.degrees)
            for u in range(1, n + 1):
                for k in range(1, level + 1):
                    self.assertEqual(before.ask(u, k), after.ask(u, k))
            if level == 1:
                replay(n, target, old=old, max_changes=16)
            else:
                with self.assertRaises(g.Refusal):
                    replay(n, target, old=old, max_changes=4096, strict_min=False)

    def test_bad_bounds(self):
        # Counterexample to certification in the absence of a valid drift promise.
        prior = {(1, 2), (3, 4)}
        target = switch(prior, 1, 2, 3, 4)
        oracle = Probe(4, target)
        misleading = g.recover(oracle.degrees, oracle.ask, old=prior, max_changes=3)
        self.assertEqual(misleading, prior)
        self.assertNotEqual(misleading, target)
        self.assertFalse(oracle.calls)
        with self.assertRaises(g.Refusal):
            replay(4, set(), old=prior, max_changes=1)
        with self.assertRaises(g.Refusal):
            replay(4, prior, old=set(), local_limit=0)
        with self.assertRaises(g.Refusal):
            g.recover((1, 1, 1, 1), lambda i, k: 999)
        with self.assertRaises(g.Refusal):
            g.recover((2, 2, 2, 0), lambda i, k: 0, old=set(), max_changes=2)
        with self.assertRaises(g.Refusal):
            g.recover((1, 0), lambda i, k: 0)
        with self.assertRaises(ValueError):
            g.recover((1, 1), lambda i, k: 0, old=[(1, 2), (2, 1)])


if __name__ == '__main__':
    unittest.main(verbosity=2)
