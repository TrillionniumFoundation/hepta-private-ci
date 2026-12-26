from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import train,live,solver as s


class Rollouts(unittest.TestCase):
    def test_denominators(self):
        labels=(3,5,6,4)
        menus=train.fit(labels,(3,1,1,1))
        for plan in menus.values():
            for i in range(4):
                for ch in s.CHANNELS:
                    rows=list(s.paths(plan,i,ch))
                    for prob,a,n,refused in rows:
                        self.assertEqual((prob*live.SCALE).denominator,1)
                        self.assertLessEqual(n,3)
                        if refused:
                            self.assertEqual(a,s.REFUSE)
                    self.assertEqual(sum(row[0] for row in rows),1)

    def test_rollout(self):
        report=json.loads((train.HERE/"results.json").read_bytes())
        self.assertTrue(report["pristine"])
        self.assertEqual(report["gate"],live.gate(report["results"]))
        lock=json.loads((train.HERE/"lock.json").read_bytes())
        for file,stamp in report["sources"].items():
            self.assertEqual(sha256((train.HERE/file).read_bytes()).hexdigest(),stamp)
        for ch,panel in report["results"].items():
            self.assertEqual(set(panel),set(train.KEYS))
            for name,item in panel.items():
                self.assertEqual(item["violations"],lock["audit"][name][ch]["violations"])
                self.assertEqual(item["worst"],lock["audit"][name][ch]["max_risk"])
                self.assertEqual(item["net"],float(F(item["exact"])))
                self.assertAlmostEqual(item["net"],item["complete"]-item["wrong_proposal"]-
                                       .1*(1-item["covered"]+item["questions"]))
                self.assertAlmostEqual(item["paired"]["delta"],panel[live.MAIN]["net"]-item["net"])
                self.assertEqual(item["unauthorized"],0)
                self.assertGreaterEqual(item["paths"],7392)
                self.assertLessEqual(item["write"],item["confirmations"])
                self.assertLessEqual(item["confirmations"],item["complete"])
                if name=="independent2":
                    self.assertEqual(item["both_for_same_cue"],0)
                if name=="joint3":
                    self.assertLessEqual(F(item["worst"]),s.LIMIT)
