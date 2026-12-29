"""Tests alter only in-memory copies of existing evidence."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import verify as v


class Evidence(unittest.TestCase):
    def setUp(self):
        self.src,self.raw = v.inputs()
        self.refs,_ = v.metadata(self.src,self.raw)
        self.ids = {k:self.refs[v.SCI+k]["sha256"] for k in ("affine_bsde.py","qualify.py")}
        self.local,self.cloud = (self.read("qualification_"+n+".json") for n in ("local","colab"))

    def read(self,name):
        return json.loads(self.raw[v.SCI+name])

    def check_cloud(self):
        return v.cloud(self.src,self.refs,self.read("CLOUD_VERIFICATION.json"),self.cloud,
                       self.read("qualification_stdout.log"),self.ids)

    def test_frozen_output(self):
        actual = v.verify()
        self.assertEqual(v.dump(actual),(HERE/"verified.json").read_bytes())
        self.assertEqual(actual["comparison"]["unequal"],25)
        self.assertEqual(actual["decision"],"HOLD")
        self.assertEqual(actual["learner_optimizer_steps_in_qualification"],0)

    def test_empty_stderr_is_real_blob(self):
        self.assertEqual(v.blob(b""),"e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")
        self.raw[v.SCI+"qualification_stderr.log"] = "\n"
        self.assertRaisesRegex(ValueError,"selected bytes",v.metadata,self.src,self.raw)

    def test_hcsn_is_separate(self):
        del self.src["records"][v.HCSN+"second_order.py"]
        self.assertRaisesRegex(ValueError,"changed path count",v.metadata,self.src,self.raw)

    def test_different_source(self):
        self.local["source_sha256"]["qualify.py"] = self.ids["affine_bsde.py"]
        self.assertRaisesRegex(ValueError,"scientific source",v.qualified,self.local,self.ids)

    def test_repeated_setting(self):
        self.local["cases"][1] = dict(self.local["cases"][0],case=1)
        self.assertRaisesRegex(ValueError,"repeated configuration",v.qualified,self.local,self.ids)

    def test_boundary(self):
        self.local["cases"][53]["theta"][3] = 0.
        self.assertRaisesRegex(ValueError,"edge order",v.qualified,self.local,self.ids)

    def test_bounds(self):
        self.cloud[v.FD][0] = 2.1e-8
        self.assertRaisesRegex(ValueError,v.FD,v.qualified,self.cloud,self.ids)

    def test_marginal_maxima(self):
        self.local["cases"][12]["finite_difference_errors_by_input"][1] = 0.
        self.assertRaisesRegex(ValueError,"marginal maxima",v.qualified,self.local,self.ids)

    def test_ablation(self):
        self.cloud["negative_ablation"]["true_gradient"] = self.cloud["negative_ablation"]["incorrect_gradient"]
        self.assertRaisesRegex(ValueError,"ablation",v.qualified,self.cloud,self.ids)

    def test_float_tolerance_not_enough(self):
        self.cloud["cases"][0]["finite_difference_errors_by_input"][0] += 1e-15
        self.assertRaisesRegex(ValueError,"exact difference list",v.differences,self.local,self.cloud,
                               self.read("LOCAL_COLAB_COMPARISON.json"))

    def test_wrong_counter_phase(self):
        self.src["counters"][v.EARLIER]["addendum"]["phase_counters"]["release"]["kernel_submit_attempts"] = 0
        self.assertRaisesRegex(ValueError,"phase correction",self.check_cloud)

    def test_failed_step_is_not_a_pass(self):
        self.src["public"]["qualification_steps"][0]["exit_code"] = 1
        self.assertRaisesRegex(ValueError,"scientific step",self.check_cloud)

    def test_archive_sizes(self):
        self.src["public"]["artifact_manifest"]["bundle_evidence.zip"]["size"] += 1
        self.assertRaisesRegex(ValueError,"archive binding",self.check_cloud)

    def test_wrong_stdout(self):
        self.cloud["elapsed_seconds"] = self.local["elapsed_seconds"]
        self.assertRaisesRegex(ValueError,"cloud stdout content",self.check_cloud)

    def test_isolated_time_is_bound(self):
        review = self.read("INDEPENDENT_REVIEW.json")
        wrong = dict(self.read("independent_review.log"),elapsed_seconds=self.local["elapsed_seconds"])
        self.assertRaisesRegex(ValueError,"isolated digest",v.independent,self.local,review,wrong,self.ids,self.refs)


if __name__=="__main__":
    unittest.main()
