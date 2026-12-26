from unittest import TestCase
from ..direct_flight_synergy.links import Request
from ..direct_flight_half.test_half import A,B,D,EDGES
from .model import Work,Agent
from .workers import launch
from .audit import verify


def fixture():
    rows = [Work(0,EDGES) for _ in range(8)]
    rows[1].legs[0].add(B)
    rows[1].legs[48].update([A,D])
    rows[3].legs[48].add(B)
    rows[4].direct[56] = Request(452,0,0,1,120)
    rows[4].outcomes[452] = True
    rows[3].facts[1] = {7:5}
    rows[1].facts[50] = {7:8}
    return rows


class TestMesh(TestCase):
    def test_joint(self):
        rows = fixture()
        old = None
        for flag in (False,True):
            report = verify(launch(rows,"rolling2",flag)[0])
            self.assertEqual(report["sales"],[[452,10]])
            self.assertEqual(report["counts"][6:8],[54,15])
            self.assertEqual(report["rewards"],[0,4000,0,4000,0,0,0,0])
            if old:
                self.assertEqual(report,old)
            old = report

    def test_period(self):
        rows = fixture()
        rows[4].direct.clear()
        rows[4].direct[52] = Request(420,0,0,1,120)
        self.assertFalse(verify(launch(rows,"learn2",False)[0])["sales"])
        rows[4].direct.clear()
        rows[4].direct[96] = Request(772,0,0,1,120)
        self.assertFalse(verify(launch(rows,"learn2",True)[0])["sales"])

    def test_gate(self):
        rows = fixture()
        self.assertFalse(verify(launch(rows,"gate",False)[0])["sales"])
        rows[1].legs[48].add(B)
        report = verify(launch(rows,"gate",True)[0])
        self.assertEqual(report["sales"],[[452,2]])
        self.assertEqual(report["counts"][6:8],[36,10])

    def test_terminal(self):
        rows = fixture()
        rows[6].interrupt = True
        with self.assertRaises((EOFError,OSError,ValueError)):
            launch(rows,"learn2",False)

    def test_no_future(self):
        w = fixture()[1]
        a = Agent(1,w,"learn2")
        _,_,bids = a.prepare(1,0)
        self.assertFalse(any(bids))
        a.public[0] = 95
        with self.assertRaises(ValueError):
            a.accept(0,95)
