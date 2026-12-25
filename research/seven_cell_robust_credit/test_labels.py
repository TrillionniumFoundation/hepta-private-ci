"""Exhaust all editable triples, including zero changes when predictions agree."""
from itertools import product
import os
from pathlib import Path
import unittest

from evaluate import native
from labels import choose, relabel


class TestLabels(unittest.TestCase):
    def test_label_replacement(self):
        api = native(Path(os.environ["CREDIT_LIBRARY"]))
        calls = 0
        for n in range(8):
            for d in range(n+1):
                # Rows with equal predictions contribute only the acquisition cost.
                for w in range(d+1):
                    for l in range(d-w+1):
                        ref = (1,)*w + (-1,)*l + (0,)*(d-w-l)
                        options = [(sum(a != b for a, b in zip(z, ref, strict=True)),
                                    16*sum(z)-n) for z in product((-1, 0, 1), repeat=d)]
                        for k, old in product(range(n+2), (0, 1)):
                            lower = min((1-2*old)*s for edits, s in options if edits <= k)
                            expected = old ^ int(lower > 0)
                            args = n, w, l, d, old, k
                            pair = choose(*args, api), relabel(*args)
                            self.assertEqual(pair, (expected, expected))
                            calls += 1
        print("editability calls", calls)

    def test_impossible_neutral_counts(self):
        for args in ((3, 2, 0, 1, 0, 1), (0, 0, 0, 1, 1, 0), (1, -1, 0, 0, 1, 0)):
            with self.assertRaisesRegex(ValueError, "evidence"):
                choose(*args, None)


if __name__ == "__main__":
    unittest.main()
