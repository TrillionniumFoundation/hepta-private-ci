from fractions import Fraction as F
import json
import unittest
from unittest.mock import patch

from . import coupling as c, train

m = c.m


class Dependence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((train.HERE/"lock.json").read_bytes())

    def test_full_rebuild(self):
        with patch.object(c.s,"simplex",side_effect=AssertionError), \
                patch.object(m.opt,"worst",side_effect=AssertionError):
            self.assertEqual(train.build(self.lock),self.lock)

    def test_joint_masses(self):
        # Every possible size of a two-cell marginal, including the two endpoints.
        for n in range(21):
            prob = [F(n,20),1-F(n,20)]+[F(0)]*25
            for k,p in enumerate(c.FIRST):
                matrix,amount = c.joint(1,prob,k)
                self.assertEqual(amount,min(p,prob[0]))
                self.assertEqual(matrix[k][0],amount)
                self.assertEqual(list(map(sum,zip(*matrix))),prob)

    def test_exact_old_violation(self):
        item = self.lock["witness"]
        self.assertEqual(item["worst"],"2/45")
        totals = [F(0),F(0)]
        risk = F(0)
        for record in item["branches"]:
            i = record["role"]
            y = F(record["probability"])
            totals[i] += y
            rows = [m.b.private.dense(row,27,F) for row in record["coupling"]]
            self.assertEqual(tuple(map(sum,rows)),c.FIRST)
            for k in range(3):
                for l,v in enumerate(c.FIRST):
                    observed = sum(row[n] for row in rows for n,z in enumerate(m.opt.scenarios(3))
                                   if z[k]==l)
                    self.assertEqual(v,observed)
            risk += y*sum(x for j,x in enumerate(rows[i]) if record["event"]&(1<<j))
        self.assertEqual(totals,[1,1])
        self.assertEqual(risk,F(2,45))
        self.assertGreater(risk,m.s.LIMIT)

    def test_contingent_rates(self):
        row = self.lock["summary"]
        self.assertEqual(row["universal"],"1/2")
        self.assertEqual(row["comparisons"]["joint"]["violations"],122)
        self.assertEqual(row["comparisons"]["preselection"]["violations"],0)
        self.assertEqual(self.lock["pooled"]["pooled_only"],"9/200")
        for x in self.lock["certificates"].values():
            self.assertEqual(x["lower"],x["upper"])
            self.assertLessEqual(F(x["worst"]),m.s.LIMIT)
