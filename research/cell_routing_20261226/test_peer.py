"""Codec, propagation, cache, integrity and four-node barrier checks."""
from itertools import product
import json
import os
from pathlib import Path
import unittest

from peer_agent import Codec,HEADER,ACK,PREF,accept,canonical,digest,response,task
from peer_protocol import (HERE,SCHEDULES,WIDTHS,DIST,LOG,assignments,contacts,
                           frame,load,replay,run,summarize)


class TestPeers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = load()
        cls.codecs,cls.raw,cls.held = cls.world

    def test_scores(self):
        self.assertEqual((24,16,8),(HEADER.size,PREF.size,ACK.size))
        self.assertEqual([c.update((0,0),3) for c in self.codecs],
                         [(52612499,44488785),(30499582,44449194),(11748153,31623367)])
        self.assertEqual(len({c.payloads[3] for c in self.codecs}),1)
        for sender,receiver,mask,seen in product(self.codecs,self.codecs,range(4),range(4)):
            weights = sender.update((0,0),mask)
            p = response(sender,weights,2,3,15,seen)
            if not mask&~seen:
                self.assertEqual(p,b"")
                continue
            base = receiver.update((0,0),seen)
            z,bits,ack = accept(receiver,base,2,3,15,p)
            self.assertEqual(ack,ACK.pack(15,2,3))
            self.assertEqual(bits,mask&~seen)
            self.assertEqual(receiver.inspect(z),mask|seen)
            self.assertEqual(accept(receiver,z,2,3,15,p)[0],z)

    def test_reject(self):
        c = self.codecs[0]
        p = c.encode(0,1,15,3)
        for v in (b"",p[:40],p[1:],p+b"\0",p[:24]+p[40:]+p[24:40],p[:40]+p[24:40]):
            with self.assertRaises(ValueError):
                c.decode(0,1,15,v)
        for position in range(len(p)):
            v = bytearray(p)
            v[position] ^= 1
            with self.assertRaises(ValueError):
                c.decode(0,1,15,bytes(v))
        for args in ((1,0,15),(0,0,15),(0,1,16),(0,2,15)):
            with self.assertRaises(ValueError):
                c.decode(*args,p)
        for invalid in (((1,2,1,0),(3,4,0,0)),((1,2,0,0),(1,2,0,1)),((1,1,0,0),(2,3,0,0))):
            with self.assertRaises(ValueError):
                Codec(invalid)
        with self.assertRaises(ValueError):
            task(c,(1,0),bytes(12))

    def test_no_lookahead(self):
        for mask in range(4):
            c = self.codecs[1]
            w = c.update((0,0),mask)
            for index in range(512):
                raw = frame(self.raw,index,1)
                altered = bytearray([255]*12)
                altered[3*mask:3*mask+3] = raw[3*mask:3*mask+3]
                self.assertEqual(task(c,w,raw),task(c,w,bytes(altered)))

    def test_allocation(self):
        for g,mode,n in product(range(8),DIST,WIDTHS):
            ids = assignments(self.raw,mode,g,n)
            self.assertEqual(len(ids),512//n)
            self.assertEqual(sorted(i for step in ids for i in step),list(range(512*g,512*g+512)))
            for rule in SCHEDULES[2:]:
                for t in range(8):
                    pairs = contacts(rule,g,n,t)
                    self.assertEqual(sorted(u for i,j,_ in pairs for u in (i,j)),
                                     list(range(n)) if n>1 else [])

    def test_spread(self):
        for n in WIDTHS[1:]:
            size = n.bit_length()-1
            for start in range(size):
                for origin in range(n):
                    have = {origin}
                    for d in range(size):
                        before = set(have)
                        for a,b,_ in contacts("cube",0,n,d+start):
                            if a in before or b in before:
                                have.update((a,b))
                        self.assertEqual(len(have),2**(d+1))
                    self.assertEqual(len(have),n)

    def test_dropped_ack(self):
        a,b = [],[]
        replay(self.world,"stream",1,16,"cached",a.append)
        replay(self.world,"stream",1,16,"loss",b.append)
        self.assertTrue(any(p and not ack for s in b for _,_,p,ack in s["wire"]))
        self.assertFalse(any(not ack for s in a for _,_,p,ack in s["wire"]))
        for steps in (a,b):
            cache = {}
            for s in steps:
                for i,j,p,ack in s["wire"]:
                    self.assertEqual(bytes.fromhex(p),response(self.codecs[(1+i)%3],s["local"][i],i,j,
                                                               s["turn"],cache.get((i,j),0)))
                for i,j,p,ack in s["wire"]:
                    if ack:
                        bits = self.codecs[(1+j)%3].decode(i,j,s["turn"],bytes.fromhex(p))
                        for edge in ((i,j),(j,i)):
                            cache[edge] = cache.get(edge,0)|bits

    @unittest.skipUnless(os.getenv("PEER_FULL"),"all 448 group simulations")
    def test_replay(self):
        v = run(self.world)
        both = {}
        for mode in DIST:
            raw = json.loads((HERE/f"peer_{mode}.json").read_bytes())
            self.assertEqual(raw["fields"],list(LOG))
            both.update(raw["runs"])
        self.assertEqual(v["runs"],both)
        self.assertEqual(len(dict(summarize(v))),56)

    @unittest.skipUnless(os.getenv("TICKET_API") and os.getenv("PEER_BOOK"),"device inputs")
    def test_relay(self):
        from peer_four import four
        v = four(os.environ["TICKET_API"],os.environ["PEER_BOOK"])
        expected = json.loads((HERE/"peer_four.json").read_bytes())
        self.assertEqual(v,expected)
