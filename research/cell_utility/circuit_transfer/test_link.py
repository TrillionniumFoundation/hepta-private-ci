from fractions import Fraction as Q
from hashlib import sha256
import json
import unittest

from link_calendar import alternative,change
from link_market import supported
from link_state import (Cell,HEADER,SCORES,SIZE,exchange,message,payload,required,select,slot)
from link_study import HERE
from paid_policy import rank

Q0=("AAA","BBB",16,"economy",5)


class TestLink(unittest.TestCase):
    def test_integer(self):
        minimum={}
        for n in range(60):
            for h in range(n+1):
                minimum.setdefault(5*h-n,n)
        self.assertTrue(all(required(x)==y for x,y in minimum.items()))
        self.assertEqual((HEADER.size,SCORES.size,SIZE),(8,192,208))
        good=message(1,0,1,1)
        ok=good+SCORES.pack(192,*([0]*95))
        self.assertEqual(payload(ok,1,0,1)[0],192)
        for data in (ok[:-1],ok+b"x",good+SCORES.pack(193,*([0]*95)),
                     good+SCORES.pack(-48,-1,*([0]*94)),message(1,0,1,0)+ok[8:]):
            with self.assertRaises(ValueError):
                payload(data,1,0,1)
        with self.assertRaises(ValueError):
            payload(ok,2,0,1)
        with self.assertRaises(ValueError):
            message(1,1,1,1)

    def test_borrow_once(self):
        cells=[Cell(j,"one",0) for j in range(4)]
        self.assertEqual(exchange(cells),0)
        self.assertEqual(cells[1].decide(Q0,250),(True,False,True))
        cells[1].settle(True)
        for c in cells:
            c.close()
        self.assertEqual(exchange(cells),4*SIZE)
        i=slot(Q0,250)
        self.assertEqual(cells[0].overlays[1][i],4)
        for c in cells:
            c.close()
        self.assertFalse(any(c.overlays for c in cells))
        exchange(cells)
        self.assertEqual(cells[3].overlays[0][i],0)
        self.assertEqual(cells[0].overlays[1][i],4)

    def test_stale_and_phase(self):
        a=Cell(0,"all",0)
        with self.assertRaises(ValueError):
            a.begin()
        a.request()
        a.begin()
        a.decide(Q0,90)
        with self.assertRaises(ValueError):
            a.close()
        with self.assertRaises(ValueError):
            a.settle(None)
        a.settle(False)
        a.close()
        a.request()
        with self.assertRaises(ValueError):
            a.begin()
        raw=message(1,0,1,1)+SCORES.pack(*([0]*96))
        a.receive(1,raw)
        with self.assertRaises(ValueError):
            a.receive(1,raw)
        self.assertEqual(len(a.reply(2,message(1,2,0,0))),200)
        with self.assertRaises(ValueError):
            a.reply(2,message(1,2,0,0))

    def test_choice(self):
        gain={1:-1,2:4,3:5}
        count={1:1,2:2,3:3}
        seq=[select("choose",i,gain,count) for i in range(10)]
        self.assertEqual(seq,[(),(1,),(2,),(3,),(1,),(2,),(2,),(2,),(2,),(2,)])
        self.assertEqual(select("choose",5,{1:1,2:2,3:3},count),(1,))
        self.assertEqual(select("choose",12,gain,count),(3,))
        self.assertEqual(select("all",0,gain,count),())
        self.assertEqual(select("rotate",5,gain,count),(2,))
        self.assertEqual(slot(Q0,999),63)
        self.assertEqual(slot(Q0,50),34)

    def test_missing(self):
        for draw in (False,True):
            q=next(t for i in range(100) if
                   (rank(t:=(str(i),*Q0[1:]),0)[0]<32)==draw)
            c=Cell(0,"one",0)
            c.request()
            c.begin()
            pos=slot(q,101)
            c.overlays={1:tuple(-4 if i==pos else 0 for i in range(96))}
            self.assertEqual(c.decide(q,101),(False,draw,draw))
            c.settle(True if draw else None)
            self.assertEqual(c.events[0],(0,-1,-32 if draw else 0))
            self.assertEqual(c.seen[pos],int(draw))

    def test_time(self):
        def leg(place,leaves,arrives,cost):
            return (place,leaves,arrives,{"economy":5},{"economy":cost})
        day="2024-05-03"
        row=("AAA","BBB",day,"economy",5)
        index={("AAA",day):[leg("CCC","23:00:00","01:00:00+1",10)],
               ("CCC","2024-05-04"):[leg("BBB","01:00:00","02:00:00",20)]}
        self.assertIsNone(alternative(index,row,False))
        self.assertEqual(alternative(index,row,True),30)
        self.assertEqual(change((None,100),(30,80))["mandatory_changes"],1)
        self.assertFalse(supported(dict(opportunities=10,improvable=10)))
        self.assertTrue(supported(dict(opportunities=10,improvable=1)))

    def test_no_quotes(self):
        manifest=json.loads((HERE/"link_result.json").read_bytes())
        for f,pin in {**manifest["code"],**manifest["files"]}.items():
            self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),pin)
        self.assertEqual(manifest["costs"]["draws"],0)
        for name in manifest["files"]:
            for k,rec in json.loads((HERE/name).read_bytes()).items():
                t=rec["total"]
                self.assertEqual((t["ok"],t["opportunities"],t["feedback"]),(6336,0,0))
                self.assertEqual(Q(t["net"]),Q(19008,5)-Q(t["bytes"],65536))
                self.assertEqual(t["idle_pulls"],t["pulls"])
