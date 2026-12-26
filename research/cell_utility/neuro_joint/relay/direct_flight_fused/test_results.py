import json
import unittest
from .report import read
from .run import RANK, lock, RUNS, prefixes, faults, digest


class FusedResults(unittest.TestCase):
    def test_frozen(self):
        result = read("results")
        self.assertEqual(result["source"], lock())
        previous = json.loads((RANK/"results.json").read_bytes())
        self.assertEqual(result["previous"], digest(previous))
        self.assertEqual(result["prefixes"], prefixes())
        self.assertEqual(result["interrupted"], faults())
        for name, old in previous["ledger"].items():
            self.assertEqual(result["ledger"]["explicit_"+name], old)
            new = result["ledger"]["combined_"+name]
            for key in ("common", "confirmed", "tables"):
                self.assertEqual(new[key], old[key])
            self.assertEqual(old["total"]-new["total"], 7*(4*576-2))
            self.assertEqual(new["links"], [[u-2*576, d-2*575] for u, d in old["links"]])
            self.assertEqual([new["up"], new["down"]], list(map(sum, zip(*new["links"], strict=True))))
            self.assertEqual(new["total"], new["up"]+new["down"]+3080)

    def test_clocks(self):
        labels = {kind+"_"+k for kind in ("explicit", "combined") for k in RUNS}
        for i, name in enumerate(("time", "time_repeat")):
            times = read(name)
            self.assertEqual(times["reverse"], i)
            self.assertEqual(set(times["runs"]), labels)
            for run in times["runs"].values():
                self.assertEqual(len(run["rounds"]), 8)
                self.assertEqual(run["cpu_data"], sum(v[1] for v in run["endpoint_data"]))
                launch = run["launch"]
                totals = [launch[k][0] for k in ("socketpairs", "forked", "closed", "through_reporting")]
                self.assertEqual(totals, sorted(totals))
                for row in run["rounds"]:
                    self.assertEqual(row, sorted(row))
