"""No model downloads required. Check the recorded cohort, votes, accounting and erasure."""
from hashlib import sha256
import json
import unittest

from open_admit import FEATURES,NEURAL,SCHEMES,TEACHERS
from open_decoder import BASE,body
from open_teacher import MODES


def load(name):
    return json.loads((BASE/(name+".json")).read_bytes())


class Sparse(unittest.TestCase):
    def test_teachers(self):
        for key in TEACHERS:
            r = load("open_teacher_"+key)
            first = load("open_position_"+key)
            self.assertEqual(first["trace"],r["traces"])
            self.assertEqual(first["vocab"]["in_menu"],142)
            self.assertEqual(sum(first["vocab"]["by_letter"]),142)
            self.assertEqual(len(first["checks"]),6)
            for m in MODES:
                n = sum(v[1] for k,v in r["counts"].items() if k.startswith(m+"_train"))
                self.assertEqual(n,r["online"][m]["accepted"])
                self.assertEqual(n,4 if key=="q" and m=="once" else 0)
                self.assertEqual(sum(v[0] for k,v in r["counts"].items() if k.startswith(m+"_")),142)

    def test_cohorts(self):
        teachers = {k:load("open_teacher_"+k) for k in TEACHERS}
        total = 0
        for mode in MODES:
            for feature in FEATURES:
                a = load(f"school_{mode}_{feature}")
                self.assertEqual(a["sources"],{k:t["traces"] for k,t in teachers.items()})
                self.assertEqual(a["vectors"],{k:t["embeddings"] for k,t in teachers.items()})
                out = a["outputs"]
                self.assertEqual(set(out),set(SCHEMES)|{"bp_"+k for k in NEURAL})
                for z in out.values():
                    c = z["coverage"]
                    self.assertEqual(z["sdk"],c["test"][:3])
                    summed = [sum(v[i] for k,v in c.items() if k!="test") for i in range(8)]
                    self.assertEqual(summed,c["test"])
                    self.assertEqual(c["test"][0],78)
                    self.assertEqual(c["test"][1],a["census"]["test"][4]+summed[5]-summed[6])
                    total += 78
                for kind,deleted in a["withdrawals"].items():
                    for key in TEACHERS:
                        self.assertEqual(deleted[key]["before"],out[kind]["rows"])
                        self.assertLess(deleted[key]["error"],1e-8)
                self.assertEqual(a["withdrawals"]["first"]["q"]["after"],0)
                self.assertEqual(a["withdrawals"]["first"]["s"]["after"],out["both"]["rows"])
                constant = sha256(body(["B" if mode=="once" else ""]*78)).hexdigest()
                self.assertEqual(out["bp_both"]["plans"],constant)
                if feature!="text":
                    self.assertEqual(out["both"]["plans"],constant)
        self.assertEqual(total,6552)
