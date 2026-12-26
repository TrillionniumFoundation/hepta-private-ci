from pathlib import Path
import json
from unittest import TestCase
from .milestone19 import HEAD,PREV,audit


class Joint(TestCase):
    def test_identity(self):
        report = json.loads(Path(__file__).with_name("milestone19.json").read_bytes())
        self.assertEqual((report["main"],report["previous"]),(HEAD,PREV))
        self.assertEqual(report["verified"]+1,report["delta_paths"])
        row = report["joint"]
        self.assertAlmostEqual(row["joint"]-row["prior"],row["change"]["J"])
        self.assertAlmostEqual(row["change"]["J"],row["fixed_lower"]+row["optimized_threshold_gain"])
        t = report["targets"]
        self.assertEqual(t["maximum_preserved_terminal_order"]+sum(t["disagreements"]),377)
        self.assertEqual(sum(t["disagreements"]),23)

    def test_exact(self):
        a = dict(mean=0,calls=1,risk=1,eta=1,hinge=0,tail_mass_strict=0,tail_mass_weak=1,J="-13/50")
        b = dict(a,mean=1,J="37/50")
        d = dict(abstract_world_indexed_policy_only=True,production_eligible=False,
                 parameter_realizability_verified=False,baseline=a,composite=b,fixed_eta=1,J_lower=1,
                 vector_change=dict(mean=1,hinge=0,calls=0),actual_changes=dict(mean=1,calls=0,risk=0,J=1))
        self.assertEqual(audit(d)["fixed_lower"],1)
        for key,value in (("J_lower","99999999999999999/100000000000000000"),
                          ("composite",dict(b,tail_mass_strict="1/10")),("parameter_realizability_verified",True)):
            with self.assertRaises(ValueError):
                audit(dict(d,**{key:value}))
