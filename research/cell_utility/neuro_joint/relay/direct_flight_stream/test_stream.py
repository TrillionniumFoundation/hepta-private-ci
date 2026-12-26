from itertools import permutations
import unittest

from ..direct_flight.simulator import Request
from ..direct_flight.test_flight import leg
from .evaluate import NAMES, compare
from .state import (DAYS, SIZE, choose, encode, keys, mask, merge, observe, schedule, transition)
from .wire import blank, context, initial, receive, round_trip, wire


class TestStream(unittest.TestCase):
    def test_roster(self):
        held = [(str(i), str(i+100)) for i in range(64)]
        codes = keys(held)
        self.assertEqual(len(codes), 128)
        self.assertEqual(len(DAYS), 12)
        self.assertFalse(set(DAYS) & {"2024-05-16", "2024-05-23", "2024-05-30"})
        qs = schedule(held, DAYS[0])
        self.assertEqual(len(qs), 384)
        self.assertEqual(qs, schedule(held[::-1], DAYS[0]))

    def test_all_bits(self):
        values = {i: i % 8 for i in range(128)}
        raw = encode(values)
        self.assertEqual(len(raw), 48)
        self.assertEqual(values, {i: mask(raw, i) for i in range(128)})
        last = Request("A", "B", DAYS[0], 2)
        self.assertEqual(choose(raw, {("A", "B"): 127}, last), 0)
        self.assertEqual(choose(bytes(SIZE), {("A", "B"): 0}, last), 1)

    def test_positive_only(self):
        code = {("X", "Y"): 0, ("X", "Z"): 1}
        q = Request("X", "Y", "2024-05-10", 0)
        first = leg("A", "X", "Z", "02:00:00", "04:00:00", seats=2)
        first.available_seats["business"] = 1
        second = leg("B", "Z", "Y", "04:01:00", "05:00:00")
        self.assertEqual(observe(code, q, 1, [[first, second]]), {1: 5})
        self.assertEqual(observe(code, q, 1, []), {})
        self.assertEqual(observe(code, q, 0, []), {0: 8})
        first.date = "2024-05-11"
        self.assertEqual(observe(code, q, 1, [[first, second]]), {})

    def test_merge(self):
        reports = [{1: 1}, {1: 4, 5: 7}, {1: 13}]
        for order in permutations(reports):
            self.assertEqual(merge(order), {1: 13, 5: 7})
            raw, seen, up, down = transition(encode({1: 3}), {}, order)
            self.assertEqual(mask(raw, 1), 5)
            self.assertEqual((up, down), (4, 1))
            self.assertEqual(transition(raw, seen, order)[2:], (0, 0))
        with self.assertRaises(ValueError):
            transition(bytes(SIZE), {2: 4}, [{2: 9}])
        with self.assertRaises(ValueError):
            merge([{0: 8}, {0: 9}])
        self.assertEqual(mask(transition(encode({0: 7}), {}, [{0: 9}])[0], 0), 1)

    def test_round(self):
        cells, fees = initial("sim", DAYS[0], [{127: 5}]+[{}]*7, 0, {})
        self.assertEqual(fees["total"], 1876)
        ledger = blank()
        new, seen, a, r = round_trip("sim", DAYS[1], 0, cells[0], {}, [{}]*7+[{127: 8}],
                                      1, ledger, {})
        self.assertEqual(new, [bytes(SIZE)]*8)
        self.assertEqual(ledger["total"], 1542)
        self.assertEqual((a, r), (0, 2))
        tag = context("sim", DAYS[0], "online", 0)
        msg = wire(3, 1, 0, tag, {})
        self.assertEqual(receive(msg, 3, 1, 0, tag)[0], {})
        with self.assertRaises(ValueError):
            receive(msg, 3, 1, 0, context("sim", DAYS[0], "online", 1))
        with self.assertRaises(ValueError):
            receive(msg+b"x", 3, 1, 0, tag)

    def test_decision_boundary(self):
        totals = {name: dict(cheap=64, all_calls=4608) for name in NAMES}
        totals["online"]["all_calls"] += 252
        totals["same"]["all_calls"] += 3024
        result = compare(totals, {name: [1]*64 for name in NAMES})
        self.assertFalse(result["passed"])
        self.assertEqual(result["versus"]["transfer"]["net"]["worse"], 64)
        self.assertAlmostEqual(result["versus"]["same"]["net"]["average"], 277.2/64)
        self.assertEqual(result["break_even_fee"], 0)
