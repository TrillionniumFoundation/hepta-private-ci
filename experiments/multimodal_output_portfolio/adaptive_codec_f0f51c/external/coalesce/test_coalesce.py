import unittest
from unittest.mock import patch

import numpy as np
from media import Outputs
from portfolio import MENU

from compare import DropEqual


def outputs(bits):
    zero = np.empty(0)
    return Outputs(
        np.asarray([bits & 1]),
        np.full((1, 4, 800), (bits >> 2) & 1, dtype=np.int16),
        np.full((1, 4, 32, 32, 3), (bits >> 3) & 1, dtype=np.uint8),
        np.full((1, 32, 32, 3), (bits >> 1) & 1, dtype=np.uint8),
        zero,
        zero,
    )


class NormalizeProposals(unittest.TestCase):
    def test_masks_and_sources(self):
        bank = {i: outputs(i) for i in range(16)}
        with patch("compare.from_words", side_effect=lambda obs, letter, h: bank[h]):
            for i, a in enumerate(MENU):
                for bits in range(16):
                    drops = DropEqual(lambda mask, s, same: 0 if same else s)
                    # Opposite decisions for the two paid sources on every head.
                    idx = drops(
                        i, {0: None, 1: None, 2: None}, 0, {0: 0, 1: bits, 2: 15 - bits}
                    )
                    new = MENU[idx]
                    target = tuple(
                        s if s and ((bits >> k) & 1) == (s == 1) else 0
                        for k, s in enumerate(a.source)
                    )
                    self.assertEqual((new.mask, new.source), (a.mask, target))
                    self.assertEqual(a.cost - new.cost, sum(drops.edits.values()))
                    self.assertEqual(drops.calls, sum(s != 0 for s in a.source))
                    again = drops(
                        idx,
                        {0: None, 1: None, 2: None},
                        0,
                        {0: 0, 1: bits, 2: 15 - bits},
                    )
                    self.assertEqual(again, idx)

    def test_mismatch(self):
        with patch("compare.from_words", return_value=outputs(0)):
            drop = DropEqual(lambda m, s, e: s)
            with self.assertRaises(ValueError):
                drop(23, {0: None, 2: None}, 0, {0: 0, 2: 0})


if __name__ == "__main__":
    unittest.main()
