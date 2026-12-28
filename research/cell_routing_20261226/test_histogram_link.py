import json
from hashlib import sha256
from pathlib import Path
from unittest import TestCase

from context_histogram import CAP,pack_counts,valid
from histogram_link import HEADER,ENTRY,Plan,merge,packet,read
from histogram_sender import encode

HERE=Path(__file__).resolve().parent


class Link(TestCase):
    def setUp(self):
        self.plan=Plan("78"*32,(3,2),2)
        self.events=([(0,0,5),(0,5,1),(0,0,5)],[(1,0,0),(0,5,1)])
        self.raw=[packet(self.plan,i,z) for i,z in enumerate(self.events)]

    def test_sender(self):
        for i,z in enumerate(self.events):
            self.assertEqual(encode(dict(scope=self.plan.scope,counts=self.plan.counts,node=i,events=z)),
                             self.raw[i])
        self.assertEqual(merge(self.plan,self.raw[::-1]),pack_counts(28,sum(self.events,[])))
        self.assertEqual(merge(self.plan,[self.raw[1]],frozenset([0])),pack_counts(28,self.events[1]))
        self.assertEqual(merge(self.plan,[],frozenset([0,1])),())

    def test_exact_membership(self):
        a,b=self.raw
        for data,drop in [([a,a],[]),([b,b],[]),([a],[]),([a,b],[1]),([b],[1]),([],[2])]:
            with self.assertRaises(ValueError):
                merge(self.plan,data,frozenset(drop))

    def test_partial_and_header(self):
        a=self.raw[0]
        for raw in [a[:i] for i in range(len(a))]+[a+b"x"]:
            with self.assertRaises(ValueError):
                read(self.plan,raw)
        for offset in (0,4,6,8,40,42,44,48):
            x=bytearray(a)
            x[offset]^=1
            with self.assertRaises(ValueError):
                read(self.plan,bytes(x))

    def test_entries(self):
        a=self.raw[0][:HEADER.size]
        for p,q in [((1,1),(1,2)),((5,2),(1,1)),((2,0),(4,3)),
                    ((2,2),(28**3,1)),((1,1),(2,1)),((1,2),(3,2))]:
            with self.assertRaises(ValueError):
                read(self.plan,a+ENTRY.pack(*p)+ENTRY.pack(*q))

    def test_total_limit(self):
        self.assertFalse(valid(2,((0,0,CAP,(0,CAP)),(0,1,1,(1,0)))))
        self.assertTrue(valid(2,((0,0,CAP,(CAP,0)),)))
        with self.assertRaises(ValueError):
            pack_counts(28,[(0,0,28)])

    def test_structure_does_not_prove_origin(self):
        # A producer could replace valid labels while keeping count and scope.
        changed=self.raw[0][:HEADER.size]+ENTRY.pack(6,2)+ENTRY.pack(7,1)
        altered=merge(self.plan,[changed,self.raw[1]])
        self.assertNotEqual(altered,merge(self.plan,self.raw))
        self.assertNotEqual(changed,self.raw[0])

    def test_withdrawal(self):
        records=json.loads((HERE/"histogram_withdraw.json").read_bytes())
        trained=json.loads((HERE/"histogram_run.json").read_bytes())
        base={r["size"]:r for r in trained if r["seed"]==0}
        self.assertEqual([(q["size"],q["cells"]) for q in records],
                         [(n,k) for n in (32,96,256) for k in (1,2,4,8)])
        self.assertEqual(sum(len(row["runs"])-1 for row in records),45)
        for q in records:
            reference=base[q["size"]]
            self.assertEqual(q["data"],reference["counted"])
            self.assertEqual(q["runs"][0]["states"],reference["weighted"]["states"])
            self.assertEqual([r["drop"] for r in q["runs"]],[None,*range(q["cells"])])
            self.assertEqual(q["owners"],1)
            self.assertEqual(q["external"],(q["cells"],q["size"])==(2,96))
            for row in q["runs"]:
                self.assertEqual(row["clean_start"],reference["init"])
                self.assertEqual(row["state"],row["states"][-1])
                self.assertEqual(len(row["states"]),8)
                i=row["drop"]
                self.assertEqual(row["remaining"],q["events"]-(0 if i is None else q["shards"][i]))
                if i is not None:
                    self.assertNotEqual(row["state"],q["runs"][0]["state"])

    def test_relay(self):
        report=json.loads((HERE/"histogram_relay.json").read_bytes())
        self.assertFalse(report["independent_consumption"])
        self.assertEqual((report["hosts"],report["operators"]),(2,1))
        rows=json.loads((HERE/"histogram_withdraw.json").read_bytes())
        q,=[q for q in rows if q["external"]]
        for i,node in enumerate(report["observed"]):
            self.assertEqual(node["node"],i)
            self.assertEqual(node["implementation"],sha256((HERE/"histogram_sender.py").read_bytes()).hexdigest())
            self.assertEqual(node["events"],q["shards"][i])
            self.assertEqual(node["scope"],q["scope"])
            self.assertEqual(node["bytes"],HEADER.size+node["unique"]*ENTRY.size)
            self.assertEqual(node["bytes"],q["bytes"][i])
