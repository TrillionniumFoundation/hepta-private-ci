import json
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formula_lab import TABLE_HASH, _price, catalog_formula, run_formula


class FormulaTests(unittest.TestCase):
    def test_constant_and_reflecting_sign(self):
        r=run_formula({},1)
        self.assertTrue(r["matches"])
        self.assertLess(r["solver"]["relative_disagreement"],1e-10)
        self.assertAlmostEqual(r["samples"][-1]["integral"],.5,places=11)
        self.assertEqual(r["candidate"]["bc_reflecting"],0.)
        self.assertEqual(r["arrays"]["grid_length"],193)
        self.assertEqual(r["arrays"]["price_table_sha256"],TABLE_HASH)
        json.dumps(r,allow_nan=False)

    def test_constant_drift_against_closed_solution(self):
        p={"D":"0.5","b":"1","T":"0.5*(exp(2)-exp(2*(1-x)))-x"}
        r=run_formula(p)
        self.assertTrue(r["matches"],r)
        self.assertLess(r["candidate"]["ode_max"],1e-13)
        self.assertGreater(r["control"]["relative_rmse"],.3)
        fine=run_formula({**p,"n":192})
        self.assertLess(fine["solver"]["relative_disagreement"],r["solver"]["relative_disagreement"]*.30)

    def test_variable_diffusion_without_drift(self):
        r=run_formula({"D":"1+x","b":"0","T":"x*(1+log(2))-(1+x)*log(1+x)"},11)
        self.assertTrue(r["matches"],r)
        self.assertLess(r["candidate"]["relative_rmse"],1e-4)
        self.assertLess(r["candidate"]["ode_max"],1e-13)
        self.assertGreater(r["control_minus_candidate_rmse"],.03)

    def test_native_value_calibration_and_jets(self):
        self.assertAlmostEqual(_price("L",(0,1.,0.))[0],1.,places=13)
        self.assertAlmostEqual(_price("E",(1,1.,0.))[0],1.,places=13)
        for name in ["E","L"]:
            x=.3417;h=2e-5
            fn=lambda q:_price(name,(q,1.,0.))
            now=fn(x)
            self.assertAlmostEqual(now[1],(fn(x+h)[0]-fn(x-h)[0])/(2*h),places=6)
            self.assertAlmostEqual(now[2],(fn(x+h)[1]-fn(x-h)[1])/(2*h),places=6)
        r=run_formula(catalog_formula()["examples"][1])
        self.assertTrue(r["matches"])
        self.assertLess(r["solver"]["relative_disagreement"],2e-5)

    def test_distinct_failed_hypotheses(self):
        bad=run_formula({"T":"x"})
        self.assertTrue(bad["ok"])
        self.assertFalse(bad["matches"])
        self.assertEqual(bad["candidate"]["bc_reflecting"],1.)
        shifted=run_formula({"T":"x-x**2/2+0.05"})
        self.assertEqual(shifted["candidate"]["ode_rms"],0.)
        self.assertFalse(shifted["matches"])
        wavy=run_formula({"T":"x-x**2/2+0.001*(1-cos(384*pi*x))","n":96})
        self.assertLess(wavy["candidate"]["relative_rmse"],1e-8)
        self.assertGreater(wavy["candidate"]["ode_max"],100)
        self.assertFalse(wavy["matches"])

    def test_disallowed_syntax_and_domains(self):
        for s in ["x.real","x[0]","open('unused')","unknown(x)","lambda x: 0","x**x",
                  "x**1000","1/0","exp(100)","sqrt(x)","log(-1)","L(3)",
                  "0.1+ "+"(1+"*22+"x"+")"*22,"1"*400]:
            with self.subTest(s=s):
                r=run_formula({"T":s})
                self.assertFalse(r["ok"],r)
                self.assertTrue(r["error"])
        for p in [{"D":"x-.5"},{"D":"0.0001","b":"100"},{"n":False},{"n":2048},
                  {"b":"x","unregistered":0}]:
            self.assertFalse(run_formula(p)["ok"],p)

    def test_deterministic_replay_and_independent_probes(self):
        params={"D":"0.8+0.1*E(x)+0.2*L(x)","b":"0.25*sin(2*pi*x)","T":"tanh(x)"}
        a=run_formula(params,71);b=run_formula(params,71);c=run_formula(params,72)
        self.assertTrue(a["ok"])
        self.assertEqual(a,b)
        self.assertEqual(a["arrays"],c["arrays"])
        self.assertNotEqual(a["samples"],c["samples"])
        self.assertFalse(a["matches"])


if __name__=="__main__":
    unittest.main()
