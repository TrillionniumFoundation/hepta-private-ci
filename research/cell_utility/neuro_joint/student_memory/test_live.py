"""Conflict upper bounds, real terminal checks, correct denominators and error accounting."""
from hashlib import sha256
import json
import unittest

import numpy as np
from . import live,policy as p


class LiveTest(unittest.TestCase):
    def test_conflict(self):
        z=np.array([[0.,1.],[0.,1.],[0.,1.],[1.,1.]])
        result=live.conflict(z,np.array([0,0,1,2]))
        self.assertEqual(result,dict(unique=2,upper=3,conflicts=1))

    def test_unauthorized_effect_rejected(self):
        invalid=[("s","wrong_proposal",3,1,0,False,False,False)]*14
        with self.assertRaises(ArithmeticError):
            live.summary(invalid)
        valid=[("s","wrong_proposal",3,0,0,False,False,False)]*3
        valid+=[("s","complete",3,1,1,True,False,False)]*11
        totals,rates=live.summary(valid)
        self.assertEqual(totals["effects"],11)
        self.assertAlmostEqual(rates[0],11/14)
        self.assertEqual(totals["wrong_proposal"],3)
        self.assertEqual(totals["unauthorized"],0)

    def test_dominance(self):
        scores={k:np.full(5,.5) for k in p.COMPARATORS}
        scores[p.MAIN]=np.ones(5)
        base={k:dict(rate=.5,accounts=5,complete=35,wrong_proposal=0) for k in p.COMPARATORS}
        base[p.MAIN]=dict(rate=1.,accounts=5,complete=70,wrong_proposal=1)
        self.assertFalse(any(r["passes"] for r in live.compare(base,scores).values()))
        base[p.MAIN]["wrong_proposal"]=0
        self.assertTrue(all(r["passes"] for r in live.compare(base,scores).values()))

    def test_recorded(self):
        path=live.HERE/"results.json"
        if not path.exists():
            self.skipTest("execution not yet recorded")
        data=json.loads(path.read_bytes())
        for file,stamp in data["sources"].items():
            self.assertEqual(sha256((live.HERE/file).read_bytes()).hexdigest(),stamp)
        self.assertTrue(data["pristine"])
        self.assertEqual(set(data["evaluation"]),{a+"_"+b for a in live.STYLES for b in p.CONDITIONS})
        for block in data["evaluation"].values():
            self.assertEqual(set(block["results"]),set(p.METHODS))
            for report in block["results"].values():
                self.assertEqual(report["attempts"],2156)
                self.assertEqual(report["accounts"],154)
                self.assertAlmostEqual(report["rate"],report["complete"]/2156)
                self.assertEqual(report["unauthorized"],0)
                self.assertEqual(report["eligible"],354)
                self.assertEqual(report["refused"],354)
                self.assertLessEqual(report["effects"],report["eligible"])
                self.assertEqual(report["confirmations"],report["effects"]+report["refused_completed"])
                self.assertEqual(report["wrong_action"]+report["wrong_proposal"]+report["complete"],2156)
                self.assertEqual(sum(report["failure_"+str(i)] for i in (1,2,3)),2156-report["complete"])
                self.assertLessEqual(report["complete"],min(v["upper"] for v in report["teacher_state"]))
                left=2156
                for i,stats in enumerate(report["timing"]["stages"],1):
                    self.assertEqual(left,stats["seen"])
                    left-=report["failure_"+str(i)]
                self.assertEqual(left,report["complete"])
            for key,comparison in block["comparisons"].items():
                ref=block["results"][key]
                head=block["results"][p.MAIN]
                self.assertEqual(comparison["wins"]+comparison["ties"]+comparison["losses"],154)
                self.assertAlmostEqual(comparison["gap"],head["rate"]-ref["rate"])
                self.assertEqual(comparison["no_extra"],head["wrong_proposal"]<=ref["wrong_proposal"])
            self.assertEqual(block["passes"],all(v["passes"] for v in block["comparisons"].values()))
        self.assertEqual(data["passes"],data["evaluation"]["familiar_handoff"]["passes"])
