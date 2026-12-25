"""Linux x86-64 qualification of the linked HIA object and the consumer."""
from itertools import product
import json
import os
from pathlib import Path
import unittest

import numpy as np

from consume import summary
from evaluate import MAX, fit, native, ref


class TestCredit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.step = staticmethod(native(Path(os.environ["CREDIT_LIBRARY"])))

    def test_enumeration(self):
        # Enumerate all *strings* within the Hamming ball around one ordering
        # of each histogram. Permuting coordinates preserves that ball.
        calls = 0
        for n in range(8):
            alternatives = list(product((-1, 0, 1), repeat=n))
            for w in range(n+1):
                for l in range(n-w+1):
                    raw = (1,)*w + (-1,)*l + (0,)*(n-w-l)
                    scores = [(sum(a != b for a, b in zip(raw, alt, strict=True)),
                               16*sum(alt)-n) for alt in alternatives]
                    for k, old in product(range(n+2), range(2)):
                        worst = min((1-2*old)*s for edits, s in scores if edits <= k)
                        expected = old ^ int(worst > 0)
                        args = (n, w, l, old, k)
                        self.assertEqual((self.step(*args), ref(*args)), (expected, expected))
                        calls += 1
        print("exhaustive calls", calls)

    def test_edges(self):
        cases = [(4096, 4096, 0), (4096, 0, 4096), (4096, 0, 0),
                 (4096, 2304, 1792), (16, 1, 0), (0, 0, 0)]
        for row, old, k in product(cases, (0, 1), (0, 1, 4095, 4096)):
            args = (*row, old, k)
            self.assertEqual(self.step(*args), ref(*args))
        for args in [(2, 2, 1, 1, 0), (4097, 0, 0, 0, 0), (1, 2, 0, 0, 1),
                     (1, 0, 2, 0, 1), (1, 0, 0, 2, 1), (1, 0, 0, 0, 4097)]:
            self.assertEqual(self.step(*args), MAX)
        for i in range(5):
            args = [0]*5
            args[i] = MAX
            self.assertEqual(self.step(*args), MAX)

    def test_terminal_feedback_cannot_change_fit(self):
        data = np.load(os.environ["COUNTS"], allow_pickle=False)
        a, b, c, shift = data[0, 0, 0]
        before = fit(a.tolist(), b.tolist(), shift.tolist(), self.step)
        c.fill(-1)
        self.assertEqual(before, fit(a.tolist(), b.tolist(), shift.tolist(), self.step))

    def test_recovery(self):
        data = np.load(os.environ["COUNTS"], allow_pickle=False)
        rows = json.loads(Path(os.environ["LEDGER"]).read_bytes())["rows"]
        summary(data, rows)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            summary(data, rows[:-1])
        with self.assertRaisesRegex(ValueError, "order"):
            summary(data, rows[::-1])
        rows[0][3][6] ^= 1 << 16
        with self.assertRaisesRegex(ValueError, "r1"):
            summary(data, rows)
        rows[0][3][6] ^= 1 << 16
        rows[0][4][1] ^= 1 << 16
        with self.assertRaisesRegex(ValueError, "proposal"):
            summary(data, rows)


if __name__ == "__main__":
    unittest.main()
