from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

import numpy as np

from . import dynamic as d,live,train


class Collision(unittest.TestCase):
    def test_horizon_constraint(self):
        rows=np.zeros((4,4,2,4,8),dtype=int)
        for i,n in enumerate((3,1,1,1)):
            rows[0,0,0,i,i+3]=n
        free=d.limit(rows,d.learn(rows),False,"clean")
        self.assertEqual(free["zero_accuracy"],"1/2")
        self.assertEqual(free["mean_queries"],"11/6")
        self.assertEqual(live.bounded(rows,False),"2")
        self.assertEqual(free["optimum"][2],"4/5")

    def test_disallowed_queries(self):
        stop=d.c.Node(F(1),5)
        bank={(3,2,1,"mild",0):stop}
        self.assertEqual(live.policy("lexical2","mild",2,3,1,0,{},bank,False),stop)
        with self.assertRaises(ArithmeticError):
            live.policy("lexical2","mild",2,3,1,0,{},bank,None)

    def test_utility_accounting(self):
        rows=np.zeros((3,10),np.int64)
        rows[:,[0,1,6,9]]=48*400
        item=live.report({live.MAIN:rows})[live.MAIN]
        self.assertEqual(item["exact"],"9/10")
        rows[0,6]+=2
        with self.assertRaises(ArithmeticError):
            live.report({live.MAIN:rows})

    def test_record(self):
        data=json.loads((train.HERE/"results.json").read_bytes())
        self.assertTrue(data["pristine"])
        self.assertEqual(data["gate"],live.gate(data["results"],data["limits"]))
        for name,digest in data["sources"].items():
            self.assertEqual(sha256((train.HERE/name).read_bytes()).hexdigest(),digest)
        for style,panels in data["results"].items():
            self.assertEqual(data["cluster_checks"][style],8*154)
            for ch,panel in panels.items():
                self.assertEqual(set(panel),set(live.MODES))
                self.assertEqual(panel["legacy"]["questions"],0)
                for name,record in panel.items():
                    self.assertGreaterEqual(data["runs"][style][ch][name],154*48)
                    self.assertEqual(record["unauthorized"],0)
                    self.assertLessEqual(record["write"],record["confirmation"])
                    self.assertLessEqual(record["confirmation"],record["success"])
                    self.assertAlmostEqual(record["net"],record["success"]-record["wrong_proposal"]-
                                           .1*(1-record["covered"]+record["questions"]))
                    self.assertAlmostEqual(record["lexical_minus_this"]["delta"],
                                           panel[live.MAIN]["net"]-record["net"])
                for kind in d.INFO:
                    bounds=data["limits"][style][kind][ch]
                    for j,opt in enumerate(bounds["optimum"]):
                        v=F(panel[kind+str(j)]["exact"])
                        self.assertLessEqual(v,F(opt))
                        if kind=="base" or style=="aligned":
                            self.assertEqual(v,F(opt))
        for ch,a in data["results"]["aligned"].items():
            b=data["results"]["inverted"][ch]
            for mode in ("legacy","unconditional","base0","base1","base2","ideal_sign"):
                self.assertEqual(a[mode]["sums"],b[mode]["sums"])
