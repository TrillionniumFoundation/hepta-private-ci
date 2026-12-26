"""Reconstruct the registered telecom tests directly from their summaries."""
import json
from pathlib import Path
import unittest


class Summary(unittest.TestCase):
    def test_weights_and_scores(self):
        folder = Path(__file__).resolve().parent
        trained = json.loads((folder/"lock.json").read_text())
        held = json.loads((folder/"results.json").read_text())
        self.assertEqual(len(trained["runs"]),3)
        for run in trained["runs"]:
            w = run["weights"]
            self.assertEqual(sum(w["blocks"]),trained["calibration_blocks"])
            self.assertEqual(sum(w["actions"]),sum(x["actions"] for x in trained["calibration"].values()))
            self.assertTrue(all(0<=x<=1 for x in (w["text"],w["action"],*w["text_groups"],
                                                 *w["action_groups"])))
        self.assertEqual(set(held["panels"]),{"o4","mini"})
        for panel in held["panels"].values():
            meta = panel["sample"]
            self.assertEqual(meta["trials"],4*meta["tasks"])
            self.assertEqual(meta["trials"],152)
            self.assertEqual(meta["first"],meta["trials"])
            self.assertEqual(meta["after_user"]+meta["after_tool"],meta["actions"])
            for kind in ("action","text"):
                for key,item in panel["metrics"][kind].items():
                    mean = sum(s[kind][key] for s in panel["seeds"])/3
                    self.assertAlmostEqual(mean,item["macro"])
                    if kind=="action":
                        self.assertAlmostEqual(item["hits"],item["after_user_hits"]+item["after_tool_hits"])
                        self.assertGreaterEqual(item["all_actions"],4*item["all_four"])
                        self.assertGreaterEqual(item["all_actions"],item.get("all_joint",0))
                        self.assertGreaterEqual(item["first_hits"],item.get("first_joint",0))
                    else:
                        s = item["slices"]
                        self.assertEqual(s["opening"]["blocks"],meta["replies"])
                        self.assertEqual(s["terminal"]["blocks"],meta["replies"])
                        groups = [s[k] for k in ("absent","rare","frequent")]
                        self.assertEqual(sum(z["symbols"] for z in groups),meta["symbols"])
                        self.assertAlmostEqual(sum(z["symbols"]*z["bits"] for z in groups)/
                                               meta["symbols"],item["micro"])
        self.assertEqual(len(held["tests"]),16)
        for row in held["tests"]:
            m = row["metric"]
            metrics = held["panels"][row["source"]]["metrics"][m]
            gain = metrics[row["method"]]["macro"]-metrics[row["baseline"]]["macro"]
            self.assertAlmostEqual(row["improvement"],gain if m=="action" else -gain)
            self.assertEqual(row["passed"],row["interval"][0]>0.)
            self.assertEqual(row["wins"]+row["losses"]+row["ties"],38)


if __name__=="__main__":
    unittest.main()
