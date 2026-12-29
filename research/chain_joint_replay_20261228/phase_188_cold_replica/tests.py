"""Read and cross-check archived observations. No shard generation or recovery."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import verify as v


class TranscriptTests(unittest.TestCase):
    def setUp(self):
        self.d,self.jobs=v.files()
        self.meta=v.metadata(self.d)
        self.account,self.entries=v.ledger(self.d,self.meta)

    def test_signed_off_projection(self):
        result=v.verify()
        self.assertEqual(v.dump(result),(v.HERE/"verified.json").read_bytes())
        self.assertFalse(result["scope"]["wan_campaign"])
        self.assertFalse(result["scope"]["production"])

    def test_lengths(self):
        self.assertEqual(self.meta["data_per_index"],32772)
        self.assertEqual(self.meta["header_per_index"],12*81)
        self.assertEqual(self.meta["zero_padding"],12)
        self.assertEqual(self.account["reads_total"],4454208)
        self.assertEqual(self.account["conditional_incoming_total"],2227104)

    def test_all_masks_and_empty_is_not_free(self):
        self.assertEqual(self.account["orders_needing_sort"],5)
        expected={2:[202464,269952,269952,None,269952,None,None,None],
                  4:[0,134976,134976,269952,134976,269952,269952,None]}
        for k,totals in expected.items():
            actual=[c["total_incoming"]for c in self.account["cases"]if c["k"]==k]
            self.assertEqual(actual,totals)

    def test_missing_colab_output(self):
        self.jobs["s187receipt"]["output"]=self.jobs["s187receipt"]["output"].split("state collect")[0]
        self.assertRaisesRegex(ValueError,"download receipt",v.cloud_receipt,self.d,self.jobs)

    def test_source_identity(self):
        self.d["rs187/vector.json"]+="\n"
        self.assertRaisesRegex(ValueError,"Git object",v.anchors,self.d)

    def test_same_git_parent(self):
        self.d["rs188/formatted.rs"]=self.d["rs187/formatted.rs"]
        self.assertRaisesRegex(ValueError,"sorted decoder input",v.candidate,self.d,188)

    def test_inner_failed_even_when_wrapper_passed(self):
        entry=v.terminal(self.d,self.jobs,187)
        self.assertEqual([entry["outer_exit"],entry["terminal"],entry["passed"]],[0,101,2])
        job=self.jobs["s187native"]
        job["output"]=job["output"].replace("terminal 101","terminal 0")
        self.assertRaisesRegex(ValueError,"observed native terminal",v.terminal,self.d,self.jobs,187)

    def test_wires_in_acquisition_order(self):
        obj=json.loads(self.d["rs187/colab.json"])
        entry=obj["entries"][2]
        entry["indices"].sort()
        self.d["rs187/colab.json"]=json.dumps(obj)
        self.assertRaisesRegex(ValueError,"transfer order",v.ledger,self.d,self.meta)

    def test_all_scenarios_required(self):
        obj=json.loads(self.d["rs187/colab.json"])
        obj["entries"].pop()
        self.d["rs187/colab.json"]=json.dumps(obj)
        self.assertRaisesRegex(ValueError,"insufficient roster",v.ledger,self.d,self.meta)

    def test_payload_vs_remote(self):
        obj=json.loads(self.d["rs187/colab.json"])
        obj["entries"][0]["remote_bytes"]=self.meta["payload"]
        self.d["rs187/colab.json"]=json.dumps(obj)
        self.assertRaisesRegex(ValueError,"accounting per target",v.ledger,self.d,self.meta)

    def test_raw_native_output_pin(self):
        self.d["rs188/first-test-0.log"]+="\n"
        self.assertRaisesRegex(ValueError,"raw closure",v.terminal,self.d,self.jobs,188)

    def test_cloud_native_binding(self):
        self.entries[0],self.entries[1]=self.entries[1],self.entries[0]
        self.assertRaisesRegex(ValueError,"first terminal",v.correspondence,self.d,self.jobs,self.entries)


if __name__=="__main__":
    unittest.main()
