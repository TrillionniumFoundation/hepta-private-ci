from itertools import product
from types import SimpleNamespace
import unittest

from flight_env import (correct, features, itinerary_price, minimum, needs_more, split, tasks)
from flight_study import searches, trained, tune


class Flights(unittest.TestCase):
    def test_terminal(self):
        for d, v in product((None, 50, 90), repeat=2):
            self.assertTrue(correct(d, True, v, minimum(d, v)))
            self.assertEqual(correct(d, False, None, minimum(d, v)), not needs_more(d, v))
        with self.assertRaises(ValueError):
            correct(50, False, 99, 50)
        self.assertFalse(correct(None, False, None, None))

    def test_each_leg(self):
        path = [SimpleNamespace(prices={"economy": 30}, available_seats={"economy": n})
                for n in (2, 5)]
        self.assertIsNone(itinerary_price(path, "economy", 4))
        self.assertEqual(itinerary_price(path, "economy", 1), 60)

    def test_threshold(self):
        signal = [3, -2, 5, 3]
        for labels in product([False, True], repeat=4):
            for forced in product([False, True], repeat=4):
                if all(forced) or any(f and not b for f, b in zip(forced, labels)):
                    continue
                report = tune(signal, forced, labels)
                candidates = []
                for t in range(-3, 6):
                    ask = [f or s > t for f, s in zip(forced, signal)]
                    calls = len(ask)+sum(ask)
                    u = 10*sum((a or not b) for a, b in zip(ask, labels))-calls
                    candidates.append((u, -calls))
                self.assertEqual((report["tenths"], -report["calls"]), max(candidates))

    def test_features(self):
        x = features(range(20), (0, 1), "business", 4, 2, [60, 70])
        self.assertEqual(x.shape, (65,))
        self.assertEqual(x[:40].sum(), 2)
        self.assertEqual(x[-15:-1].sum(), 1)
        self.assertEqual(x[-1], 1)

    def test_disjoint(self):
        first, second = split([str(i) for i in range(8)], {("0", "3")})
        self.assertEqual(len(first)+len(second), 27)
        self.assertFalse(set(first) & set(second))
        self.assertFalse(("0", "3") in first+second)
        self.assertEqual(len(set(q for pair in second for q in tasks(pair))), len(second)*36)

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            trained({}, ("gpt", "gpt"))

    def test_distinct_search(self):
        route = dict(origin="a", destination="b", date="d")
        seq = [dict(name="search_"+n+"_flight", arguments=route) for n in ("direct", "onestop")]
        trace = {"messages": [dict(role="assistant", tool_calls=seq)]}
        self.assertEqual(dict(searches(trace)), {("a", "b", "d"): [0, 1]})


if __name__ == "__main__":
    unittest.main()
