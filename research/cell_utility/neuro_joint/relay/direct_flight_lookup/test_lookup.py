from itertools import product
from types import SimpleNamespace
from unittest import TestCase
from ..direct_flight_half.test_half import EDGES
from ..direct_flight_witness.price import Cell,INF
from ..direct_flight_meter.codec import narrow
from .address import request,asked,answer,Window,size,length,bound
from .policy import Lookup,MODES,resolver


class Protocol(TestCase):
    def test_fields(self):
        agenda = list(range(32))
        for n in range(1,33):
            rows = agenda[-n:]
            client = Window()
            packet = client.start(1,agenda,rows)
            self.assertEqual(asked(1,agenda,packet),rows)
            reply = answer(1,[k%8 for k in rows])
            sinks,ack = client.finish(1,reply)
            self.assertEqual(sinks,{k:k%8 for k in rows})
            self.assertEqual(ack,b"\x01")
            self.assertEqual(len(packet+reply+ack),size(n))
            self.assertEqual(len(narrow({k:100 for k in rows})),length(n))

    def test_expired(self):
        agenda = list(range(32))
        client = Window()
        client.start(1,agenda,[0])
        self.assertEqual(client.finish(1,answer(2,[3])),({},b"\xff"))
        with self.assertRaises(ValueError):
            client.finish(1,answer(1,[3]))
        with self.assertRaises(ValueError):
            client.start(1,agenda,[0])
        client.start(2,agenda,[31])
        self.assertEqual(client.finish(2,answer(2,[4]),True),({},b"\xff"))
        client.start(3,agenda,[7])
        with self.assertRaises(ValueError):
            client.finish(3,b"\x03\x80")
        with self.assertRaises(ValueError):
            asked(1,agenda,b"\x01\x20\x01\x00\x00\x00")
        with self.assertRaises(ValueError):
            request(12,agenda,[2])

    def test_relaxation(self):
        for n in range(1,5):
            counts = [n]*5+[n-1,n]
            mandatory = [0,0,1,0,0,0,n-1]
            before,upper,margin = bound(counts,mandatory,n)
            self.assertEqual(margin,before-upper-size(n))
            brute = max(sum(length(min(high,low+targets.count(i)))
                            for i,(high,low) in enumerate(zip(counts,mandatory,strict=True),1))
                        for targets in product(range(8),repeat=n))
            self.assertEqual(upper,brute)


class Exercise(TestCase):
    def test_price(self):
        runs = {r:Lookup(EDGES,"gate",r) for r in MODES}
        root = Cell({(0,1):0})
        schedule = list(range(384))
        schedule[0],schedule[69] = schedule[69],0
        for t in range(1,145):
            i = (t-1)%12
            later = set(schedule[32*(i+1):32*(i+2)])
            now = schedule[32*i:32*i+32]
            seen = [set(now[j::8]) for j in range(8)]
            books = [SimpleNamespace(own={},full={},parts=[],index={}) for _ in range(8)]
            if t==2:
                books[1].full[0] = 95
            for rule,service in runs.items():
                service.plan(t,seen,later,resolver(rule,t,{0:5}))
                orders = [(69,0,97,INF,True)] if t==3 else []
                service.step(t,orders,books,root,[0]*8,[0]*8,False)
        records = {k:v.record([69]) for k,v in runs.items()}
        for k,v in records.items():
            self.assertEqual(v["record"][0],int(k!="wrong"))
        self.assertEqual(records["safe0"],records["ask"])
        self.assertEqual(records["safe8"],records["broadcast"])
        self.assertEqual(records["late"]["base"],records["broadcast"]["base"])
        self.assertEqual(records["stale"]["record"],records["late"]["record"])
        self.assertEqual(records["missing"]["record"][1],records["broadcast"]["base"][1]+2)
