"""Independent aggregate identities. Does not need the SDK or either worker."""
import json
from pathlib import Path
import unittest


class Published(unittest.TestCase):
    def test_recompute(self):
        data = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertFalse(data["synthetic"])
        self.assertEqual(data["sdk"], "0.28.0")
        workflow = data["lifecycle"]
        self.assertEqual(workflow["actions"], ["S", "D", "D", "S", "D"])
        self.assertEqual(workflow["reads"], [2, 1, 2, 1])
        self.assertEqual((workflow["duplicate_added"], workflow["restart_inferences"],
                          workflow["restart_hits"]), (0, 0, 3))
        self.assertTrue(workflow["old_files_retained"] and workflow["retained_checkpoint_equal"])
        hits_s = hits_d = both = neither = local_wire = 0
        for key in ("side0", "side1"):
            side = data[key]
            t = side["teacher"]
            native = t["native"]
            n = t["tasks"]
            self.assertEqual((n, t["one"], t["calls"]), (16, t["votes"]["S"], n+t["votes"]["D"]))
            self.assertEqual((native["teacher_processes"], native["rust_processes"],
                              native["inferred"], native["hits"]), (n, n+2, 2*n+1, (n+1)**2))
            self.assertEqual(sum(t["durable"].values()), 50980)
            control = side["controls"]
            self.assertEqual(set(control), {"cell", "majority", "S", "D", "cold"})
            decision = "S" if 2*t["one"] >= n else "D"
            self.assertEqual(decision, "D")
            for method, row in control.items():
                self.assertEqual(row["tasks"], 264)
                self.assertEqual(row["found"], control["S"]["found"])
                self.assertEqual(row["action"], {"cell": decision, "majority": decision,
                                                "cold": "S"}.get(method, method))
                self.assertEqual(row["one"], control[row["action"]]["one"])
                effect = side["cell_effect"][method]
                self.assertEqual(sum(effect.values()), 264)
                self.assertEqual(row["calls"]-control["cell"]["calls"],
                                 effect["saved"]-effect["extra"])
            for row in [t, *control.values()]:
                h, s = row["wire"]["host"], row["wire"]["service"]
                self.assertEqual(h["requests"], s["requests"])
                self.assertEqual(row["calls"], h["requests"])
                self.assertEqual(row["calls"], 2*row["tasks"]-row["one"])
                self.assertEqual(h["search_sent"]+h["search_received"], 105*row["calls"])
                self.assertEqual(h["search_sent"]+h["activate_sent"]+h["close_sent"], s["received"])
                self.assertEqual(h["search_received"]+h["activate_received"], s["sent"])
            hits_s += control["S"]["one"]
            hits_d += control["D"]["one"]
            shared = control["D"]["one"]+control["S"]["one"]-control["D"]["found"]
            self.assertEqual(control["D"]["one"]-shared, side["cell_effect"]["S"]["saved"])
            self.assertEqual(control["S"]["one"]-shared, side["cell_effect"]["S"]["extra"])
            both += shared
            neither += 264-control["D"]["found"]
            local_wire += sum(native[k] for k in native if k.startswith(("to_", "from_")))
        self.assertEqual((hits_s, hits_d, both, neither, local_wire), (159, 152, 39, 256, 15864))
        self.assertEqual(528-2*hits_s+both-neither, hits_d-hits_s)


if __name__ == "__main__":
    unittest.main()
