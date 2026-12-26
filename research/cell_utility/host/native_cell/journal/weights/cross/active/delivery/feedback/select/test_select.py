from collections import Counter
from fractions import Fraction
import asyncio
import os
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
import unittest

from ..policy import MAIN, SUPPORT, UNIVERSE, WORLDS
from .threshold import Market, RULES, direct, release


def complete(state, order, method, menu, levels):
    result = {(direct(state, order, method), 0, 0)}
    if levels:
        for x in menu:
            half = state & SUPPORT[x]
            if not half or half == state:
                continue
            a = complete(half, order, method, menu, levels-1)
            b = complete(state ^ half, order, method, menu, levels-1)
            for e, c, steps in a:
                for f, d, other in b:
                    result.add((e+f, c+d+state.bit_count()+half.bit_count(),
                                steps+other+state.bit_count()))
    return result


class Algebra(unittest.TestCase):
    def test_release(self):
        self.assertEqual([release(i, "odd") for i in range(4)], [1, None, 3, None])
        self.assertEqual([release(0, m) for m in RULES], [1, 1, None, 2, 5])
        bit = (1 << 0) | (1 << 3)  # same rule and mask, opposite orientations
        self.assertEqual([direct(bit, MAIN[:7], m) for m in RULES], [1, 1, 7, 2, 5])

    def test_small_oracle(self):
        menu = (0, 1, 3, 8, 12, 63)
        root = sum(1 << i for i in (0, 3, 5, 10, 21, 38, 47, 62))
        for method in RULES:
            order = MAIN[:7]
            market = Market(order, method, depth=3, root=root, menu=menu)
            report = market.analyze()
            all_costs = complete(root, order, method, menu, 3)
            rate = max(Fraction(market.none-e, r) for e, r, q in all_costs if q)
            self.assertEqual(rate, Fraction(report["rate"]))
            expected = min(all_costs, key=lambda a: (a[0]+a[1], a[1], a[2]))
            self.assertEqual(tuple(report["unit"][k] for k in ("errors", "reads", "demos")),
                             expected)
            self.assertEqual(market.solve(rate).reads, 0)
            if rate > 0:
                self.assertGreater(market.solve(rate*Fraction(999, 1000)).reads, 0)


ENV = ("HEPTA_CELL_BIN", "HEPTA_DELIVERY_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "local binaries required")
class Native(unittest.TestCase):
    def test_reuse_and_revoke(self):
        from host.native_cell.exercise import offline
        from .......execute import Fixture
        from ..ledger import opened
        from ..run import loaded
        from .run import divided, retract
        paths = tuple(Path(os.environ[k]) for k in ENV)

        async def case(ledger):
            task = token_hex(32)
            self.assertTrue(divided(UNIVERSE, 7))
            with loaded(ledger, Counter()) as (first, f):
                self.assertEqual(f(7, "query"), -1)
                reply = await ledger.execute("service", 7, 0, task, Fixture("D"),
                                             approved=True, observe=True, snapshot=first)
                self.assertEqual(reply, (2, 1))
            self.assertFalse(divided(SUPPORT[7], 7))
            with loaded(ledger, Counter()) as (new, f):
                for _ in range(2):
                    self.assertEqual(f(7, "query"), 1)
                    reply = await ledger.execute("service", 7, 1, token_hex(32), Fixture("D"),
                                                 approved=True, observe=False, snapshot=new)
                    self.assertEqual(reply, (1, None))
                    ledger.check(new)
            self.assertEqual(ledger.meter["feedback_n"], 1)
            seen = Counter()
            _, _, after = await retract(ledger, (task, 7), [], [(task, 7, 1)], WORLDS[0], seen)
            self.assertEqual(after[0], UNIVERSE)
            self.assertEqual(seen["duplicates_blocked"], 1)

        with TemporaryDirectory() as tmp, offline(), opened(Path(tmp), *paths, "vote") as obj:
            asyncio.run(case(obj))


if __name__ == "__main__":
    unittest.main()
