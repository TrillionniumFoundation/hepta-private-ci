"""Selection and learner integrity checks without needing a compiler or deployed examples."""
from collections import Counter
from fractions import Fraction
import json
import unittest

from circuit_choose import MENU,OPTIONS,decision,route_table,select,size
from circuit_panel import questions
from circuit_choice_check import metrics
from four_input import mask
from open_decoder import BASE
from open_tasks import examples


class Choice(unittest.TestCase):
    def test_cases(self):
        items = questions()
        self.assertEqual(len({x for _,x,_ in items}|{x for _,x,_ in examples()}),654)
        counts = Counter(len(g) for n,x,g in items)
        self.assertEqual(counts,{1:32,2:96,3:192,4:192})
        correct = [mask(g) for _,x,g in items]
        for j in range(16):
            v = metrics(correct,[j]*len(correct),0)
            self.assertEqual(v["weight"],2880)
            self.assertEqual(v["good"],192 if j else 0)

    def test_training(self):
        labels = [(i%15+1) if i%7!=2 else 0 for i in range(64)]
        scores = [[[(i*117+3*j+13*k)%7-3 for k in range(4)] for j in range(4)]
                  for i in range(64)]
        counts,t = route_table(scores,labels)
        self.assertEqual(len(t),10000)
        for route in OPTIONS[::113]:
            result = [decision(row,route) for row in scores]
            hits = [sum(bool(labels[k]) and labels[k]==result[k] for k in range(i,i+16))
                    for i in (16,32,48)]
            self.assertEqual(list(t[route]),hits)
        best = select(counts,t)
        exact = min(Fraction(100*sum(z for j,z in enumerate(t[best["route"]]) if i!=j),
                            sum(z for j,z in enumerate(counts) if i!=j))
                    for i in (-1,0,1,2))-size(best["route"])
        self.assertEqual(Fraction(best["worst"]),exact)
        changed = labels[:]
        changed[:16] = [0]*16
        self.assertEqual(route_table(scores,changed),(counts,t))
        with self.assertRaises(ValueError):
            route_table(scores,labels+[0])

    def test_empty(self):
        self.assertEqual(select((0,0,0),{})["route"],(0,0,0,0))
        table = {(8,8,8,8):(0,0,1),(1,1,1,1):(0,0,1)}
        self.assertEqual(select((0,0,3),table)["route"],(1,1,1,1))

    def test_fixed_outputs(self):
        study = json.loads((BASE/"circuit_choice.json").read_bytes())
        sdk = json.loads((BASE/"circuit_sdk.json").read_bytes())
        lock = json.loads((BASE/"circuit_choice_lock.json").read_bytes())
        self.assertNotEqual(lock["stale"]["primary"]["route"],lock["single"]["primary"]["route"])
        self.assertEqual(sdk["requests"],study["requests"])
        self.assertEqual(sdk["plans"],study["plans"])
        for mode in ("script","single"):
            r = study["runs"][mode]
            for name in ("dense","primary"):
                self.assertEqual(sdk["runs"][mode][name],r["measures"][name]["raw"][:3])
            top = r["measures"]["primary"]
            self.assertEqual(r["bound"]["primary"][-1],lock[mode]["primary"]["route"])
            self.assertEqual(r["bound"]["primary"][:3],[top["net"],top["good"],top["raw"][1]])
            self.assertFalse(r["clear"])
            self.assertLessEqual(r["bound"]["fixed"][1],r["bound"]["per_position"])
            self.assertEqual(r["bound"]["same_size"],
                             sum(size(v)==top["links"] for v in OPTIONS))
            for name,item in r["measures"].items():
                for field in ("sizes","groups"):
                    self.assertEqual(sum(v["net"] for v in item[field]),item["net"])
                    self.assertEqual(sum(v["good"] for v in item[field]),item["good"])
                    self.assertEqual([sum(col) for col in zip(*(v["raw"] for v in item[field]))],
                                     item["raw"])
