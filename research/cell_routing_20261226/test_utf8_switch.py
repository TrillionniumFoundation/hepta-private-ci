"""Causality, reference mixture, and small independent enumerations."""
from itertools import product
from math import fsum,log2
import unittest

import numpy as np
from utf8_route_switch import switch,vote
from utf8_switch_live import MAIN,ALT,PrefixVotes,evaluate
from utf8_suffix import Cell,table
from utf8_content import train,encode


class Switching(unittest.TestCase):
    def test_hmm_all_paths(self):
        alt=[.9,.1,.8,.9,.2,.15]
        base=[.5,.3,.4,.1,.7,.8]
        for k in range(1,7):
            r=0.
            p=0.
            for a,b in zip(alt[:k],base[:k],strict=True):
                increment,p=switch(p,-log2(b),-log2(a),1/16)
                r+=increment
            values=[[],[]]
            for path in product(range(2),repeat=k):
                prev=0
                mass=1.
                for i,x in enumerate(path):
                    mass*=(1 if x!=prev else 15)/16*(alt[i] if x else base[i])
                    prev=x
                values[prev].append(mass)
            s=fsum(map(fsum,values))
            self.assertAlmostEqual(r,-log2(s),places=12)
            self.assertAlmostEqual(p,fsum(values[1])/s,places=12)

    def test_before_symbol_no_cross_boundary(self):
        table={256*256+1:0,257:2,258:1,513:3}
        for cfg in (MAIN,ALT):
            docs=[bytes([1,2,1,1,1]*6),bytes([1]),bytes([2,1,0,2])]
            x=np.array(list(b"".join(docs)))
            sizes=list(map(len,docs))
            start=np.cumsum(sizes)-sizes
            row=np.arange(len(x))
            data=dict(x=x,start=start,row=row,pos=row-np.repeat(start,sizes))
            fast=vote(data,table,cfg.width,cfg.minimum)
            answers=[]
            for text in docs:
                a=PrefixVotes(table,cfg)
                self.assertIsNone(a.select())
                for z in text:
                    j=a.select()
                    answers.append(10 if j is None else j)
                    a.observe(z)
            np.testing.assert_array_equal(fast,answers)
            self.assertEqual(fast[2],10 if cfg==MAIN else 0)
            self.assertEqual(fast[3],10 if cfg==MAIN else 0)

    def test_repeated_and_mixed(self):
        nets=[]
        for s in "abc中文語る한국어":
            words=[s*32]
            nets.append(Cell(train(encode(words)),table(words)))
        nets=nets[:10]
        self.assertEqual(len(nets),10)
        # Deliberately select a nonwinning trained stream.
        votes={i*256+j:8 for i in (256,97,98) for j in (97,98)}
        for cfg in (MAIN,ALT):
            for word in ("a","a"*81,"abab"*14+"文語","한A語🙂"):
                q=evaluate(nets,word,(np.eye(10,dtype=bool),votes),cfg)
                self.assertLessEqual(q.visits,len(word.encode())*10)
                self.assertLessEqual(q.switched,min(q.base+1,q.fallback+2)+1e-8)
                if word=="a"*81:
                    self.assertGreater(q.extra,0)
                    self.assertLess(q.visits,810)
