"""The analytical tests and saved observations require only Python's standard library."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

from wsp_boundary import F,PIN,analytical,cases,exact,require

BASE = Path(__file__).resolve().parent
PIN_RESULT = "be1ea07d8187f7d693c71cd995013102f119de637e8ab05ae95c4a6822c0243b"


def verify(old,new):
    require(sha256(old).hexdigest()==PIN_RESULT)
    a,b = json.loads(old),json.loads(new)
    for k in ("status","source_sha256","commit","fit_call_count","autograd_calls",
              "optimizer_updates","recoverable","identity","conflicting_representation"):
        require(a[k]==b[k])
    require(a["source_sha256"]==PIN and a["fit_call_count"]==20)
    diffs = []
    for x,y in zip(a["fit_calls"],b["fit_calls"],strict=True):
        require(x["name"]==y["name"] and y["parent_unchanged"] and not y["requires_grad"])
        if x["output_sha256"]!=y["output_sha256"]:
            diffs.append(x["name"])
    for x,y in zip(a["least_squares"],b["least_squares"],strict=True):
        require(x["target"]==y["target"] and x["protection"]==y["protection"] and
                0<=y["max_absolute_error"]<1e-10 and 0<=y["normal_equation_residual"]<1e-9)
    require(all(abs(v-b["pooling"][k])<1e-10 for k,v in a["pooling"].items()))
    return diffs


class Boundary(unittest.TestCase):
    def test_counterexample(self):
        self.assertEqual(exact(16,4,0,2)[0],(F(-1,19),0))
        self.assertEqual(exact(16,4,0,3)[0],(0,0))
        self.assertEqual(exact(16,4,0,4)[0],(F(1,21),0))
        self.assertFalse(exact(16,12,2,2)[2])
        self.assertTrue(exact(16,12,4,2)[2])

    def test_exact_equations(self):
        for k,n,a,e,g in cases():
            (x,y),b,feasible = exact(n,a,e,g)
            error = -a*x+e*y-1
            ridge = a*a+e*e
            self.assertEqual((ridge+g*n)*(x-1),n*a*error)
            self.assertEqual(ridge*y,-n*e*error)
            self.assertEqual(ridge*b,-n*e*(-a+e*b-1))
            self.assertEqual(feasible,-a+6*e>0)

    def test_receipts(self):
        tab,digest = analytical()
        data = json.loads((BASE/"wsp_grid.json").read_bytes())
        self.assertEqual((data["regimes"],data["exact_rows"]),(tab,digest))
        self.assertEqual(data["original_calls"],dict(one=336,two=336))
        self.assertLess(max(data["peak"],data["max_tie_residual"]),1e-10)
        saved = json.loads((BASE/"wsp_check.json").read_bytes())
        self.assertEqual(saved["source_sha256"],PIN)
        self.assertEqual(len(saved["fit_calls"]),20)
        self.assertEqual(saved["conflicting_representation"]["lost"],4)
        self.assertEqual(saved["conflicting_representation"]["recovered"],4)


if __name__=="__main__":
    if len(sys.argv)==3:
        print(verify(*(Path(p).read_bytes() for p in sys.argv[1:])))
    else:
        unittest.main()
