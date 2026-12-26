from unittest import TestCase
import json

from . import cost as c
from ..student_teacher_coldmeta.test_probe import blocks


class Cost(TestCase):
    def test_controls(self):
        owners={k:c.w.Owner(k,v) for k,v in blocks().items()}
        batch=[(i,i%7+10) for i in c.p.IDS]
        prices,fees=c.charges(owners,batch)
        controls=json.loads(json.dumps(c.m.controls(list(c.p.IDS)*3)))
        results=c.compare(prices,controls)
        self.assertEqual(results["cases"],247)
        self.assertEqual(prices[512]["rank"],22)
        self.assertEqual(prices[512]["edits"],sum(v for i,v in batch))
        self.assertEqual(prices[0]["base"],c.m.old.x.cold(owners,c.p.IDS,range(3)))
        self.assertEqual(prices[0]["arbitrary_minimum"],0)
        self.assertEqual(prices[0]["net"],0)
