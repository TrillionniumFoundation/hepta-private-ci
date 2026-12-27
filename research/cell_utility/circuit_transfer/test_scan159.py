from fractions import Fraction as F
import copy
import json
import os
from pathlib import Path
import unittest
import review159 as r

OUTPUT = json.loads((r.HERE/"review159.json").read_bytes())


class Main(unittest.TestCase):
    def test_actor_mixture(self):
        self.assertEqual(OUTPUT["qualified"],0)
        self.assertEqual(OUTPUT["native"],15390)
        self.assertEqual(len(OUTPUT["empirical"]),4)
        for law,z in OUTPUT["panel"].items():
            delta = F(z["loss_per_nonparent"])
            self.assertTrue(all(F(x["mean_upper"])<=-delta<0 for x in z["arms"].values()))
            g = OUTPUT["exposure"][law]
            u,v = F(g["iid_lower"]),F(g["ood_lower"])
            self.assertEqual(F(g["fraction"][0]),u/(u-v))
            k = g["min_iid_per_ood"]
            self.assertEqual(k,{"learned":23,"independent":19}[law])
            self.assertTrue((k-1)*u+v<=0<k*u+v)

    @unittest.skipUnless(os.getenv("AUDIT_STEPS"),"archived Git objects")
    def test_raw(self):
        root = Path(os.environ["AUDIT_STEPS"])
        self.assertEqual(r.run(root),OUTPUT)
        data = r.material(root,"159")
        old = r.material(root,"155")
        for path,parts,x in (
            ("observed/EMPIRICAL_POOLED_ENCLOSURES.json",["rows",7,"mean",0],"0"),
            ("observed/PAIRED_STATISTICS.json",["summaries",11,"independent_observations"],1024),
            ("model_fosd/STATISTICS_QUALIFICATION.json",["real_holdout_reads"],1),
            ("observed/GATED_DIRECT.json",["target_tick"],3),
            ("audit/CLOCK_RUN_PUBLIC_RECEIPT.json",["counts","native_clock_gate_returns"],15389),
        ):
            m = copy.deepcopy(data)
            v = m[path]
            for k in parts[:-1]:
                v = v[k]
            v[parts[-1]] = x
            with self.subTest(path=path), self.assertRaises(ValueError):
                r.recompute(m,old)


if __name__=="__main__":
    unittest.main()
