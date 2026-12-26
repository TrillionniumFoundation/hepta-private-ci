import unittest
from ..direct_flight_delta.codec import ACK
from .channel import Ledger, terminal
from .faults import faults, prefixes


class Fused(unittest.TestCase):
    def test_every_prefix(self):
        for n in (1, 2, 48, 576):
            self.assertEqual(prefixes(n), dict(prefixes=4*n+3, pending_up=3*n,
                                               pending_down=3*n, both=2*n-1))

    def test_failures(self):
        out = faults()
        self.assertEqual(len(out), 12)
        for k in ("missing_terminal", "short_terminal", "wrong_terminal", "data_as_terminal",
                  "close_as_terminal"):
            self.assertEqual(out[k][0], [2, 2, 1, 1, 1])
        self.assertEqual(out["complete"], [[2, 2, 2, 0, 0]]*2)
        self.assertEqual(out["duplicate_reply"][1][1], 1)
        self.assertEqual(out["no_reply"][1][2], 0)

    def test_order_guards(self):
        self.assertRaises(ValueError, Ledger(True).propose, 1)
        self.assertRaises(ValueError, Ledger(False).accept, 1)
        x = Ledger(False)
        x.propose(1)
        self.assertRaises(ValueError, x.propose, 2)
        self.assertRaises(ValueError, x.accept, 1)
        self.assertEqual(x.summary(), [1, 0, 0, 1, 1])
        y = Ledger(True, 1)
        y.accept(1)
        y.propose(1)
        self.assertRaises(ValueError, y.finish, ACK.pack(1))
        self.assertEqual(y.pending, 1)
        for i in range(1, 577):
            self.assertNotEqual(terminal(i), ACK.pack(i))
