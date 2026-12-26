import tempfile
import unittest
from pathlib import Path

import numpy as np
from policy_tree import AT, PRICE, Tree, lookup
from product import Product

import grouped


def matrix():
    groups = []
    tables = []
    for b in range(4):
        by_group = {}
        tab = {}
        for g in (18, 19) if b < 2 else (2, 3, 6, 7, 8, 9):
            a = 1 + (g % 2)
            second = 3 - a
            q = np.zeros((4, 99))
            leaves = []
            for i in (0, 1):
                pair = []
                for k in (0, 1):
                    z = i * a + k * second
                    j = int(AT[(a, second)][z + 1])
                    q[z, j] = 0.2
                    pair.append(Tree(j))
                leaves.append(Tree(second, True, tuple(pair)))
            by_group[g] = Tree(a, True, tuple(leaves))
            tab[g] = ([1, 1, 1, 1], q)
        groups.append(by_group)
        tables.append(tab)
    return groups, tables


class Routing(unittest.TestCase):
    def test_exhaustive(self):
        groups, tabs = matrix()
        record = {
            "roots": [
                {"deploy_plan": {str(k): t.record() for k, t in block.items()}}
                for block in groups
            ]
        }
        with tempfile.TemporaryDirectory() as d:
            owner = grouped.Bound(Path(d), "order112", record, tabs)
            self.assertEqual(len(owner.nodes), 112)
            self.assertEqual(
                owner.proof["coverage"]["enter"], {"allowed": 16, "tested": 65536}
            )
            for b, rows in enumerate(groups):
                for g, t in rows.items():
                    j, n = lookup(t)
                    for z in range(4):
                        cursor = grouped.Cursor(owner, g)
                        with self.assertRaises(ValueError):
                            cursor.advance(b, 0)
                        node = b
                        for k in (t.step, 3 - t.step):
                            v, read, _, now, go = cursor.propose(node)
                            self.assertEqual((v, read), (k, True))
                            self.assertGreater(go, now + 1e-12)
                            with self.assertRaises(ValueError):
                                cursor.propose(node)
                            with self.assertRaises(ValueError):
                                cursor.advance(node, None)
                            node = cursor.advance(node, int(bool(z & k)))
                        with self.assertRaises(ValueError):
                            cursor.propose(node + 1)
                        self.assertEqual(cursor.propose(node)[2], j[z])
                        with self.assertRaises(ValueError):
                            cursor.propose(node)
                        self.assertEqual(n[z], 2)
            with self.assertRaises(ValueError):
                grouped.Cursor(owner, 2).propose(0)
            # The ABI counts attempts, including a rejected group and 128 rejected messages.
            self.assertEqual(
                owner.program.calls,
                {"enter": 64 + 1, "order": 192, "advance": 128 + 128},
            )

    def test_price_difference(self):
        groups, tabs = matrix()
        for trees, tab in zip(groups, tabs, strict=True):
            p = Product(tab, "flex")
            c = p.column(tuple(trees[g] for g in p.labels))
            for k, (g, (m, s)) in enumerate(grouped.prices(tab, trees).items()):
                alternative = p.column(
                    tuple(trees[h] if h != g else Tree(0) for h in p.labels)
                )
                diff = p.mix((c,), (1,)).h - p.mix((alternative,), (1,)).h
                j, _ = lookup(trees[g])
                modeled = sum(s[z][a] - s[z][0] for z, a in enumerate(j)) - 2 * m.price
                self.assertEqual(modeled * p.prior[k], diff)
                self.assertEqual(float(m.price), PRICE)
                path = (trees[g].step, 3 - trees[g].step)
                with self.assertRaises(ArithmeticError):
                    grouped.counterfactual(m, s, path, (2, 2), Tree(int(AT[path][0])))

    def test_coverage(self):
        trees, tabs = matrix()
        del trees[0][18]
        with self.assertRaises(ValueError):
            grouped.index(trees)
        with self.assertRaises(ValueError):
            grouped.prices(tabs[0], trees[0])


if __name__ == "__main__":
    unittest.main()
