"""Synthetic protocol and selection checks. No external data required."""
import json
import unittest

import numpy as np

from .simulator import HERE,answers
from .fit import BITS,HEALTHY,MASKS,Policy,hand,orders,shortest,stump
from .score import run,pair,summarize


class Toy:
    """One visible toggle. No account or task labels in the answers."""
    def __init__(self,bit=True):
        self.bit = bit

    def copy(self):
        return Toy(self.bit)

    def request(self,which):
        if which==0:
            self.bit = not self.bit

    def read(self):
        return (self.bit,)+HEALTHY[1:]

    def available(self):
        return not self.bit

    def terminal(self):
        return not self.bit


class Tests(unittest.TestCase):
    def test_protocol(self):
        views = []
        def choose(bits):
            views.append(bits)
            return hand(bits)
        u = Toy()
        model = Policy(True,choose)
        truncated = run(u,model,cap=6)
        ok = run(u,model,cap=7)
        refused = run(u,model,drop=True)
        again = run(u,model,drop=True,retry=True)
        self.assertEqual([v.passed for v in [truncated,ok,refused,again]],[False,True,False,True])
        self.assertEqual(views,[u.read()]*5)
        self.assertEqual((again.diagnostics,again.requests,again.checks,again.dropped),(10,2,2,1))
        self.assertEqual(again.harm,0)
        self.assertEqual(pair([again],[refused])["first_only"],1)
        self.assertEqual(summarize([ok,truncated])["calls"],13)
        self.assertFalse(u.available())

    def test_constant_and_harm(self):
        def choose(view):
            self.assertIsNone(view)
            return 1
        row = run(Toy(False),Policy(False,choose))
        self.assertEqual((row.passed,row.harm,row.diagnostics,row.checks),(False,1,0,1))

    def test_short_answers_ignore_unused_fields(self):
        def make(other):
            return answers("Airplane Mode: OFF\nSIM Card Status: active\nMobile Data Enabled: Yes\n"+other,
                           "Network Mode Preference: 4g_only",
                           "Wi-Fi Calling is currently turned OFF.",
                           "MMSC URL (for picture messages): "+other,
                           "App has permission for: sms, storage.")
        self.assertEqual(make("mock-A"),HEALTHY)
        self.assertEqual(make("mock-A"),make("mock-B"))
        self.assertEqual(hand(HEALTHY),0)
        self.assertEqual(hand([not x for x in HEALTHY]),511)
        broken = list(HEALTHY)
        broken[5] = False
        self.assertEqual(hand(broken),384)

    def test_hidden_outcomes_ignored(self):
        feedback = np.zeros((3,512),bool)
        feedback[0,[2,4]] = True
        feedback[1,3] = True
        solved,m,ties = shortest(feedback,[3,4,2])
        self.assertEqual(solved.tolist(),[True,True,False])
        self.assertEqual(m.tolist(),[2,3])
        self.assertEqual(ties,1)
        feedback[:,0] = True
        hidden = shortest(feedback,[3,4,2])
        np.testing.assert_array_equal(hidden[0],solved)
        np.testing.assert_array_equal(hidden[1],m)
        self.assertEqual(shortest(feedback,MASKS)[1].tolist(),[0,0,0])

    def test_stump_identification(self):
        x = np.vstack((np.zeros(8,bool),np.eye(8,dtype=bool)))
        y = BITS[[hand(row) for row in x]]
        policy,quality,_ = stump(x,y)
        self.assertEqual(quality["identified"],9)
        for i in range(256):
            row = tuple(bool(i & (1<<j)) for j in range(8))
            self.assertEqual(policy.choose(row),hand(row))
        _,quality,_ = stump(x[:2],y[:2])
        self.assertLess(quality["identified"],9)

    def test_budget_and_locks(self):
        report = json.loads((HERE/"lock.json").read_text())
        n = report["inventory"]["sizes"]["train"]
        ordered = orders(report["sources"])
        for order in ordered.values():
            self.assertEqual(sorted(order),list(MASKS))
            self.assertEqual([m.bit_count() for m in order],sorted(m.bit_count() for m in MASKS))
        for count in (32,96):
            for name,order in ordered.items():
                stats = report["summary"]["limited"][name+str(count)]
                self.assertEqual(stats["cost"]["checks"],n*count)
                self.assertEqual(stats["cost"]["executions"],n*sum(m.bit_count() for m in order[:count]))
                self.assertLessEqual(stats["identified"],stats["exact_bits"])
                self.assertLessEqual(stats["solved"],n)
