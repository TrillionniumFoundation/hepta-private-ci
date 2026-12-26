from fractions import Fraction as F
from random import Random
from unittest import TestCase

from ..student_teacher_dynamic.control import request
from . import table as t


def scores(**items):
    vec = [F(0)]*t.l.WIDTH
    for name,value in items.items():
        pos = 3*t.OPTIONS.index(name)
        vec[pos] = F(value)
    return tuple(vec)


def packet(i,name,rows):
    return t.l.Update(i,name,tuple(sorted(rows.items())))


class Exact(TestCase):
    def compare(self,table,items):
        data = {(i,p.source):p for i,packets in items.items() for p in packets}
        ref = t.l.Ledger(data)
        for part in data.values():
            self.assertTrue(ref.receive(part))
        self.assertEqual(table.models(),t.l.model(ref.tables()))
        self.assertEqual(table.n,ref.n)
        self.assertEqual(table.present,ref.present)
        self.assertEqual(set(table.totals),set(ref.values))
        for key,row in table.totals.items():
            self.assertEqual([F(v,table.denominator) for v in row],ref.values[key])
        for i in items:
            self.assertEqual(table.ask(i),request(ref,i))
        cold = t.Table(table.integer)
        for i in reversed(items):
            cold.add(i,items[i])
        self.assertEqual(cold.snapshot(),table.snapshot())

    def test_scale_and_ties(self):
        t0 = t.Table()
        a = packet(0,"gpt",{"1001":scores(first=F(1,7))})
        b = packet(1,"gpt",{"1001":scores(first=F(2,9))})
        t0.add(0,[a])
        t0.add(1,[b])
        self.assertEqual(t0.denominator,63)
        t0.remove(1)
        self.assertEqual(t0.denominator,7)
        t0.remove(0)
        self.assertEqual(t0.denominator,1)
        high,low = F(1),F(1)-F(1,2**55)
        self.assertEqual(float(high),float(low))
        p = packet(0,"gpt",{"1101":scores(first=low,first_unread=high)})
        t0.add(0,[p])
        self.assertEqual(t0.models()[1]["1101"],"first_unread")
        self.assertEqual(max(("first","first_unread"),key=lambda k:float(
            {"first":low,"first_unread":high}[k])),"first")
        with self.assertRaises(ValueError):
            t0.add(0,[p])

    def test_absent_state_but_present_source(self):
        table = t.Table()
        fine = "1001.user.begin.1"
        table.add(0,[packet(0,"gpt",{"0000":scores()}),packet(0,"claude",{fine:scores()})])
        table.add(1,[packet(1,"gpt",{fine:scores(first=1)})])
        table.add(2,[packet(2,"o4",{fine:scores(roster=F(3,4))})])
        self.assertEqual(table.models()[7][fine],"roster")
        self.assertEqual(t.OPTIONS[table.ask(0)[0][1][-1]],"first")
        self.assertEqual(table.models()[2][fine],"none")

    def test_zero_not_missing(self):
        table = t.Table()
        fine = "1001.user.begin.1"
        table.add(0,[packet(0,"gpt",{fine:scores()})])
        table.add(1,[packet(1,"o4",{"1001":scores(first=1)})])
        self.assertEqual(table.models()[7][fine],"none")
        self.assertEqual(t.OPTIONS[table.ask(0)[0][1][-1]],"first")
        table.add(2,[packet(2,"claude",{fine:scores()})])
        self.assertEqual(t.OPTIONS[table.ask(0)[0][1][-1]],"none")
        self.assertEqual(t.OPTIONS[table.ask(0)[0][1][2]],"first")

    def test_multiple_sources_and_order(self):
        rng = Random(191)
        for integer in (True,False):
            table,items = t.Table(integer),{}
            for i in range(6):
                items[i] = []
                for name in t.NAMES[:1+i%3]:
                    records = {}
                    for k in ("1001","1001.user.begin.1","1101","1101.tool.mixed.0"):
                        if rng.randrange(3) or not records:
                            records[k] = tuple(F(rng.randrange(-2,3),rng.randrange(1,19))
                                               for _ in range(t.l.WIDTH))
                    items[i].append(packet(i,name,records))
                table.add(i,items[i])
                self.compare(table,items)
            for i in (1,3,4,5,2,0):
                table.remove(i)
                del items[i]
                self.compare(table,items)
