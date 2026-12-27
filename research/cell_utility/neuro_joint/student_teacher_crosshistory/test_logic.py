import unittest
from .logic import HISTORY as H, NAMES, race, RESERVED, CODES
from .solve import bound


class Cases(unittest.TestCase):
    def test_replacement_and_alias(self):
        for idx, fee in [(4, 50), (5, 50), (7, 57)]:
            for s in range(3):
                row = race("hint", {s: (H[idx], H[0], 0)}, [s], False, True)[s]
                self.assertEqual(row[1][0], fee)
                self.assertEqual(row[2][0], 15)
                self.assertTrue(row[0][0])
        self.assertFalse(set(CODES).intersection(RESERVED))
        self.assertEqual(bound()["tests"][8]["distinct_codes"], 243)

    def test_partial_tombstone_restore_reorder(self):
        orders = [(H[3], H[1], 1), (H[8], H[5], None), (H[7], H[7], 2)]
        for mode in NAMES:
            for cold in (False, True):
                out = race(mode, orders, [2, 1, 0], cold)
                self.assertEqual([out[k][0][0] for k in range(3)], [True, False, False])
                self.assertEqual(out[0][0][1][0], 1)

    def test_duplicate_bodies_lost_while_fresh(self):
        for mode in NAMES:
            out = race(mode, [(H[2], H[2], 3)]*3, [0, 1, 2], False)
            self.assertTrue(all(row[0][0] for row in out.values()))


if __name__ == "__main__":
    unittest.main()
