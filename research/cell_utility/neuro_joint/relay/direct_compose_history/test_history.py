from collections import Counter
from unittest import TestCase
from .codec import Link,MAX,MODES,tally,isolated
from .study import experiment


class Test(TestCase):
    def test_basic(self):
        for mode in MODES:
            link = Link()
            cost = Counter()
            for value in (b"abc",b"ABC",b"z"*40000):
                self.assertTrue(link.send(value,mode,cost))
                self.assertEqual(link.rx,link.tx)
                self.assertLessEqual(len(link.rx),MAX)
            self.assertEqual(link.applied,3)
            self.assertEqual(tally(cost),cost["payload"]+3*16)
            link.reset(cost)
            self.assertEqual(link.tx+link.rx,b"")
            self.assertEqual(tally(cost),cost["payload"]+3*16+6)

    def test_recovery(self):
        link = Link()
        self.assertTrue(link.send(b"prime"*100,"history",Counter()))
        value = b"prime"*150
        normal = isolated(link,value,"history",None)
        ack = isolated(link,value,"history","ack")
        self.assertEqual(tally(ack),tally(normal)+normal["payload"]+10)
        receipt = isolated(link,value,"history","receipt")
        self.assertEqual(tally(receipt),tally(normal)+6)
        for flag in ("wrong","missing"):
            bill = isolated(link,value,"history",flag)
            self.assertEqual(bill["resets"],1)
            self.assertEqual(bill["confirmed"],1)
        for flag in ("twice","unconfirmed"):
            bill = isolated(link,value,"history",flag)
            self.assertEqual(bill["confirmed"],0)

    def test_saturation(self):
        link = Link()
        link.sequence = link.applied = 65535
        self.assertTrue(link.send(b"example","mixed",Counter()))
        with self.assertRaises(ValueError):
            link.send(b"example","mixed",Counter())

    def test_closed(self):
        link = Link()
        self.assertFalse(link.send(b"example","mixed",Counter(),"unconfirmed"))
        self.assertEqual((link.applied,link.sequence),(1,0))
        self.assertTrue(link.closed)
        with self.assertRaises(ValueError):
            link.send(b"example","mixed",Counter())

    def test_no_bleed(self):
        x = b"fixture"*25
        events = [("a",[(0,x)],2),("a",[(1,x)],2),("b",[],0),("a",[(0,x)],2),("a",[(0,x)],2)]
        task = experiment(events,"history","task")["cost"]
        self.assertEqual(task["available"],1)
        self.assertEqual(task["resets"],9)
        for policy in ("trial","frame"):
            self.assertFalse(experiment(events,"history",policy)["cost"]["available"])
