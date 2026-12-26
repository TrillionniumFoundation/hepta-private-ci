from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
import unittest

from . import train as t, engine as e


class Weights(unittest.TestCase):
    def test_prefix_identity(self):
        steps = [(1,0,-2),(-1,1,0),(1,0,-3),(0,0,1)]
        w = e.Weights(3,e.ALPHA)
        for n,current in enumerate(steps,1):
            w.observe(current)
            total = F(0)
            best = -100
            for seq in product(range(3),repeat=n):
                changes = sum(a!=b for a,b in zip(seq,seq[1:]))
                score = sum(row[i] for row,i in zip(steps,seq))
                prior = F(1,3)*(e.ALPHA/3)**changes*(1-e.ALPHA+e.ALPHA/3)**(n-1-changes)
                total += prior*F(2)**score
                if changes<=1:
                    best = max(best,score)
            self.assertEqual(w.wealth,total)
            self.assertEqual(w.audit(True)["oracle"],best)

    def test_reset(self):
        state = e.Episode()
        before = state.predict()
        state.observe((1,-1,0,1))
        self.assertEqual(before,e.Episode().predict())
        self.assertEqual(state.main.p,(F(4,11),F(1,11),F(2,11),F(4,11)))
        self.assertNotEqual(before,state.predict())
        last = state.predict()["recent"]
        state.observe((0,0,0,0))
        self.assertEqual(state.predict()["recent"],last)

    def test_own_ledger(self):
        info = json.loads((t.HERE/"lock.json").read_bytes())
        stream = json.loads((t.stream.HERE/"lock.json").read_bytes())
        self.assertEqual(info["model"],stream["streams"]["partial"]["models"][-1])
        for k,v in info["sources"].items():
            self.assertEqual(sha256((t.HERE/k).read_bytes()).hexdigest(),v)
