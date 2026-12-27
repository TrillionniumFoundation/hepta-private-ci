from unittest import TestCase
from fractions import Fraction as F

from prefix import ACTIONS
from . import adapter as h,cell


class Cases(TestCase):
    def test_prefix(self):
        guessed = []
        actor = h.Reader("airline",lambda x:guessed.append(x) or (x,7))
        def index(name):
            return ACTIONS["airline"].index(name)
        actor.accept(dict(kind="calls",first=index("get_reservation_details"),count=2),False)
        actor.accept(dict(kind="result"),False)
        self.assertEqual(guessed,[])
        actor.accept(dict(kind="result"),True)
        self.assertEqual(guessed,[15])
        self.assertEqual(actor.actions,[])
        actor.accept(dict(kind="calls",first=index("cancel_reservation"),count=1),False)
        self.assertEqual(actor.actions,[h.Row(15,(15,7),2)])
        actor.accept(dict(kind="result"),True)
        actor.accept(dict(kind="reply"),False)
        self.assertEqual(actor.actions[-1],h.Row(25,(25,7),0))

    def test_transfer(self):
        a = cell.cell([(6,2),(2,0),(9,1)])
        self.assertEqual(cell.transfer(cell.transfer(cell.transfer(a))),a)
        self.assertEqual(cell.predict(cell.transfer(a),12),cell.predict(a,6))
        self.assertEqual(cell.predict(cell.START,3),(F(1,3),)*3)
        self.assertEqual(cell.predict(a,6)[2],F(11,20))

    def test_counted(self):
        labels = [(k%30,k%3) for k in range(96)]
        packets = [cell.WIRE.pack(*cell.cell(labels[t::3])) for t in range(3)]
        rebuilt = cell.merge([cell.WIRE.unpack(m) for m in packets])
        self.assertEqual(rebuilt,cell.cell(labels))
        self.assertEqual(sum(map(len,packets)),540)
