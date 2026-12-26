import asyncio
from collections import Counter
from fractions import Fraction
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ..action import Price
from ..tree import outcomes
from .model import bit, choose, direct, encode, forward, parse
from .prices import crossing, key, lower_lines, objective


class Prices(unittest.TestCase):
    def test_intermediate(self):
        options = [Price(10, 1, 1), Price(2, 13, 9), Price(0, 22, 12)]
        solve = lambda h: min(options, key=lambda k: objective(k, key(h)))
        self.assertEqual(lower_lines(solve), options)
        self.assertEqual(crossing(*options[:2]), Fraction(3, 2))
        self.assertEqual(crossing(*options[1:]), Fraction(9, 2))
        self.assertEqual(solve(Fraction(3, 2)), options[1])
        with self.assertRaises(ValueError):
            key(0)

    def test_concurrent_intersections(self):
        options = [Price(8, 1, 1), Price(4, 9, 5), Price(0, 17, 10)]
        solve = lambda h: min(options, key=lambda k: objective(k, key(h)))
        self.assertEqual(lower_lines(solve), [options[0], options[-1]])


def many():
    return tuple(c for c in outcomes(6) if c[1:] == (0, "parity"))


class Votes(unittest.TestCase):
    def test_three_bits_are_not_enough(self):
        c = ((7, 0, "any"), (56, 0, "any"))
        targets = [x for x in range(64) if 3 <= x.bit_count() < 6]
        raw, name, stats, costs = choose(6, c, ((0, 0), (63, 1)), targets, audit=True)
        self.assertEqual((name, stats["table"], stats["rep_free"]), ("sum", False, True))
        self.assertEqual(costs["errors"], 2)
        self.assertEqual(parse(raw)[0], 2)
        self.assertEqual(forward(raw, 7), -4096)
        self.assertEqual(forward(raw, 56), -4096)

    def test_cancellation_and_wide(self):
        raw = encode(list(map(direct, outcomes(6))))
        self.assertEqual((parse(raw)[0], len(raw)), (1, 42))
        self.assertTrue(all(forward(raw, x) == -4096 for x in range(64)))
        raw = encode(list(map(direct, many())))
        self.assertEqual((parse(raw)[0], len(raw)), (60, 986))
        self.assertTrue(all(int(forward(raw, x) >= 0) == bit(many(), x) for x in range(64)))

    def test_single_candidate(self):
        for c in outcomes(5):
            raw, name = choose(5, (c,), (), range(32))
            self.assertEqual(name, "representative")
            self.assertTrue(all(int(forward(raw, x) >= 0) == bit((c,), x) for x in range(32)))


ENV = ("HEPTA_CELL_BIN", "HEPTA_JOURNAL_BIN", "HEPTA_DELIVERY_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "three local workers required")
class Native(unittest.TestCase):
    def test_withdrawal(self):
        from host.native_cell.exercise import offline
        from .....bridge import opened
        from .....execute import Fixture
        from ..gate import Host
        from .port import pack, session

        teacher, journal, binary = [Path(os.environ[k]) for k in ENV]

        async def check(directory):
            with opened(directory/"host.sqlite", teacher, journal, create=True) as owner:
                with self.assertRaises(ValueError):
                    Host(owner, binary, 6)
                host = Host(owner, binary, 6, approved=True)
                untouched = Fixture("S")
                with self.assertRaises(ValueError):
                    await host.lesson(0, untouched)
                self.assertFalse(untouched.actual)
                self.assertEqual(await host.lesson(0, Fixture("S"), approved=True), (0, -1))
                host.freeze()
                model = pack(host.stamp, encode(list(map(direct, many()))))
                host.issue("leaf", model)
                meter = Counter()
                with session(binary, model, lambda: host.check("leaf", model), meter) as predict:
                    self.assertEqual(predict(0, "support"), -1)
                    self.assertEqual(predict(63, "query"), 1)
                    with self.assertRaises(ValueError):
                        await host.serve(7, 1, "a"*64, untouched)
                    self.assertFalse(untouched.actual)
                    owner.revoke(host.teachers[0][2])
                    with self.assertRaises(ValueError):
                        predict(7, "query")
                    self.assertEqual(meter["query_n"], 1)
                    with self.assertRaises(ValueError):
                        await host.serve(7, 1, "a"*64, untouched, approved=True)
                    self.assertFalse(untouched.actual)

        with TemporaryDirectory() as tmp, offline():
            asyncio.run(check(Path(tmp)))


if __name__ == "__main__":
    unittest.main()
