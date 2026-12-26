from hashlib import sha256
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


def read(suffix):
    return json.loads((HERE/("projection"+suffix+".json")).read_bytes())


class Release(unittest.TestCase):
    def test_inputs(self):
        a,e = read(""),read("_eval")
        self.assertEqual(e["choices"],sha256((HERE/"projection.json").read_bytes()).hexdigest())
        self.assertEqual(e["scorer"],sha256((HERE/"score.py").read_bytes()).hexdigest())
        for f,pin in a["inputs"].items():
            self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),pin)
        for d in ("airline","retail"):
            for r in a[d]["parts"]:
                for name,fit in r["fits"].items():
                    best = fit["dev_hits"].index(max(fit["dev_hits"]))
                    self.assertEqual(fit["chosen"],fit["steps"][best])
                    if name.startswith("protected"):
                        self.assertEqual(fit["retention"][0]["changed"],0)
                self.assertGreater(r["fits"]["protected_direct"]["retention"][1]["changed"],1)

    def test_totals(self):
        a = read("_eval")
        for dom in ("airline","retail"):
            z = a[dom]["all"]
            for key in ("sources","folds"):
                parts = a[dom][key]
                for f in ["actions","trials"]:
                    self.assertEqual(sum(c[f] for c in parts),z[f])
                for arm,q in z["methods"].items():
                    for f,count in q.items():
                        if count is not None:
                            self.assertEqual(sum(c["methods"][arm][f] for c in parts),count)
                    self.assertIn(q["native"],[None,0])
            for name,pair in z["paired"].items():
                left,right = name.split("-")
                for target in ("actions","exact"):
                    w,l = pair[target]
                    change = z["methods"][left][target]-z["methods"][right][target]
                    self.assertEqual(w-l,change)
                    if target=="actions":
                        self.assertEqual(sum(pair["task_deltas"]),change)

    def test_clock(self):
        for run in ("_time","_repeat"):
            doc = read(run)
            for dom in ("airline","retail"):
                parts = doc[dom]["parts"]
                measures = [p for fold in parts for p in fold]
                self.assertEqual(len(measures),10)
                for item in measures:
                    for method,meter in item.items():
                        for a,b in zip(meter["until"],meter["all"],strict=True):
                            self.assertTrue(0<a<=b)
                count = sum(p["protected_direct"]["until"][0] < p["protected_bp"]["until"][0]
                            for p in measures)
                self.assertEqual(count==10,dom=="airline")
