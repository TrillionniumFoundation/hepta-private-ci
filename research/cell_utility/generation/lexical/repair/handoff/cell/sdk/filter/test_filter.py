"""Synthetic ownership boundaries, local membership and price crossovers."""
import asyncio
from collections import Counter
from contextlib import ExitStack
from fractions import Fraction
import os
import unittest

from .pricing import METHODS, budget, cost


class Prices(unittest.TestCase):
    def test_threshold(self):
        for s, sign in ((0, -1), (2, -1), (3, 0), (4, 1), (65, 1)):
            d = cost("cold", 65, s)-cost("two", 65, s)
            self.assertEqual(int(d > 0)-int(d < 0), sign)
        for n in (1, 65, 82, 160):
            for s in range(n+1):
                for k, j in ((0, 0), (100, 0), (0, 80), (10, 75), (Fraction(3, 2), 4)):
                    self.assertEqual(cost("cold", n, s, k, j)-cost("two", n, s, k, j),
                                     (65+k-j)*s-3*n)
                    self.assertEqual(cost("cold", n, s, k, j)-cost("first", n, s, k, j),
                                     -(74+k)*(n-s))
                    self.assertEqual(cost("warm", n, s, k, j)-cost("select", n, s, k, j),
                                     -(2+j)*s)
                    self.assertEqual(cost("warm", n, s, k, j)-cost("hold", n, s, k, j),
                                     -(74+k)*(n-s))
                    self.assertEqual(cost("warm", n, s, k, j)-cost("cold", n, s, k, j),
                                     -(67+k)*s)

    def test_gate(self):
        from .gate import Gate
        from ..retain.test_retain import truth
        fixed = truth()
        fixed[0, 1] = True
        gate = Gate(fixed)
        c = Counter()
        self.assertFalse(gate.permits_original(fixed, 0, c))
        self.assertTrue(gate.permits_original(fixed, 1, c))
        self.assertEqual((c["decisions"], c["covered"]), (2, 1))
        with self.assertRaises(ValueError):
            gate.permits_original(fixed.copy(), 1, c)


@unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1", "offline SDK test")
class Exercise(unittest.TestCase):
    def test_renewal(self):
        from host.native_cell.exercise import offline
        from ...bridge import bill
        from ..adapter import trial
        from ..retain.test_retain import Mock, truth
        from ..retain.policy import Progress
        from .policy import First, Owner, License
        from .gate import Gate
        binary = os.environ["HEPTA_MMS_BIN"]
        fixed = truth()

        async def check(method, hit, permission):
            live = fixed.copy()
            live[0, int(hit)] = True
            log = []
            with ExitStack() as stack:
                site = Mock()
                progress = Progress(site)
                owner = Owner(stack, binary, log, (fixed, live, fixed), "A", method,
                              Gate(live), permission)
                old = First(owner)
                first = await trial(old, progress, "after_one")
                self.assertIsNone(first.permit)
                self.assertEqual(old.serve([0], tuple), ("disabled", None))
                self.assertEqual(site.done, [0])
                active = owner.model
                result = await owner.resume(progress, first.view)
                if not (permission.owner and permission.active and permission.receipt):
                    self.assertIsNone(active)
                    self.assertIsNone(result)
                    self.assertFalse(site.checked)
                    return
                cycle, new = result
                self.assertEqual(new.stats["denied"], 0)
                self.assertEqual(owner.stats["lease_ended"], 1)
                if not (permission.stable and permission.retained):
                    self.assertEqual(new.stats["questions"], 6)
                    self.assertIsNone(cycle.prior)
                    return
                self.assertTrue(site.checked)
                self.assertEqual(site.done, [0, 9])
                self.assertEqual(new.stats["questions"], 0)
                if method == "warm" and hit:
                    self.assertEqual(active is owner.model, permission.continue_local)
            expected = budget(method if permission.continue_local else "cold", 1, int(hit))
            self.assertEqual(bill(log)["total"], expected["wire"])
            self.assertEqual(len(log), expected["starts"])
            self.assertEqual(owner.stats["peer"], expected["peer"])

        async def run():
            for hit in (True, False):
                for method in METHODS:
                    await check(method, hit, License())
                for permissions in (License(active=False), License(owner=False), License(receipt=False),
                                    License(stable=False), License(retained=False),
                                    License(continue_local=False)):
                    await check("warm", hit, permissions)
        with offline():
            asyncio.run(run())
