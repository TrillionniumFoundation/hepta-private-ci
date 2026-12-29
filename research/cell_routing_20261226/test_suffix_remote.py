import unittest
from fractions import Fraction
import numpy as np

from suffix_inputs import LANG,sha
from suffix_train import pack,EOS
from suffix_remote import (SCALE,WIDTH,Local,seal,open_packet,respond,words,number,
                           followup,valid_path)
from suffix_merge import direct
from suffix_challenge import propose
from suffix_exact import exact,make_table
from suffix_finish import finish,invert
from test_suffix_route import scalar


class RemoteCheck(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(5140)
        self.rows = [bytes(v) for v in rng.integers(0,5,(64,8),dtype=np.uint8)]
        src = [direct([bytes(v) for v in rng.integers(i,i+4,(48,19),dtype=np.uint8)])
               for i in range(3)]
        self.counts = src
        self.tables = [make_table(c) for c in src]
        self.local = [Local(c) for c in src]
        self.states = [sha(pack(c)) for c in src]
        self.request = seal(dict(count=len(self.rows),states=self.states,round=1),b"".join(self.rows))
        self.first = [respond(l,n,s,self.request) for l,n,s in zip(self.local,LANG,self.states)]
        self.early,chosen,self.challenge = propose(self.request,self.first)
        self.second = [respond(l,n,s,self.request,self.challenge,p)
                       for l,n,s,p in zip(self.local,LANG,self.states,self.first)]

    def test_direction(self):
        for c,source in zip(self.counts,self.local):
            for x in self.rows[:4]:
                q = Fraction(1)
                for j,y in enumerate(x):
                    q *= scalar(c,x[:j])[y]
                bound,actions,gaps = source.trace(x,bytes([1,0,0,1,0,0,2,3]))
                self.assertLessEqual(q*SCALE,bound)
                self.assertLess(bound,q*SCALE+1)
                for j,g in enumerate(gaps):
                    y = actions[j]
                    p = scalar(c,x+actions[:j])
                    v = SCALE*q*(p[y]-max(p[:y]+p[y+1:]))
                    self.assertLessEqual(g,v)
                    self.assertGreater(g,v-1)
                    q *= p[y]

    def test_boundaries(self):
        for v in (-SCALE,-1,0,1,SCALE):
            self.assertEqual(number(words(v)),v)
        with self.assertRaises(ValueError):
            words(SCALE+1)
        with self.assertRaises(ValueError):
            number(bytes(WIDTH+1))
        self.assertFalse(valid_path(bytes([EOS,0]*4)))
        self.assertFalse(valid_path(bytes([255]*8)))
        self.assertTrue(valid_path(bytes([EOS])+bytes([255]*7)))

    def test_enter(self):
        raw,r = finish(self.request,self.first,self.challenge,self.second,self.tables)
        dense = b"".join(exact(self.tables,x)[0] for x in self.rows)
        self.assertEqual(raw,dense)
        self.assertEqual(sum(r[k] for k in ("first","second","fallback")),len(self.rows))
        self.assertGreater(r["fallback"],0)
        self.assertGreater(r["first"]+r["second"],0)
        self.assertEqual(invert(raw,list(range(len(self.rows)))),raw.replace(bytes([EOS]),b"\xff"))

    def test_early_stop(self):
        src = direct([bytes(range(8))]*20)
        local = Local(src)
        upper,p,gaps = local.trace(bytes(range(8)))
        self.assertEqual(p,bytes([EOS])+b"\xff"*7)
        self.assertEqual(len(gaps),1)

    def test_response_order(self):
        with self.assertRaises(ValueError):
            propose(self.request,self.first[::-1])
        with self.assertRaises(ValueError):
            propose(self.request,self.first[:2])
        with self.assertRaises(ValueError):
            finish(self.request,self.first,self.challenge,self.second[::-1],self.tables)
        with self.assertRaises(ValueError):
            propose(self.request,[self.first[0]]*3)

    def test_batch_change(self):
        for blob in (self.request+b"x",self.first[1][:-1],self.second[1]+b"x"):
            with self.assertRaises(ValueError):
                open_packet(blob)
        head,raw = open_packet(self.request)
        other = seal(head,raw[::-1])
        with self.assertRaises(ValueError):
            propose(other,self.first)
        with self.assertRaises(ValueError):
            respond(self.local[0],LANG[0],self.states[1],self.request)
        with self.assertRaises(ValueError):
            respond(self.local[0],LANG[0],self.states[0],self.request,self.challenge,self.first[1])
        with self.assertRaises(ValueError):
            followup(self.challenge,other,self.rows)
        h,data = open_packet(self.second[0])
        with self.assertRaises(ValueError):
            finish(self.request,self.first,self.challenge,[seal(h,data[:-1])]+self.second[1:],self.tables)


if __name__=="__main__":
    unittest.main()
