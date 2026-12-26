import json
from pathlib import Path
from unittest import TestCase
from ..scope.convert import identity
from .policy import EPOCHS,WIDTH,SIZE,METHODS
from .measure import requirements

HERE = Path(__file__).parent


class Records(TestCase):
    def test_parents(self):
        x = json.loads((HERE/"results.json").read_bytes())
        lock = json.loads((HERE/"sealed.json").read_bytes())
        self.assertEqual(identity(lock),x["lock"])
        self.assertEqual(lock["registration"]["old_subject_overlap"],0)
        self.assertEqual(x["stats"],dict(forwarded=EPOCHS*SIZE*WIDTH*12,projected=5953,multiple=0))
        self.assertEqual(x["old_exact"],dict(home=0,remote=0,near=12260))
        self.assertFalse(x["all_passed"] or x["adoptions"])
        for mode,panel in x["results"].items():
            m = panel["methods"]
            self.assertEqual(set(m),set(METHODS))
            for name,record in m.items():
                p = record["primary"]["total"]
                for k in ("home","remote","near","edges","remote_routed","home_routed","changed"):
                    self.assertEqual(p[k],sum(r["total"][k] for r in record["epochs"][1:]))
                self.assertEqual((p["remote"],p["home"],p["near"]),(2688,2688,26880))
                self.assertEqual(p.get("good",0),p["remote_routed"])
            for k,gates in panel["requirements"].items():
                self.assertEqual(gates,requirements({k:z["primary"] for k,z in m.items()},k))
                self.assertEqual(panel["passed"][k],all(gates.values()))
                self.assertEqual(panel["passed"][k],mode=="steady")
            self.assertEqual(m["all"]["primary"]["total"]["remote_routed"],2557)
            self.assertEqual(m["history"]["primary"]["total"]["edges"],672)
        self.assertEqual(x["results"]["switch"]["methods"]["history"]["late"]["total"]["remote_routed"],0)
