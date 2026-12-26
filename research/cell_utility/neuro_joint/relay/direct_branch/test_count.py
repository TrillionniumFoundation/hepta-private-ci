from fractions import Fraction as F
from unittest import TestCase

import numpy as np

from transfer_domain.freeze import features
from ..direct_few.study import partition
from ..direct_few.test_few import fixture
from .count import BRANCHES,FIELDS,REGIMES,fit,mark,rates,reference,weighted


class CounterTest(TestCase):
    def test_layout(self):
        rows = []
        for last in ("","tool"):
            for users in (1,2):
                structural = features("user",[last],users,2,0,False)
                rows.append(np.r_[structural,np.zeros(256)])
        x = np.stack(rows)
        self.assertEqual(mark(x,"last").tolist(),[0,0,1,1])
        self.assertEqual(mark(x,"first").tolist(),[1,0,1,0])
        self.assertEqual(mark(x,"hash").sum(),0)
        x[:,64:] = np.random.default_rng(921).normal(size=(4,256))
        self.assertEqual(mark(x,"last").tolist(),[0,0,1,1])
        self.assertEqual(mark(x,"first").tolist(),[1,0,1,0])

    def test_populations(self):
        self.assertEqual(reference(bytes([0,1,1,1]),bytes([1,1,1,0])),FIELDS.pack(0,1,1,2))
        with self.assertRaises(ValueError):
            reference(bytes(513),bytes(513))
        with self.assertRaises(ValueError):
            reference(bytes([2]),bytes([0]))
        self.assertEqual(rates((0,0,3,1)),(.25,.25))
        self.assertEqual(weighted([(127,0,0,0),(0,1,0,0)]),[F(1,2),F(1,2),0,0])

    def test_bills(self):
        blocks,_,_ = partition(fixture(),False,32)
        for kind in BRANCHES:
            for r in REGIMES:
                stats,times = fit(blocks,kind,r,reference)
                self.assertEqual(stats["ledger"],dict(upload=196,returned=196,ack=147))
                self.assertEqual(sum(map(sum,stats["support"])),320)
                self.assertEqual(stats["calls"],32 if r=="task" else 8)
                self.assertGreaterEqual(times["fit"][0],times["kernel"])
                if r=="event":
                    self.assertEqual(stats["drift"],0.)

    def test_long_task(self):
        blocks = []
        for i in range(8):
            x = np.zeros((32,320),"<f4")
            y = np.zeros(32,"<f4")
            y[-1] = 1
            labels = np.full(len(y),i)
            labels[-1] += 8
            blocks.append((x,y,labels))
        event,_ = fit(blocks,"constant","event",reference)
        task,_ = fit(blocks,"constant","task",reference)
        self.assertEqual(event["shared"],[1/32,1/32])
        self.assertEqual(task["shared"],[.5,.5])
