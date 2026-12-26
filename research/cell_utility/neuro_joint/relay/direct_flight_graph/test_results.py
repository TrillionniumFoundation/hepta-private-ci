import unittest

from .report import read
from .run import lock
from ..direct_flight.simulator import digest


class TestGraphResults(unittest.TestCase):
    def test_lock(self):
        train, held = read("training"), read("results")
        self.assertEqual(train["source"], lock())
        self.assertEqual(held["source"], lock())
        self.assertEqual(held["training"], digest(train))
        graph = train["graph"]
        self.assertEqual(graph["graphs"]["D"], graph["graphs"]["E"])
        tables = graph["tables"]
        for name, desc in tables.items():
            costs = graph["uploads"][desc["uploads"]]
            down = desc["broadcast"]
            for phase in (costs, down):
                self.assertEqual(phase["headers"]+phase["receipts"], 7*86)
                self.assertEqual(phase["total"], 7*86+sum(phase["payloads"]))
            self.assertEqual(costs["total"]+down["total"], desc["total"])
            self.assertEqual(desc["amortized"], desc["total"]/1152)
        self.assertEqual(tables["bitmap"]["total"], 14*(428+86))
        self.assertEqual(tables["removed"]["held_transfer"], 1152)
        self.assertEqual(tables["direct_train"]["held_transfer"], 1152)

    def test_scored(self):
        result = read("results")["report"]
        data = result["decisions"]["methods"]
        self.assertEqual(data["removed"], data["transfer"])
        self.assertEqual(data["direct_train_D"], data["removed_D"])
        self.assertEqual(data["direct_train_ridge"], data["removed_ridge"])
        self.assertEqual(result["actual"]["scans"], data["full"]["scans"])
        for key, counts in result["audit"].items():
            self.assertEqual(sum(counts[k] for k in ("direct_only", "via_only", "both", "neither")), 1152)
            for i, name in enumerate(("direct", "transfer")):
                self.assertEqual(sum(counts[k][i] for k in ("exact", "dearer", "unknown_possible")),
                                 data[name]["feasible"])
        for alt, row in result["comparisons"]["primary"].items():
            self.assertEqual(row["wins"]+row["losses"]+row["ties"], 1152)
            self.assertAlmostEqual(1152*row["delta"], data["full"]["cheap"]-data[alt]["cheap"])
