from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import train as t,router as c


class Gates(unittest.TestCase):
    def test_training_support(self):
        key = "1,more,0,0,0"
        item = [F(1),F(1),F(1),F(2)]
        group = {i:item for i in range(7)}
        self.assertIsNone(c.qualify(key,group,False))
        group[7] = item
        self.assertEqual(c.qualify(key,group,False)["strength"],"7/8")
        self.assertIsNone(c.qualify(key,group,True))
        for i in range(7):
            group[i] = [F(1),F(0),F(0),F(0)]
        self.assertIsNone(c.qualify(key,group,False))

    def test_no_current_action(self):
        a = (frozenset([0]),frozenset([1]),frozenset([0,1]),frozenset(),frozenset())
        history = c.History()
        self.assertEqual(c.decide(history,a,{},c.MAIN),(c.POOL,"short"))
        history = history.advance(a[0],a)
        self.assertTrue(history.difference)
        self.assertFalse(history.parallel)
        self.assertEqual(c.decide(history,a,{},c.MAIN),(c.POOL,"short"))
        history = history.advance(a[2],a)
        self.assertTrue(history.parallel)
        self.assertEqual(c.decide(history,a,{c.MAIN:{"accepted":{}}},c.MAIN),(c.POOL,"fallback"))

    def test_ledger(self):
        info = json.loads((t.HERE/"lock.json").read_bytes())
        self.assertEqual(info["folds"],20)
        self.assertEqual(info["source_packets"],59)
        for k,v in info["sources"].items():
            self.assertEqual(sha256((t.HERE/k).read_bytes()).hexdigest(),v)
        for name,group in info["fit"].items():
            for key,item in group["accepted"].items():
                self.assertGreaterEqual(item["support"],c.threshold(key))
                self.assertGreater(F(item["strength"]),c.FLOOR)
                if name=="no_extra":
                    self.assertLessEqual(F(item["extra"]),0)
