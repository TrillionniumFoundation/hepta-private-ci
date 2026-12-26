"""Small synthetic checks only. Full pricing and deployment use the separate runner."""
import asyncio
from collections import Counter
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ...action import Price
from ..model import forward
from ..prices import objective
from .classes import Catalogue, Head, MIX, REP, TABLE, affine
from .optimize import Relaxation, Search, combine


class CatalogueChecks(unittest.TestCase):
    def test_enumeration(self):
        functions = affine()
        self.assertEqual(len(functions), 104)
        space = Catalogue(6)
        self.assertEqual(space.count, 34220*104)
        for i in (0, 32, 104, 38764, space.count-1):
            head = space.head(i)
            raw = head.encode()
            self.assertEqual(len(raw), 74)
            for x in range(64):
                self.assertEqual(head.predict(x), (space.columns[x] >> i) & 1)
                self.assertEqual(head.predict(x), int(forward(raw, x) >= 0))
        target = sum(1 << x for x in range(64) if x & 7 and x & 56)
        loss, head = space.improve((1 << 64)-1, target, [], 1)
        self.assertEqual(loss, 0)
        self.assertEqual(sum(head.predict(x) << x for x in range(64)), target)
        # An isolated zero vertex as D is feasible with two independent
        # three-bit OR gates. Require all other values to stay S.
        weights = [(x, 1+x%4) for x in range(64)]
        penalty, selected = space.improve(1, 1, weights, 2)
        self.assertEqual(penalty, 0)
        self.assertEqual([x for x in range(64) if selected.predict(x)], [0])
        impossible, absent = space.improve((1 << 64)-1, target, [], 0)
        self.assertEqual((impossible, absent), (0, None))

    def test_same_candidates_not_same_constraints(self):
        g = Relaxation(5, TABLE)
        # Restricted prior with two active masks. An extra zero inquiry
        # leaves both candidates but rules out the always-D model.
        pair = ((7, 0, "any"), (11, 0, "any"))
        state = sum(1 << g.hypotheses.index(h) for h in pair)
        self.assertEqual(g.split(state, 0), (state, 0))
        all_d = Head(((7, 1), (7, 2), (7, 3)), (0, 0, 0, 1))
        self.assertEqual(all_d.predict(0), 1)
        self.assertTrue(all(all_d.predict(x) for x in g.targets))
        legal = g.pool.choose(state, 1, TABLE)
        self.assertEqual(legal[0], 0)
        self.assertEqual(legal[1].predict(0), 0)

    def test_exhaustive_with_history(self):
        # Exhaustively expand every useful inquiry twice without caching,
        # coordinate equivalence or any relaxed bound.
        for kind in (REP, TABLE, MIX):
            g = Relaxation(5, kind)
            if kind == MIX:
                g.pool.catalogue = Catalogue(5)
            for price in ((1, 0), (1, 1)):
                def all_paths(s, support, depth):
                    loss = g.pool.choose(s, support, kind)[0]
                    values = [Price(loss, 0, 0)]
                    if depth:
                        for x in g.menu:
                            a, b = g.split(s, x)
                            if a and b:
                                used = support | (1 << x)
                                values.append(combine(a, b, all_paths(a, used, depth-1),
                                                      all_paths(b, used, depth-1)))
                    return min(values, key=lambda v: objective(v, price))

                state = sum(1 << i for i in (0, 6, 8, 16, 25, 38, 45, 54))
                selected = Search(g, 2, price).fit(state, 0)
                self.assertEqual(selected.value, all_paths(state, 0, 2))


ENV = ("HEPTA_CELL_BIN", "HEPTA_JOURNAL_BIN", "HEPTA_DELIVERY_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "local workers required")
class Native(unittest.TestCase):
    def test_approval_and_withdrawal(self):
        from host.native_cell.exercise import offline
        from ......bridge import opened
        from ......execute import Fixture
        from ...gate import Host
        from ..port import pack
        from .port import session
        worker, journal, binary = [Path(os.environ[k]) for k in ENV]

        async def example(directory):
            with opened(directory/"host.sqlite", worker, journal, create=True) as owner:
                host = Host(owner, binary, 6, approved=True)
                with self.assertRaises(ValueError):
                    await host.lesson(0, Fixture("S"))
                await host.lesson(0, Fixture("S"), approved=True)
                host.freeze()
                head = Head(((7, 1), (56, 1), (13, 2)), (1, 1, 0, -1))
                bundle = pack(host.stamp, head.encode())
                host.issue("leaf", bundle)
                meter = Counter()
                with session(binary, bundle, lambda: host.check("leaf", bundle), meter) as f:
                    self.assertEqual(meter["load_sent"], 1024)
                    for x in (0, 7, 56, 15):
                        self.assertEqual(f(x, "query"), 2*head.predict(x)-1)
                    trial = Fixture("D")
                    with self.assertRaises(ValueError):
                        await host.serve(15, 1, "a"*64, trial)
                    self.assertFalse(trial.actual)
                    self.assertEqual(await host.serve(15, 1, "b"*64, trial, approved=True), 1)
                    owner.revoke(host.teachers[0][2])
                    with self.assertRaises(ValueError):
                        f(15, "query")
                    self.assertEqual(meter["query_n"], 4)
                    with self.assertRaises(ValueError):
                        await host.serve(15, 1, "c"*64, trial, approved=True)
                    self.assertEqual(trial.actual, ["D"])

        with TemporaryDirectory() as tmp, offline():
            asyncio.run(example(Path(tmp)))


if __name__ == "__main__":
    unittest.main()
