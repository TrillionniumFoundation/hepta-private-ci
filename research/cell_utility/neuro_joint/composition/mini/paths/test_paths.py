import json
import os
from pathlib import Path
from unittest import TestCase,skipUnless

import numpy as np

from ..source import END,INDEX
from .codec import (DRAWS, FIXED, K, contribution, decode, encode, grouping,
                    publish, receive, sensitivity_bound, vector)
from .study import claims, run


HERE = Path(__file__).parent


class Protocol(TestCase):
    def test_adjacency(self):
        one = contribution([0]*4)
        two = contribution([INDEX[(END,)*3]]*4)
        self.assertEqual(abs(one-two).sum(),8)
        self.assertEqual(abs(one-contribution([])).sum(),4)
        for names in FIXED.values():
            a = np.bincount(grouping(names),weights=one)
            b = np.bincount(grouping(names),weights=two)
            self.assertEqual(np.abs(a-b).sum(),8)
        with self.assertRaises(ValueError):
            contribution([0]*5)
        for r in (1,2,4):
            self.assertLess(sensitivity_bound(False,2*r,r),4)
            self.assertLess(sensitivity_bound(True,4*r,r),4)

    def test_inventory(self):
        for k,names in FIXED.items():
            labels = grouping(names)
            sizes = np.bincount(labels)
            self.assertEqual(len(labels),K)
            self.assertTrue((sizes[:k]==1).all())
            self.assertEqual(sizes[k],512-sum(i!=INDEX[(END,)*3] for i in names))
            self.assertEqual(sizes[k+1],73-int(k==3))
            self.assertAlmostEqual(vector(np.zeros(k+2),names).sum(),2.5)
        for names in ((0,1,K),(0,0,0),(0,2,1),(1,2),(0,1,-1)):
            with self.assertRaises(ValueError):
                grouping(names)

    def test_aliasing(self):
        i,j = INDEX[(2,0,0)],INDEX[(3,0,0)]
        a,b = contribution([i]*4),contribution([j]*4)
        for k in (3,8):
            fixed = [publish(t,k,False,6,0,0,0,0) for t in (a,b)]
            self.assertEqual(fixed[0],fixed[1])
            q,named = receive(*fixed,k,False,6,0)
            self.assertEqual(q[0,i],q[0,j])
            self.assertFalse(named[0,i] or named[0,j])
            # Unprotected adaptive support can expose the same difference.
            self.assertNotEqual(publish(a,k,True,6,0,0,0,0),publish(b,k,True,6,0,0,0,0))

    def test_framing(self):
        for k,adaptive,bits,total in ((3,False,6,46),(3,True,6,54),(8,False,6,54),
                                      (8,True,6,74),(8,False,16,78)):
            counts = np.arange(k+2)*50
            raw = encode(FIXED[k],counts,adaptive,bits,5)
            names,got = decode(raw,k,adaptive,bits,5)
            self.assertEqual(FIXED[k],names)
            self.assertEqual(2*len(raw),total)
            self.assertEqual(encode(names,got,adaptive,bits,5),raw)
            wanted = counts if bits==16 else np.minimum((counts+2)//4,63)*4
            np.testing.assert_array_equal(got,wanted)
            for broken in (raw[:-1],raw+b'x',b'!'+raw[1:]):
                with self.assertRaises(ValueError):
                    decode(broken,k,adaptive,bits,5)
            if bits==6:
                with self.assertRaises(ValueError):
                    decode(raw[:-1]+bytes([raw[-1]|128]),k,adaptive,bits,5)
            with self.assertRaises(ValueError):
                decode(raw,k,adaptive,bits,4)
        bad = encode((1,2,3),np.zeros(5,dtype=int),True,6,1)
        with self.assertRaises(ValueError):
            decode(bad[:19]+bytes(8),3,True,6,1)

    def test_two_stage(self):
        empty = contribution([])
        clean = publish(empty,3,True,6,0,1,0,0)
        self.assertEqual(decode(clean[0],3,True,6,0)[0],(0,1,2))
        inputs = [publish(empty,3,True,6,4,j,0,0) for j in range(2)]
        self.assertNotEqual(*inputs)
        self.assertEqual(inputs[0],publish(empty,3,True,6,4,0,0,0))
        self.assertNotEqual(inputs[0],publish(empty,3,True,6,4,0,1,0))
        p,names = receive(*inputs,3,True,6,0)
        self.assertEqual(p.shape,(DRAWS,K))
        self.assertTrue(((3<=names.sum(axis=1))&(names.sum(axis=1)<=6)).all())
        np.testing.assert_allclose(p.sum(axis=1),1.)
        np.testing.assert_array_equal(receive(*inputs[::-1],3,True,6,0)[0],p)


class Rebuild(TestCase):
    def test_regression(self):
        current = json.loads((HERE/"results.json").read_text())
        data = current["results"]["0"]
        self.assertEqual(current["tests"],claims(data["scores"]))
        self.assertEqual(current["passed"],all(current["tests"].values()))
        for name in ("fixed8","fixed3"):
            self.assertEqual(data["coverage"][name]["other_tool"]["singleton"],0.)
        for r,d in current["results"].items():
            for v in d["tariffs"].values():
                self.assertEqual(v["all_transmissions"],3*v["bytes_per_receiver"])
            self.assertEqual(d["tariffs"]["adaptive3"]["bytes_per_receiver"],54*max(1,int(r)))
        old = json.loads((HERE.parent/"position"/"results.json").read_text())
        for m,p in data["scores"].items():
            for k,tag in (("position54","g4_q5_b6"),("position146","g9_q16_b0")):
                self.assertEqual(p[k]["overall"],old["fresh"]["panels"][m][tag]["overall"])

    @skipUnless(os.environ.get("MINI_TREE"),"requires public pinned simulations")
    def test_replay(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),json.loads((HERE/"results.json").read_text()))
