from fractions import Fraction as F
from pathlib import Path
import json
import os
import unittest
import correction_score as s


class Scores(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((s.HERE/"correction_score.json").read_bytes())

    def test_records(self):
        self.assertEqual(self.d["selection"],s.PIN)
        for method,v in self.d["models"].items():
            self.assertEqual(v["c"]["top_diff"],0)
            self.assertEqual(v["c"]["action_diff"],0)
            for task,row in v["domains"].items():
                self.assertEqual([sum(r) for r in row["matrix"]],[16]*3)
                self.assertEqual(48-row["legal"],sum(r[-1] for r in row["matrix"]))
                self.assertEqual(row["correct"],sum(r[j] for j,r in enumerate(row["matrix"])))
                for phase,q in row["score"].items():
                    self.assertEqual(384*F(q["net"]),F(q["hits"])-F(q["reads"])/50-F(q["asks"])/10)
        self.assertFalse(self.d["models"]["write"]["passes_old"])

    @unittest.skipUnless(os.environ.get("TINY"),"model missing")
    def test_rebuild(self):
        e,a,z,models,lock = s.restore(Path(os.environ["TINY"]))
        rows = s.text.examples("test",("air",))
        x = e.examples(rows)
        for name,(d,cut) in models.items():
            result = s.panel(e,x,rows,e.materialize(d),cut)
            self.assertEqual(result,self.d["models"][name]["domains"]["air"])
