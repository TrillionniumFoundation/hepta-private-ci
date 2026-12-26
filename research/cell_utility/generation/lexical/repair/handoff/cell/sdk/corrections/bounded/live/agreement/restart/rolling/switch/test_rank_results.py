import json
import unittest

from .audit_rank import HERE, verify


class Independent(unittest.TestCase):
    def setUp(self):
        self.records = json.loads((HERE/"rank.json").read_text())
        self.old = json.loads((HERE/"short.json").read_text())
        self.report = verify(self.records,self.old)

    def test_narrow_and_complete(self):
        for branch, direct, fixed, wire in (
                ("prior",14,-13,(11496,11710)),("full",10,-17,(18605,18803))):
            summary = self.report[branch]
            self.assertEqual(summary["savings"]["B"],
                             dict(versus_direct=direct, versus_fixed=fixed, versus_previous=16))
            self.assertEqual(tuple(summary["channels"][s]["wire"] for s in ("cached","rank")),wire)
            self.assertEqual(summary["encoder"]["saved"], 48 if branch=="prior" else 64)
            self.assertEqual(summary["decoder"]["saved"], summary["encoder"]["saved"])
            self.assertEqual(summary["encoder"]["changed"]+summary["encoder"]["filtered"],
                             summary["encoder"]["bindings"])

    def test_wrong_stats(self):
        self.records["domains"]["airline"]["full"]["costs"]["rank"]["receiver"]["stats"]["events"] += 1
        with self.assertRaises(ValueError):
            verify(self.records,self.old)

    def test_window_count_bound(self):
        # u0 = number of calls at start, n1 = first single calls.
        # m = users reaching the third action, R = maximum later calls.
        size = 0
        for windows in range(1,18):
            for u0 in range(windows+1):
                for n1 in range(u0+1):
                    for u1 in range(n1+1):
                        for u2 in range(u0-n1+1):
                            m = u1+u2
                            limit = 62*m
                            size += (m+1)*(limit+1)*(limit+2)//2
        self.assertEqual(size,23313924083)
        self.assertEqual((size-1).bit_length(),35)
