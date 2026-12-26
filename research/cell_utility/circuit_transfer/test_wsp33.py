from pathlib import Path
import os
import unittest
import wsp33_review as r


class Verify(unittest.TestCase):
    def test_points(self):
        t = r.read(Path(__file__).with_name("wsp33_review.json"))
        self.assertEqual(t["toy"]["excess"],"3/4")
        self.assertEqual(t["toy"]["best"]["alias"],t["toy"]["best"]["tight"])

    @unittest.skipUnless(os.getenv("W32"),"main snapshots")
    def test_controls(self):
        w = [Path(os.environ["W"+str(n)]) for n in (32,33,30,31)]
        r.audit(*w)
        f = r.read(w[0]/"FIXTURE.json")
        for mode in range(3):
            t = r.read(w[0]/"run_once/RESULT.json")["toy"]
            if mode==0:
                t["fixed_eta_certificates"].pop(0)
            if mode==1:
                t["fixed_eta_certificates"][0]["tight_dual_u"]="0"
            if mode==2:
                t["fixed_eta_certificates"][0]["tight_M"][1]="0"
            with self.assertRaises(ValueError):
                r.verify(f,t)
