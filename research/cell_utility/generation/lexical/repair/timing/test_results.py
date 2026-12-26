"""Reconstruct aggregate cost, protocol lengths and paired differences."""
from pathlib import Path
import json
import unittest

from .bench import describe
from .methods import METHODS,LAYOUTS,schedule,size
from .worker import READY,TIMING


class Accounting(unittest.TestCase):
    def test_matrix(self):
        data = json.loads((Path(__file__).resolve().parent/"results.json").read_text())
        self.assertEqual(data["cold"]["ready_bytes"],2*READY.size)
        training = data["train_per_run"]
        self.assertEqual(training["calls"],5412)
        self.assertEqual(training["reads"]+training["writes"]+training["checks"],training["calls"])
        for layout in LAYOUTS:
            panel = data["layouts"][layout]
            self.assertEqual(len(panel["blocks"]),8)
            self.assertEqual(describe(panel["blocks"]),panel)
            for i,row in enumerate(panel["blocks"]):
                for method in METHODS:
                    result = row[method]
                    self.assertEqual(result["models"],2*size(method))
                    self.assertEqual(result["commands"],2)
                    self.assertEqual(result["profile"],2*TIMING.size)
                    self.assertEqual(schedule(i)[result["position"]],method)
                    self.assertEqual(result["total_wall_ns"],result["train_wall_ns"]+result["use_wall_ns"])
                    self.assertEqual(result["local_cpu_ns"],result["fit_cpu_ns"]+result["setup_explore_cpu_ns"])
                    fee = result["quality"]
                    self.assertEqual(fee["calls"],fee["reads"]+fee["writes"]+fee["checks"])
                    self.assertEqual(fee["refused"]+fee["checks"],160)
                    self.assertLessEqual(fee["passed"],fee["checks"])
                    if method!="M":
                        self.assertEqual(fee,row["E"]["quality"])
