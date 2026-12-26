from itertools import product
import unittest

from ..direct_flight_period.observed import Observation
from ..direct_flight_stream.state import DAYS
from .policy import RULES, FIELDS, decide, path
from .experiment import measure


class Retry(unittest.TestCase):
    def test_predicates(self):
        for m, j, ok in product(range(8), range(3), (False, True)):
            a = int(not m & (1 << j))
            seen = []
            for rule in ("none",)+RULES:
                value = decide(rule, (m,), (j,), (a,), (ok,))[0]
                seen.append(value)
                with self.assertRaises(ValueError):
                    decide(rule, (m,), (j,), (1-a,), (ok,))
            self.assertEqual(seen, [False, not ok and a == 0, not ok and bool(m), not ok])

    def test_freeze(self):
        class Toy:
            initial = 1
            setup = {"scans": 0}
            def __init__(self):
                self.requests = []
            def selected(self, q, a):
                self.requests.append((q, a))
                if not a:
                    return Observation(None, {0: 8}, 0, 1, "missing")
                return Observation(8, {}, 1, 1, "valid")
        batches = [[[((d, r, i), 0, i) for i in range(8)] for r in range(48)] for d in DAYS]
        src = Toy()
        raw, actions, issued = path(src, batches, 1, "direct_merge", False)
        result = dict(zip(FIELDS, raw, strict=True))
        self.assertEqual(actions[:16], bytes([0]*8+[1]*8))
        self.assertEqual(issued[:16], bytes([1]*8+[0]*8))
        self.assertEqual([v[1] for v in src.requests[:16]], [0]*8+[1]*8)
        self.assertEqual((result["extra"], result["rounds"], result["rescued"]), (8, 1, 8))

    def test_incremental_budget(self):
        old = dict(wire=3100)
        row = dict(extra=10, rescued=1, wire=3100, calls=4870)
        result = measure([1]+[0]*63, [0]*64, row, old, 0, 0)
        self.assertEqual(result[5], 0)
        self.assertEqual(result[6], 63)
