"""Check aggregate consistency against frozen withdrawal paths and native sources."""
from hashlib import sha256
import json
import unittest

from . import rpc, study, ticks


class TrialTest(unittest.TestCase):
    def test_record(self):
        path=study.HERE/"results.json"
        if not path.is_file():
            self.skipTest("measured results absent")
        output=json.loads(path.read_bytes())
        old=json.loads((study.HERE/"../order_windows/results.json").read_bytes())
        self.assertEqual(output["rust"],old["rust"])
        self.assertEqual(set(output["sources"]),set(study.FILES))
        for file,expected in output["sources"].items():
            self.assertEqual(sha256((study.HERE/file).read_bytes()).hexdigest(),expected)
        self.assertEqual(set(output["scenarios"]),{"hash0","retail_first"})
        records=[]
        for label,series in output["scenarios"].items():
            self.assertEqual(series["committed"],6)
            self.assertEqual([r["tasks"] for r in series["records"]],[74,73,66,65,58,57])
            records.extend(series["records"])
            for prior,record in zip(old["withdrawals"][label]["records"],series["records"],strict=True):
                self.assertTrue(record["same_training_channels"])
                self.assertLess(record["max_error"],1e-7)
                self.assertAlmostEqual(record["objective"],prior["objective"],places=6)
                self.assertEqual(record["rows"],prior["rows"])
                self.assertEqual(record["edges_changed"],prior["new_edges"])
                accounting=record["counts"]
                self.assertEqual(set(accounting),set(ticks.FIELDS))
                self.assertLessEqual(accounting["triggers"],accounting["changed"])
                self.assertLessEqual(accounting["changed"],accounting["full"])
                self.assertEqual(accounting["triggers"],accounting["dirty_end"]+accounting["synchronized"])
                self.assertEqual(accounting["full"]+accounting["inspected"]-accounting["triggers"],
                                 record["rows"] if record["edges_changed"] else 0)
                if not record["edges_changed"]:
                    self.assertEqual(record["wrong_rows"],0)
                wire=record["transport"]
                self.assertEqual(wire["send"],rpc.ASK.size+rpc.DIGEST+4*(record["tasks"]+record["episodes"])
                                 +9*record["rows"])
                self.assertEqual(wire["reply"],rpc.ANSWER.size+3*rpc.DIGEST+8*385)
                self.assertEqual(wire["old_send"]*2+wire["old_reply"],prior["bytes"])
                for tag,action in record["actions"].items():
                    self.assertEqual(action["tested"],dict(gpt=7785,o4=8070)[tag])
                    self.assertEqual(action["patch_flips"]+action["cold_flips"],0)
        for key,value in output["transport"].items():
            self.assertEqual(value,sum(r["transport"][key] for r in records))
        for method,stats in output["timing"].items():
            for key,value in stats.items():
                self.assertEqual(value,sum(r["cost"][method][key] for r in records))
