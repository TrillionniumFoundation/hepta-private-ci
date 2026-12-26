import json
import os
import unittest
from fractions import Fraction as F
import diversity_eval as d
from diversity_data import Panel


def read(name):
    return json.loads((d.HERE/("diversity_"+name+".json")).read_bytes())


class Scoring(unittest.TestCase):
    def test_example(self):
        p = Panel("tiny",(0,1,2),("x","y"),(((1,2),(0,6)),((0,3),(1,4)),((0,1),(0,8))))
        v = d.eval_matrix(p,(0,1))
        self.assertEqual(v["rescued"],[[0,1,0],[1,0,0],[1,1,0]])
        self.assertEqual(v["extra"],[[6,4,8],[2,3,1],[8,7,9]])
        rows,stats = d.score(p,(0,1),dict(global_top=[1,0,0],learned=[1,2,0]))
        self.assertEqual(stats["ways"],2)
        self.assertEqual(rows[2]["extra_same_degrees"],F(15,2))
        self.assertEqual(stats["summary"]["retry"],4)

    def test_counts(self):
        for name,v in read("result").items():
            full = read(name)
            self.assertEqual(v,full["total"])
            self.assertEqual(F(v["rescued_learned"])-F(v["rescued_same_degrees"]),F(v["edge_effect"]))
            for metric in ("first","first_calls","retry","attempts","rescued_learned",
                           "rescued_same_degrees","extra_global_top","oracle"):
                self.assertEqual(F(v[metric]),sum(F(t[metric]) for t in full["by_client"]))
                self.assertEqual(F(v[metric]),sum(F(t["summary"][metric]) for t in full["groups"].values()))

    @unittest.skipUnless(os.getenv("MATRIX"),"public archived metrics required")
    def test_published(self):
        _,panels = d.inspect(os.environ["MATRIX"])
        locks = read("lock")
        out = d.run(panels,locks)
        for k,v in out.items():
            self.assertEqual(json.loads(json.dumps(v,default=str)),read(k))
        locks["transfer_verified"]["all"]["learned"][1]=1
        with self.assertRaises(ValueError):
            d.run(panels,locks)
