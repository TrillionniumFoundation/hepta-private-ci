from itertools import product
import unittest

from .replay import ALL, COMMON, STRIDE, Case, bytes_by_link, compact, run_path
from .value import DENOM, SCALE, credit, group_difference


def example(slot, evidence=({}, {}), wins=(0, 0)):
    return Case(None, slot, 1, evidence, list(wins), list(wins), [1, 2], [])


class CreditTests(unittest.TestCase):
    def test_linear(self):
        rewards = [(-1)**k*(1+k) for k in range(8)]
        y = [SCALE*sum(r for k, r in enumerate(rewards) if s & (1 << k)) for s in range(256)]
        c = credit(y)
        self.assertEqual(c["second"]["zero"], 1792)
        self.assertEqual([p["numerator"] for p in c["players"]], [v*DENOM for v in rewards])

    def test_complements(self):
        outcome = credit([SCALE*int((s & 3) == 3) for s in range(256)])
        self.assertEqual([p["numerator"] for p in outcome["players"]], [DENOM//2]*2+[0]*6)
        self.assertEqual(outcome["second"]["positive"], 64)
        self.assertEqual(outcome["players"][0]["marginal"]["zero"], 64)

    def test_byte_ledger(self):
        self.assertEqual(sum(sum(r) for r in bytes_by_link(0, [0]*8, 0)), COMMON)
        self.assertEqual(sum(sum(r) for r in bytes_by_link(ALL, [0]*8, 0)), 43400)
        self.assertEqual(sum(sum(r) for r in bytes_by_link(1, [0]*8, 0)), COMMON+7*576*5)
        for seq in product(range(8), repeat=3):
            bits = seq[0]+(seq[1] << 3)+(seq[2] << 381)
            self.assertEqual(((bits | (bits >> 1) | (bits >> 2)) & STRIDE).bit_count(),
                             sum(x != 0 for x in seq))

    def test_private_and_replay(self):
        batches = [[example(24)]*8 for _ in range(3)]
        batches[0][0] = example(0, ({0: 8}, {2: 1}))
        batches[1][1] = example(6, ({2: 9}, {3: 1}))
        batches[2][2] = example(9, ({3: 9}, {}), (1, 0))
        all_path = run_path([batches], 0, 0, 255)
        true = run_path([batches], 0, 0, 2)
        false = run_path([batches], 0, 0, 2, replay=all_path["selected"])
        private = run_path([batches], 0, 0, 0, private=True)
        self.assertEqual((all_path["cheap"], true["cheap"], false["cheap"], private["cheap"]), (0, 1, 0, 0))
        self.assertEqual(false["incompatible"], 1)
        self.assertEqual(run_path([batches], 0, 0, 2, True), true)
        self.assertEqual(group_difference(true, private, 1)["negative"], 63)

    def test_cumulative(self):
        seen = {}
        self.assertEqual(compact(seen, {2: 1}), 1)
        self.assertEqual(compact(seen, {2: 1}), 0)
        self.assertEqual(compact(seen, {2: 4}), 1)
        self.assertEqual(compact(seen, {2: 13}), 1)
        with self.assertRaises(ValueError):
            compact(seen, {2: 8})
