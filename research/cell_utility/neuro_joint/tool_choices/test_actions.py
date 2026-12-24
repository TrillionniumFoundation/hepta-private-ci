"""A missed simultaneous call is not a correct ordered action or intact trial."""
from hashlib import sha256
import json
import unittest

import numpy as np

from . import fit,score,records


class ActionTest(unittest.TestCase):
    def test_ordered_parallel_errors(self):
        y=[(),(1,2),(1,),(),(2,)]
        block=records.Archive([],None,y,np.array(["q","r"]),np.array(["q","q","q","r","r"]),
                              np.array([0,0,0,1,1]),np.array([True,True]),np.array([True,False]),1,0)
        report,_=score.outcomes(block,[(),(1,),(1,),(),(2,)])
        self.assertEqual([report[k] for k in ("binary","first","exact","calls","parallel")],[5,5,4,2,0])
        self.assertEqual([report[k] for k in ("trials","tasks","strict_trials","successful_trials")],[1,1,0,1])
        self.assertAlmostEqual(report["macro"],5/6)
        errors,_=score.outcomes(block,[None,(),(1,2),(1,),(2,)])
        self.assertEqual([errors[k] for k in ("ties","false_call","missed","wrong_call")],[1,1,1,1])

    def test_ties_and_support(self):
        options=[(),(2,),(2,1)]
        logits=np.array([[0.,1.,1.],[1.,0.,0.],[0.,0.,2.]])
        self.assertEqual(score.choice(logits,options),[None,(),(2,1)])
        with self.assertRaises(ArithmeticError):
            score.choice(logits[:,:2],options)
        logits[0,0]=np.nan
        with self.assertRaises(ArithmeticError):
            score.choice(logits,options)

    def test_evidence(self):
        path=score.HERE/"results.json"
        if not path.is_file():
            self.skipTest("held-out evaluation missing")
        result=json.loads(path.read_bytes())
        for file,stamp in result["sources"].items():
            self.assertEqual(sha256((score.HERE/file).read_bytes()).hexdigest(),stamp)
        for name,data in result["domains"].items():
            self.assertEqual(set(data["arms"]),set(fit.ARMS))
            labels=data["archive"]
            self.assertEqual(labels["tasks"],17 if name=="airline" else 38)
            self.assertEqual(labels["episodes"]+labels["empty"],4*labels["tasks"])
            for arm in data["arms"].values():
                self.assertGreaterEqual(arm["binary"],arm["first"])
                self.assertGreaterEqual(arm["first"],arm["exact"])
                self.assertLessEqual(arm["calls"],labels["calls"]-data["unknown"])
                self.assertEqual(sum(arm[k] for k in ("ties","false_call","wrong_call","missed","exact")),
                                 labels["steps"])
            for control,report in data["tests"].items():
                a,b=data["arms"]["hepta"],data["arms"][control]
                self.assertAlmostEqual(report["calls"],(a["calls"]-b["calls"])/labels["calls"])
                self.assertAlmostEqual(report["macro"],a["macro"]-b["macro"])
            self.assertEqual(data["passes"],all(min(q["macro"],q["calls"])>0 for q in data["tests"].values()))
        self.assertEqual(result["passes"],all(r["passes"] for r in result["domains"].values()))
