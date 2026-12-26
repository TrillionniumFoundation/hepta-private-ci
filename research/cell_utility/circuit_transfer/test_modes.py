from fractions import Fraction as Q
from hashlib import sha256
import json
import unittest

import numpy as np

from mode_scope import HERE,sources
from mode_eval import evaluate,receipt,student,sumtable,upper,ROUTES,SCOPE,METHODS,PRIMARY


class ModeTests(unittest.TestCase):
    @staticmethod
    def sample():
        y=np.array([14,0,1,2,0])
        g={k:[(len(v),np.array(v))] for k,v in
           (("full",range(5)),("tools",[0,2,3]),("reply",[1,4]))}
        return y,g

    def test_capacity_unknown(self):
        y,g=self.sample()
        cap=upper(y,g)
        self.assertEqual(cap,dict(hits=4,full=Q(4,5),tools=Q(2,3),fifths=8))
        d=receipt(np.array([2,1,1,0,0]),y,g)
        self.assertEqual((d["hits"],d["right_tool"],d["wrong_name"],d["false_tool"],d["miss"]),
                         (2,1,1,1,1))
        self.assertEqual(d["called"],3)
        self.assertEqual(d["fifths"],2)
        self.assertEqual(d["binary"],Q(3,5))

    def test_repeat_counts(self):
        y,g=self.sample()
        a=receipt(np.array([1,1,1,0,0]),y,g)
        t=sumtable([{k:a for k in METHODS}]*2)
        self.assertEqual(t["UT"]["fifths"],4)
        self.assertEqual(t["UT"]["full"],a["full"])

    def test_no_user_and_tie(self):
        y,g=self.sample()
        x=np.ones((len(y),321),np.int64)
        heads={k:np.zeros((129,14),np.int64) for k in "UTPG"}
        heads["flat"]=np.zeros((65,14),np.int64)
        heads["all"]=np.zeros((321,14),np.int64)
        heads["T"][0,1]=5
        r=student(x,y,g,(heads,"PT"))
        self.assertEqual(r["learned"],r["UT"])
        self.assertEqual(len({r[a+b]["hits"] for a,b in ROUTES if b=="T"}),1)
        self.assertEqual(r["UU"],r["reply"])

    def test_requirement(self):
        y,g=self.sample()
        full=receipt(np.array([0,0,1,2,0]),y,g)
        none=receipt(np.zeros_like(y),y,g)
        row=dict(support=dict(n=5,user=2,tools=3,outside=1,tasks=1,supported=1),
                 upper=upper(y,g),scores={k:(full if k=="UT" else none) for k in METHODS})
        folds={i:row for i in range(6)}
        self.assertTrue(evaluate(folds,True,True)["numeric"])
        self.assertFalse(evaluate(folds,True,True)["qualified_on_record"])
        self.assertFalse(evaluate(folds,False,False)["qualified_on_record"])
        row["scores"]["flat"]=full
        self.assertFalse(evaluate(folds,True,False)["numeric"])

    def test_scope(self):
        self.assertEqual(len(sources()),12)
        self.assertEqual(sha256((HERE/"mode_scope.json").read_bytes()).hexdigest(),SCOPE)

    def test_score(self):
        report=json.loads((HERE/"mode_score.json").read_bytes())
        self.assertEqual(report["primary"],PRIMARY)
        self.assertEqual(report["scope"],SCOPE)
        self.assertEqual(report["script"],sha256((HERE/"mode_eval.py").read_bytes()).hexdigest())
        for path,pin in report["files"].items():
            self.assertEqual(sha256((HERE/path).read_bytes()).hexdigest(),pin)


if __name__=="__main__":
    unittest.main()
