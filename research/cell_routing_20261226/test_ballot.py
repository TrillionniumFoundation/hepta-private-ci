"""CPU replay of teacher actions, complementarity, and published operational counts."""
from copy import deepcopy
import json
import unittest

from ballot_audit import TEACHERS,bygroup,evidence,load,report
from ballot_inputs import ARMS,accept,confirm,digest,inputs,question
from open_decoder import BASE


class Test(unittest.TestCase):
    def test_binding(self):
        confirm()
        self.assertEqual(len(set(inputs())),143)
        for text,a,p in (("",0,0),("<|",0,0),("A",False,1),("B",4,0),("D",2,2)):
            with self.assertRaises(ValueError):
                question(text,a,p)

    def test_bias(self):
        v = [[4,2],[-6,-4],[-3,-3],[0,-1]]
        null = [[0,0]]*4
        self.assertEqual([accept(v,null,a) for a in ARMS],["AD","A","BCD","A"])
        for bias in range(-10,11):
            shifted = [[x+bias,y+bias] for x,y in v]
            self.assertEqual(accept(shifted,null,"paired"),"AD")
            self.assertEqual(accept(shifted,[[bias,bias]]*4,"offset"),"A")
        for bad in (True,1.0,2**32):
            with self.assertRaises(ValueError):
                accept([[bad,0]]*4,null,"paired")

    def test_public(self):
        src = load(BASE/"ballot_s.json",BASE/"ballot_q.json")
        plans,expected = report(src)
        obs = json.loads((BASE/"ballot_ledger.json").read_bytes())
        for k in TEACHERS:
            for arm,v in obs["models"][k]["arms"].items():
                self.assertEqual(v.pop("sdk"),{split:v["groups"][split]["count"][:3]
                                                for split in ("train","test")})
                self.assertEqual(v["actions"],digest(plans[k][arm]))
        self.assertEqual(obs,expected)
        for name,ix in bygroup():
            neither,s,q,both = expected["paired"][name]
            self.assertEqual(sum((neither,s,q,both)),len(ix))
            for key,hits in (("s",s+both),("q",q+both)):
                m = expected["models"][key]
                self.assertEqual(m["arms"]["paired"]["groups"][name]["count"][1],hits)
                self.assertTrue(all(sum(row[:4])==len(ix) for row in m["signs"][name]))

    def test_inconsistent(self):
        src = load(BASE/"ballot_s.json",BASE/"ballot_q.json")
        for k in TEACHERS:
            x = deepcopy(src[k])
            x["scores"][73][3][0] += 1
            with self.assertRaises(ValueError):
                evidence(k,x)
            with self.assertRaises(ValueError):
                evidence(k,src["s" if k=="q" else "q"])
            x = deepcopy(src[k])
            x["profile"]["checks"][0][3] = 1
            with self.assertRaises(ValueError):
                evidence(k,x)
