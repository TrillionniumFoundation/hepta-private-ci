from fractions import Fraction as F
import json
import unittest
from unittest.mock import patch

from . import freeze as f

s, m = f.s, f.s.m


class Frozen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((f.HERE/"lock.json").read_bytes())

    def test_reconstruct(self):
        for k,v in f.assumptions().items():
            self.assertEqual(self.lock[k],v)
        old = json.loads((s.prior.previous.HERE/"lock.json").read_bytes())
        prev = json.loads((s.prior.HERE/"lock.json").read_bytes())
        with patch.object(s.s,"simplex",side_effect=AssertionError), \
                patch.object(m.opt,"worst",side_effect=AssertionError):
            self.assertEqual(s.solve(old,prev,self.lock["proof"]),self.lock["proof"])

    def test_mixture_witness(self):
        for examples in self.lock["proof"]["examples"].values():
            total = F(0)
            for example in examples:
                p = F(example["probability"])
                aggregates = [F(0)]*27
                for item in example["items"]:
                    x = F(item["weight"])
                    for u,sparse in enumerate(item["joint"]):
                        row = m.b.private.dense(sparse,27,F)
                        self.assertEqual(sum(row),x*(p if u else 1-p))
                        aggregates = [v+y for v,y in zip(aggregates,row,strict=True)]
                A,b = m.opt.marginals(3)
                self.assertTrue(all(m.opt.dot(a,aggregates)==y for a,y in zip(A,b,strict=True)))
                total += F(example["achieved"])
            self.assertGreater(total,m.s.LIMIT)

    def test_policy_writing_masses(self):
        proof = self.lock["proof"]
        views = s.views(proof)
        self.assertEqual(len(views),170)
        for key,group in views.items():
            for arm in (s.MAIN,s.BLIND,s.SAFE):
                self.assertLessEqual(F(proof["risks"][key][arm]),m.s.LIMIT)
            for row in group[s.BLIND].values():
                self.assertLessEqual(s.w.mass(row),m.s.LIMIT)
            for row in group[s.SAFE].values():
                self.assertFalse(s.w.mass(row))
