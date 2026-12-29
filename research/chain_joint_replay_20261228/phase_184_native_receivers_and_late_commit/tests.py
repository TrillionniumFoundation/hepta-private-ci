"""Local consistency checks on copies of the recorded data. No Rust execution."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import verify as v


class Replay(unittest.TestCase):
    def setUp(self):
        self.d,self.j=v.inputs()

    def test_record(self):
        report=v.verify()
        self.assertEqual(v.dump(report),(v.HERE/"verified.json").read_bytes())
        self.assertEqual(report["distinct_selected_across_two_trees"],19)
        self.assertEqual(report["late"]["passed_summaries"],15)
        self.assertEqual(report["grid"]["observed"]["confirmed"],272)
        self.assertIsNone(report["remote_ci_approval"])
        self.assertIsNone(report["command_wrapper_exits"]["s182review"])

    def test_missing_review_cannot_be_reclassified(self):
        self.j["s182review"].update(state="succeeded",exit=0)
        self.assertRaisesRegex(ValueError,"unobserved",v.sources,self.d,self.j)

    def test_parent_link_required(self):
        key="late184-published.json"
        data=json.loads(self.d[key])
        data["parent"]=v.HEADS[0][0]
        self.d[key]=json.dumps(data)
        self.assertRaisesRegex(ValueError,"lineage",v.sources,self.d,self.j)

    def test_two_ordered_inclusions(self):
        rows=json.loads(v.decode(self.d["grid182/raw182.zb64"]))
        rows[0]["views"][2]["batch"]["observations"].reverse()
        self.assertRaisesRegex(ValueError,"inclusion",v.grid_observations,rows)

    def test_business_readback(self):
        rows=json.loads(v.decode(self.d["grid182/raw182.zb64"]))
        rows[0]["views"][2]["balances"].reverse()
        self.assertRaisesRegex(ValueError,"business",v.grid_observations,rows)

    def test_comparison_is_not_aggregate_only(self):
        old=v.decode(self.d["grid182/old.zb64"])
        rows=json.loads(v.decode(self.d["grid182/raw182.zb64"]))
        rows[0]["extra"]=True
        self.assertRaisesRegex(ValueError,"non-clock",v.compare,old,json.dumps(rows,sort_keys=True).encode())

    def test_clock_tied_to_batch(self):
        rows=json.loads(v.decode(self.d["grid182/raw182.zb64"]))
        rows[-1]["views"][-1]["batch"]["observations"][0]["observed_now"]+=1
        self.assertRaisesRegex(ValueError,"batch clock",v.grid_observations,rows)

    def test_full_matrix(self):
        cases=json.loads(self.d["late184/result.json"])["cases"]
        self.assertRaisesRegex(ValueError,"post-commit",v.late_cases,cases[:-1])
        cases[0][3]=cases[1][3]
        self.assertRaisesRegex(ValueError,"post-commit",v.late_cases,cases)

    def test_inner_return_required(self):
        s=self.j["s184late"]
        s["output"]=s["output"].replace("run first-test-11 0 ","run first-test-11 1 ")
        self.assertRaisesRegex(ValueError,"outer stdout",v.late,self.d,self.j)

    def test_lint_exit_required(self):
        s=self.j["s182grid"]
        s["output"]=s["output"].replace("lint 0 ","lint 101 ")
        self.assertRaisesRegex(ValueError,"command statuses",v.grid,self.d,self.j)

    def test_merged_result_is_not_one_pass(self):
        s=self.j["s182grid"]
        s["output"]=s["output"].replace("6 passed;","1 passed;")
        self.assertRaisesRegex(ValueError,"one then six",v.grid,self.d,self.j)


if __name__=="__main__":
    unittest.main()
