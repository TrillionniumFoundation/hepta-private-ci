from fractions import Fraction as F
from itertools import product
import json
import unittest

from . import solver as s,train

PENDING=(3,5,6,4)


class Trees(unittest.TestCase):
    def test_interleaving(self):
        for prior in ((3,1,1,1),(1,2,2,2),(1,1,1,3)):
            for d in range(3):
                old=s.c.fit(list(zip(PENDING,prior,strict=True)),"mild",d)
                _,new=s.optimize(PENDING,prior,d,"open")
                self.assertEqual(old.value,new)

    def test_path_criterion(self):
        for depth in range(4):
            for sequence in product((False,True),repeat=depth):
                chance={}
                for ch in s.CHANNELS:
                    p=F(1)
                    prev=None
                    for error in sequence:
                        p*=s.probabilities(ch,prev)[int(error)]
                        prev=error
                    chance[ch]=p
                self.assertEqual(chance["independent"]<=s.LIMIT,sum(sequence)>=2)
                self.assertEqual(max(chance.values())<=s.LIMIT,depth==3 and sum(sequence)==2)
        self.assertEqual(F(17,20)*F(3,170)+F(1,20)*F(3,5),F(9,10)*F(1,20))

    def test_double_error(self):
        # The singleton for goal 1 is the negative side of mask 13.
        tree=s.question(13,s.question(13,s.Node(5),s.Node()),s.Node())
        for ch,value in zip(s.CHANNELS,(F(1,400),F(1,20),F(3,100)),strict=True):
            report=s.audit(tree,0,3,ch)
            self.assertEqual(report["risk"],value)

    def test_parity(self):
        # Encode two answer bits plus their parity if the decoded action would write.
        def node(a,b):
            goal=next(i for i in range(4) if not s.wrong(3,a,i) and not s.wrong(5,b,i))
            action=PENDING[goal]
            if action not in s.c.env.WRITES:
                return s.Node(action)
            # Valid write goals 01 and 10 give false for mask 9.
            return s.question(9,s.Node(action),s.Node())
        tree=s.question(3,*[s.question(5,node(a,0),node(a,1)) for a in (0,1)])
        for ch in s.CHANNELS:
            for i,label in enumerate(PENDING):
                result=s.audit(tree,i,label,ch)
                self.assertLessEqual(result["risk"],s.LIMIT)
                self.assertGreater(result["success"],0)

    def test_record(self):
        lock=json.loads((train.HERE/"lock.json").read_bytes())
        for key,channels in lock["audit"].items():
            for ch,row in channels.items():
                if key=="joint3" or ch=="independent" and key.startswith("independent"):
                    self.assertEqual(row["violations"],0)
                    self.assertLessEqual(F(row["max_risk"]),s.LIMIT)
