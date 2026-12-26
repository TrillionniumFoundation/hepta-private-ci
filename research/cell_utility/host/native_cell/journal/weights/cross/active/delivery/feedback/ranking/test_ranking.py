import os
from pathlib import Path
import unittest

from ..ordered.codec import CASES, request
from .policy import ARMS, Policy, candidates
from .verifier import Observer


class Pricing(unittest.TestCase):
    def test_prior_and_scope(self):
        for case in CASES:
            methods = {k: Policy(case, k) for k in ARMS}
            self.assertEqual([x.mask() for x in methods.values()], [31, 11, 9, 9, 31, 9, 31, 31])
            self.assertEqual(candidates("R"), (31, 11))
            series = ((1, 2), (), (1, 1))
            x = methods["X"]
            x.accept(1, series, 0)
            frozen = x.bills.copy()
            x.accept(2, series, 1)
            x.accept(3, series, 2)
            self.assertEqual(x.bills, frozen)
            self.assertEqual(x.learned, 1)
            x.retire()
            self.assertIsNone(x.bills)
            self.assertIsNone(x.history)
            self.assertEqual(x.mask(), 9)
            with self.assertRaises(ValueError):
                x.accept(4, series, 0)

    def test_telescope(self):
        examples = [((1,)*i, (), (2,), (1, 2, 1)) for i in range(8)]
        for case in CASES:
            for k in ("G", "V", "R"):
                policy = Policy(case, k)
                reviewer = Observer(case, k)
                payments, regret = 0, 0
                for i, records in enumerate(examples, 1):
                    old = policy.mask()
                    self.assertEqual(old, reviewer.mask())
                    prior = policy.bills.copy()
                    before = min(prior.values())
                    paid = request(case, "Fc", i, records, old, 0)[1]
                    payments += paid
                    policy.accept(i, records, 0)
                    reviewer.update(records)
                    after = min(policy.bills.values())
                    new = policy.mask()
                    loss = paid-(after-before)
                    self.assertGreaterEqual(loss, 0)
                    self.assertLessEqual(loss, paid-(policy.bills[new]-prior[new]))
                    regret += loss
                    self.assertEqual(regret, payments-after)
                    self.assertEqual(reviewer.mask(), new)

    def test_declined_not_adopted(self):
        p = Policy("C", "X")
        p.accept(1, ((),), 1)
        p.accept(2, ((1, 2, 1),), 2)
        self.assertEqual(sum(p.bills.values()), 0)
        self.assertEqual(p.mask(), 31)
        with self.assertRaises(ValueError):
            p.accept(2, ((),), 0)


@unittest.skipUnless(Path(os.getenv("HEPTA_CELL_BIN", "")).is_file(), "requires isolated SDK and worker")
class SDK(unittest.TestCase):
    def test_control(self):
        import asyncio
        from tempfile import gettempdir
        from host.native_cell.exercise import offline
        from .run import experiment, ledger
        gettempdir()
        worker = os.environ["HEPTA_CELL_BIN"]
        feed = {(i, r): ((), (1, 2, 1), (1,)*i) for i in range(3) for r in range(1, 4)}
        feed[0, 1] = ((),)
        billing = {}
        for case in CASES:
            traffic = ledger()
            with offline():
                run = asyncio.run(experiment("airline", worker, feed, traffic, case))
            billing[case] = run["routes"]
            checks = 9
            for k in ARMS:
                t = traffic[k]
                self.assertEqual(t["prepare"]["sent"], checks)
                self.assertEqual(t["prepare"]["received"], checks)
                self.assertEqual(t["lost_retry"]["n"], 1)
                self.assertEqual(t["repeat"]["n"], 8)
                self.assertEqual(t["full"]["sent"], 2*checks+18+t["first"]["sent"]+t["first"]["received"])
                self.assertEqual(t["order"]["n"], 1)
            self.assertEqual(traffic["X"]["expired_start"]["received"], 1)
            self.assertEqual(len(set(z["costs"]["errors"] for z in billing[case].values())), 1)
            for k in ("F", "G", "V", "R"):
                self.assertEqual(billing[case][k]["learned"], 9)
            self.assertEqual(billing[case]["X"]["learned"], 2)
            expected = traffic["X"]["first"]["sent"]-billing[case]["X"]["costs"]["octets"]
            self.assertEqual(expected, 18+7*int(case == "K"))
        for k in ARMS:
            for key in ("states", "learned"):
                self.assertEqual(billing["K"][k][key], billing["C"][k][key])
            self.assertEqual(billing["K"][k]["costs"]["errors"], billing["C"][k]["costs"]["errors"])
            if k in ("F", "A", "P", "D"):
                self.assertLessEqual(billing["K"][k]["costs"]["octets"], billing["C"][k]["costs"]["octets"])
