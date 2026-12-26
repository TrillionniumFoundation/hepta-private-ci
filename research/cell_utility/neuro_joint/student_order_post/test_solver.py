from fractions import Fraction as F
from itertools import permutations
import json
import unittest
from unittest.mock import patch

from . import solver as s, train


class Post(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((train.HERE/"lock.json").read_bytes())

    def test_recheck(self):
        with patch.object(s.m.opt,"worst",side_effect=AssertionError):
            self.assertEqual(train.build(self.lock),self.lock)

    def test_permutations_and_reverse(self):
        for k,counts,cue in s.contexts():
            entries = tuple(i for i,n in enumerate(counts) for _ in range(n))
            item = self.lock["certificates"][k]
            self.assertEqual(item["lower"],item["upper"])
            fixed = F(4,50)+(F(11,100) if len(entries)>1 else F(0))
            for ids in set(permutations(entries)):
                for reverse in (True,False):
                    plans = s.route(self.lock,ids,cue,reverse)
                    value = sum(F(row["value"]) for row in plans)/len(ids)-fixed
                    self.assertEqual(value,F(item["lower"]))
                    self.assertLessEqual(sum(F(row["x"])>0 for row in plans),1)
                    if len(ids)>1:
                        risk = max(F(a["right"][g])+F(b["wrong"][g]) for i,a in enumerate(plans)
                                   for j,b in enumerate(plans) if i!=j for g in range(4))
                    else:
                        risk = max(map(F,plans[0]["right"]))
                    self.assertLessEqual(risk,s.LIMIT)

    def test_timing(self):
        revealed = self.lock["revealed"]
        self.assertEqual(F(revealed["achieved"]),F(1,20))
        row = s.route(self.lock,[0],1)[0]
        self.assertEqual(row["x"],"2/5")
        self.assertEqual(F(row["right"][0]),F(1,50))
        self.assertEqual(row["policy"][0],row["default"][0])

    def test_strict_and_negative(self):
        for item in self.lock["comparison"].values():
            self.assertGreater(item["strict"],0)
            self.assertGreater(item["losses"],0)
