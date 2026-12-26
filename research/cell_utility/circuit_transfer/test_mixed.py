from itertools import product
import unittest

import numpy as np

from gather import layout
from mixed_pack import Cost, Planner, ROUTES, RULES


def planner(topology, offset, route, prices, head_cost):
    # Keep byte lengths fixed. Test optimizer independently of zlib and model fitting.
    order = (0, 1, 2, 3)
    parents, groups = layout(order, topology, offset, route)
    p = Planner.__new__(Planner)
    p.children = {i: [j for j in order if parents[j] == i] for i in order}
    p.groups, p.parents = groups, parents
    p.sources = {i: len(order)-len(groups[i]) for i in order}
    p.models = {i: bytes(head_cost[i]) for i in order}
    p.complements = {i: bytes(prices[i]) for i in order}
    return p


class Delivery(unittest.TestCase):
    def test_all_trees(self):
        rng = np.random.default_rng(117)
        trees = []
        for graph in range(64):
            if graph.bit_count() != 3:
                continue
            try:
                layout((0, 1, 2, 3), graph, 0, "tree")
            except ValueError:
                continue
            trees.append(graph)
        self.assertEqual(len(trees), 16)
        for g, offset, mode in product(trees, range(4), ROUTES):
            p = planner(g, offset, mode, *rng.integers(1, 5001, size=(2, 4)).tolist())
            for r in RULES:
                self.assertEqual(p.choose(offset, r)[0], p.brute(offset, r))
            free = p.choose(offset, "bytes")[0]
            paid = p.choose(offset, "price")[0]
            self.assertLessEqual(free.wire, paid.wire)
            self.assertLessEqual(paid.wire, p.choose(offset, "models")[0].wire)
            self.assertLessEqual(paid.copies, free.copies)

    def test_greedy_is_suboptimal(self):
        # 0--1--2--3. Copying the first edge costs 10 extra but lets the other two save 90 each.
        p = planner(41, 0, "tree", [0, 110, 10, 10], [0, 100, 100, 100])
        self.assertEqual(p.choose(0, "bytes")[0], Cost(3*17+130, 3, 6))
        self.assertEqual(p.choose(0, "price")[0], Cost(3*17+300, 0, 0))

    def test_tie(self):
        p = planner(41, 0, "tree", [0, 10, 10, 10], [0, 10, 10, 10])
        self.assertEqual(p.choose(0, "bytes")[0].copies, 0)
        with self.assertRaises(ValueError):
            p.choose(0, "undefined")
