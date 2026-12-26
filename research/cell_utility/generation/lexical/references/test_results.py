"""Checks use only aggregate counts from the paired reports."""
import json
from pathlib import Path
import unittest


class Published(unittest.TestCase):
    def test_paired_summaries(self):
        here = Path(__file__).resolve().parent
        current = json.loads((here/"results.json").read_text())
        prior = json.loads((here.parent/"parallel/results.json").read_text())
        lock = json.loads((here/"lock.json").read_text())
        self.assertEqual(lock["outcomes"]["history_ridge"]["failed"],78)
        self.assertEqual(lock["outcomes"]["history_ridge"]["after_lookup"],61)
        self.assertEqual(len(current["panels"]),4)
        for k,panel in current["panels"].items():
            pop = panel["population"]
            self.assertEqual(pop["tasks"],38)
            self.assertEqual(pop["trials"],152)
            if k.startswith("default"):
                reference = prior["panels"][k.split("_")[1]]["metrics"]["single"]
                rebuilt = panel["models"]["history_ridge"]
                self.assertAlmostEqual(reference["macro"],rebuilt["macro"])
                self.assertEqual(reference["steps"],rebuilt["correct"])
                self.assertEqual(reference["trials"],rebuilt["trials"])
            for item in panel["models"].values():
                self.assertAlmostEqual(item["correct"],item["after_user"]+item["after_tool"])
                self.assertLessEqual(item["correct"]-item["calls"],pop["steps"]-pop["calls"])
                self.assertLessEqual(item["detail_joint"],item["detail_method"])
                self.assertLessEqual(item["detail_joint"],item["detail_position_given_method"])
                self.assertLessEqual(item["detail_joint"],pop["supported_details"])
                self.assertEqual(item["trials"]+item["errors"]["failed"],152)
                self.assertEqual(item["trials"]-item["with_details"],
                                 item["errors"]["additional_failures_from_pointer"])
                self.assertEqual(sum(item["errors"]["first_error_by_step"]),item["errors"]["failed"])
                self.assertGreaterEqual(item["with_details"],4*item["tasks_with_details"])
                self.assertGreaterEqual(item["trials"],4*item["tasks"])
                self.assertGreaterEqual(item["trials"],item["any_trial"])
            for key in ("old","history","shape","length","full"):
                upper = panel["ceilings"][key]
                self.assertLessEqual(panel["models"][key]["macro"],upper["task_accuracy"]+1.e-10)
                self.assertLessEqual(panel["models"][key]["trials"],upper["feasible_trials"])
        self.assertEqual(len(current["tests"]),12)
        for test in current["tests"]:
            self.assertTrue(test["source"].startswith("workflow_"))
            metrics = current["panels"][test["source"]]["models"]
            name = test["metric"]
            if name=="actions":
                difference = metrics["full"]["macro"]-metrics[test["reference"]]["macro"]
            else:
                difference = (metrics["full"][name]-metrics[test["reference"]][name])/152
            self.assertAlmostEqual(test["change"],difference)
            self.assertEqual(test["passed"],test["interval"][0]>0.)
            self.assertEqual(test["wins"]+test["ties"]+test["losses"],38)
        self.assertEqual(current["passed"],all(t["passed"] for t in current["tests"]
                                                if t["metric"]=="trials"))


if __name__=="__main__":
    unittest.main()
