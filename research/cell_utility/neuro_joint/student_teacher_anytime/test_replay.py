from random import Random
from unittest import TestCase

from . import replay as r


class Replay(TestCase):
    def test_order_and_budget(self):
        row = tuple(bytes((r.a.B,r.a.C,1,2,0,0)) for j in range(132))
        meter = r.Meter()
        logs = r.play([row]*512,Random(12),meter)
        for key,team in logs.items():
            self.assertTrue(0<team[0][0]<=128)
            self.assertEqual(team[0][1],3)
            self.assertEqual(team[1],[0,0,0])
        report = meter.summary(512)
        self.assertEqual(report["counts"]["fixed"][0],512)
        self.assertEqual(min(report["counts"]["cycle"]),3)
        self.assertEqual(report["bills"]["uniform"]["points"],512*96)

    def test_no_feedback_in_assignment(self):
        meters = []
        for post in (r.a.B,r.a.C):
            row = tuple(bytes((j%6,post,0,1,0,0)) for j in range(132))
            meter = r.Meter()
            log = r.play([row]*512,Random(9),meter)
            meters.append((meter.teachers,log[r.REACTIVE][0]))
        self.assertEqual(*meters)
