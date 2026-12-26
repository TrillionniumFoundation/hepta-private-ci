"""Fault injection and authority checks against the pinned public E6 archive."""
import unittest
from copy import deepcopy
import numpy as np
if __package__:
    from . import repair, replay
else:
    import repair, replay


class ReconstructionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        replay.load(replay.HERE.parent/"neuron_evidence")
        cls.archive=replay.g.E6
        cls.parent=replay.g.codec.decode(cls.archive)
        cls.cases,_=repair.inject(cls.parent,replay.g.context)

    def diagnose(self,x,anchor=True):
        return repair.diagnose(x,replay.g.context,replay.g.codec,
                               self.archive if anchor is True else anchor)

    def test_restore_and_no_mutation(self):
        for label in ("raw_only","stale_gain","absorbing","generator_only","physical_only","stale_reset"):
            x=self.cases[label]
            old=deepcopy(x)
            report,fixed=self.diagnose(x)
            self.assertEqual(report["status"],"rebuilt")
            self.assertEqual(x,old)
            self.assertFalse(any(repair.differences(fixed,self.parent).values()))
            self.assertEqual(repair.outside(fixed),repair.outside(self.parent))
            if label=="absorbing":
                self.assertEqual(report["table_pattern"],"absorbing_first_hit")

    def test_ambiguous_without_authority(self):
        for name in ("raw_only","stale_gain","scale_alias","coherent_revision"):
            report,fixed=self.diagnose(self.cases[name],None)
            self.assertIsNone(fixed)
            self.assertEqual(report["status"],"quarantine_no_authority")
        self.assertEqual(self.diagnose(self.cases["raw_only"],b"bad")[0]["status"],
                         "reject_bad_authority")

    def test_scale_alias_and_coherent_revision(self):
        for label in ("scale_alias","coherent_revision"):
            report,fixed=self.diagnose(self.cases[label])
            self.assertEqual(report["status"],"reject_coherent_revision")
            self.assertIsNone(fixed)
            if label=="scale_alias":
                self.assertTrue(report["against_pin"]["raw"])
                self.assertFalse(report["against_pin"]["generators"])
                self.assertFalse(report["against_pin"]["tables"])

    def test_other_fields_or_bad_schema(self):
        self.assertEqual(self.diagnose(self.cases["wrong_tag"])[0]["status"],"reject_other_fields")
        wrong=deepcopy(self.parent)
        wrong["network"]["b2"][0]+=.125
        self.assertEqual(self.diagnose(wrong)[0]["status"],"reject_other_fields")
        bad=deepcopy(self.parent)
        bad["core"]["tables"][0]["dt"]=.75
        self.assertEqual(self.diagnose(bad)[0]["status"],"reject_schema")
        bad=deepcopy(self.parent)
        bad["core"]["raw"][0]=np.nan
        self.assertEqual(self.diagnose(bad)[0]["status"],"reject_schema")


if __name__=="__main__":
    unittest.main()
