"""Synthetic candidate collections. The fixed native binary is opt-in."""
import os
import unittest
import numpy as np

from ... import fit
from ...context.score import first_candidate
from ..learn import initial
from .bridge import reader, revoke_during

BIN = os.environ.get("HEPTA_MMS_BIN")


def dictionary():
    x = np.arange(256, dtype=int)
    return fit.dictionary((x[:, None] & (1 << np.arange(8))) != 0)


@unittest.skipUnless(BIN, "build local HEPTA_MMS_BIN first")
class Native(unittest.TestCase):
    def test_truth_tables(self):
        rng = np.random.default_rng(49265)
        d = dictionary()
        for size in (1, 2, 4, 9, 18):
            live = initial()
            for row in live:
                row[rng.permutation(18)[size:]] = False
            with reader(BIN, []) as host:
                host.allow_mock_mms((initial(), initial(), live))
                code, values = host.serve(range(256), tuple)
                self.assertEqual(code, "committed")
                np.testing.assert_array_equal(values, first_candidate(d, live))

    def test_delivery(self):
        for moment in ("prepared", "released"):
            master = initial()
            master[:, 1:] = False
            records = []
            with reader(BIN, []) as host:
                self.assertEqual(host.serve([0], records.append), ("disabled", None))
                host.allow_mock_mms((initial(), initial(), master))
                host.serve([1], records.append)
                revoke_during(host, [2], records.append, moment, "A")
                host.serve([3], records.append)
                self.assertEqual(records, [(0,), (-1,)])
                host.withdraw("B")
                self.assertEqual(host.serve([4], records.append), ("disabled", None))
