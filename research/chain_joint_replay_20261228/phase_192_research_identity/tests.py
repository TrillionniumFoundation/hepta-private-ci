"""Positive checks and bookkeeping regression fixtures. No imported repository code."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import (HERE, PIN, ROOT, AUD, MAN, UP, I, S, B, J, T, read,
                    require, encode, digest, verify, execution, experimental, inventory, c1, latest)


class Check(unittest.TestCase):
    def setUp(self):
        self.raw = (HERE / "projection.json").read_bytes()
        self.v = read(self.raw)

    def test_actual(self):
        self.assertEqual(digest(self.raw), PIN)
        self.assertEqual(encode(verify(self.v)), (HERE / "verified.json").read_bytes())

    def test_delta(self):
        self.v["delta"]["files"].pop()
        self.assertRaisesRegex(ValueError,"38 changed",latest,self.v)

    def test_ci(self):
        self.v["ci"]["192"]["workflows"]["blocking-ci"] = ["completed","success"]
        self.assertRaisesRegex(ValueError,"workflow",latest,self.v)

    def test_overlap(self):
        self.v["local_delta"][I+MAN]["bytes"] += 1
        self.assertRaisesRegex(ValueError,"repeat fetch",inventory,self.v)

    def test_sidecar(self):
        self.v["transport"][T+"sampling_qualification.png"]["bytes"] += 1
        self.assertRaisesRegex(ValueError,"decoded",inventory,self.v)

    def test_missing_empty(self):
        self.v["experiments"][S]["files"].pop("qualification_stderr.log")
        self.assertRaisesRegex(ValueError,"child inputs",inventory,self.v)

    def test_deps(self):
        self.v["copies178"][UP+"model.py"]["sha256"] = "0"*64
        self.assertRaisesRegex(ValueError,"pin mismatch",inventory,self.v)

    def test_prior(self):
        self.v["execution"]["prior"]["files"][J] = {}
        self.assertRaisesRegex(ValueError,"prior coverage",inventory,self.v)

    def test_gate_rc(self):
        self.v["c1"]["gates"]["tests2"]["rc"] = 0
        self.assertRaisesRegex(ValueError,"gate exits",c1,self.v)

    def test_no_retest(self):
        self.v["c1"]["accounting"]["tests_rerun_after_fix_and_fmt"] = True
        self.assertRaisesRegex(ValueError,"gate accounting",c1,self.v)

    def test_published_files(self):
        self.v["c1"]["files"]["codex-rs/hepta-agentd/src/research_joint_portfolio.rs"]["changed_by_fix_or_fmt"]=False
        self.assertRaisesRegex(ValueError,"before/after",c1,self.v)

    def test_shared(self):
        self.v["execution"]["distinct_requests"] += 1
        self.assertRaisesRegex(ValueError,"distinct collected",execution,self.v)

    def test_zip_link(self):
        self.v["execution"]["links"][S]["bundles"]["sampled_root_results.zip"]["bytes"]+=1
        self.assertRaisesRegex(ValueError,"receipt cross-check",execution,self.v)

    def test_e2(self):
        self.v["execution"]["e2"][0]["same_request"] = False
        self.assertRaisesRegex(ValueError,"E2 provenance",execution,self.v)

    def test_r3(self):
        self.v["qualification"]["R3"]["difference_groups"]["adaptive_outside"] = 0
        self.assertRaisesRegex(ValueError,"R3 numeric",experimental,self.v)

    def test_length(self):
        self.v["qualification"]["sampling"]["long_horizon"]["horizon"] = 128
        self.assertRaisesRegex(ValueError,"requests",experimental,self.v)

    def test_service(self):
        self.v["qualification"]["clock"]["runs"][0]["update_count"] = 26
        self.assertRaisesRegex(ValueError,"finite training",experimental,self.v)

    def test_e64(self):
        self.v["e64"]["original_private_bank_recovered"] = True
        self.assertRaisesRegex(ValueError,"historical reference",experimental,self.v)


if __name__ == "__main__":
    unittest.main()
