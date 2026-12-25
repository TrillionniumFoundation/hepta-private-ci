import json
import unittest

import hybrid as h
from .. import clinc as c
from . import protocol as p, study, trainer


class StreamReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((study.HERE/"results.json").read_bytes())

    def test_sources_and_initial_exposure(self):
        for item in study.FILES:
            self.assertEqual(c.digest((study.HERE/item).read_bytes()), self.doc["sources"][item])
        header = self.doc["input"]
        self.assertGreater(header["later_rows"], 0)
        self.assertEqual(header["later_rows"]+header["fit_rows"], 6076)
        for direction in ("forward", "reverse"):
            study_data = self.doc[direction]
            self.assertEqual(study_data["summary"], study.summarize(study_data["trials"], study_data["panels"]))
            for seed in h.SEEDS:
                rows = study_data["trials"][str(seed)]["stages"]
                self.assertEqual(rows[0]["active"], header["fit_rows"])
                self.assertEqual(rows[-2]["active"], 6076)
                self.assertEqual(rows[-1]["removed"], rows[1]["admitted"])
                self.assertEqual(rows[-1]["active"]+rows[1]["admitted"], 6076)

    def test_exact_fixed_updates_and_budget(self):
        for direction in ("forward", "reverse"):
            stages = tuple(p.stages(direction == "reverse"))
            for log in self.doc[direction]["trials"].values():
                for j, observation in enumerate(log["stages"]):
                    live, new, gone = stages[j]
                    stats = observation["stats"]
                    self.assertTrue(stats["fixed"]["integer"])
                    for name in ("fixed", "linear", "frozen"):
                        self.assertEqual(stats[name]["old_rows"], 0)
                        if gone:
                            self.assertEqual(stats[name]["traffic"]["exchanges"], 0)
                    self.assertEqual(stats["fixed"]["cache"], len(live)*trainer.WIDTH[p.FIXED])
                    self.assertEqual(stats["linear"]["cache"], len(live)*trainer.WIDTH[p.GRAM])
                    self.assertEqual(stats["frozen"]["cache"], len(live)*trainer.WIDTH[p.READ])
                    self.assertEqual(stats["refresh"]["cache"], len(live)*trainer.WIDTH[p.INPUT])
                    self.assertEqual(stats["refresh"]["old_rows"], observation["active"]-observation["admitted"])
                    for name, item in stats.items():
                        if name in p.BP[:-1]:
                            self.assertEqual(item["traffic"]["exchanges"], 72 if gone else 24)
                        self.assertEqual(item["verified"], item["difference"] < 1e-7 and item["loss_error"] < 1e-9)
                    for name in ("new_bp", "mix_bp"):
                        self.assertEqual(stats[name]["old_rows"]+stats[name]["new_rows"],
                            (observation["active"]-log["stages"][0]["active"] if gone
                             else observation["admitted"])*24)

    def test_transfer_metrics(self):
        for direction in ("forward", "reverse"):
            report = self.doc[direction]
            for name, steps in report["panels"]["known"].items():
                for j in range(1, 5):
                    s = steps[j]
                    self.assertAlmostEqual(s["gain"], s["after"]-s["before"])
                    n = len(p.batches(direction == "reverse")[j])
                    old = (s["macro"]*(s["old_tasks"]+n)-s["after"]*n)/s["old_tasks"]
                    self.assertAlmostEqual(s["backward"], old-steps[j-1]["macro"])
                    self.assertLessEqual(s["negative"], s["old_tasks"])
                for tag in ("known", "novel"):
                    panel = report["panels"][tag]
                    for j, item in enumerate(panel[name]):
                        self.assertAlmostEqual(item["macro"]-panel["fresh_bp"][j]["macro"], item["delta_bp"])

    def test_traffic_and_cache_reconstruction(self):
        from ..hidden_federated import server, wire as w
        sizes = {p.GRAM: 45784, p.FIXED: 11448, p.INPUT: 40353, p.READ: 13720}
        self.assertEqual(trainer.WIDTH, sizes)
        for key in ("forward", "reverse"):
            for trial in self.doc[key]["trials"].values():
                for j, ((live, added, gone), item) in enumerate(zip(p.stages(key == "reverse"),
                                                          trial["stages"], strict=True)):
                    for method, mode in (("linear", p.GRAM), ("fixed", p.FIXED), ("frozen", p.READ)):
                        base = (4*24+len(added)*(1+sizes[mode])) if added else 0
                        if method == "frozen" and added:
                            base += 4*8*w.ROWS
                            if j == 0:
                                base += 4*24+len(added)*(1+sizes[p.INPUT])
                        traffic = item["stats"][method]["traffic"]
                        self.assertEqual(traffic["up"]+traffic["down"], base)
                    refresh = item["stats"]["refresh"]["traffic"]
                    setup = (4*24+len(added)*(1+sizes[p.INPUT])) if added else 0
                    self.assertEqual(refresh["up"]+refresh["down"],
                                     setup+4*(24+8*w.ROWS+server.PAIR*8)+len(live))
                    for method in p.BP:
                        receipt = item["stats"][method]["traffic"]
                        self.assertEqual(receipt["up"], receipt["exchanges"]*4*(12+8*w.WEIGHTS))
                        self.assertEqual((receipt["down"]-receipt["up"]) % p.SIZE.size, 0)
