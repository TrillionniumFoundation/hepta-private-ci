from unittest import TestCase
import json
from .run import HERE,lock
from .bench import PASSES,ROUNDS,ARMS


class Test(TestCase):
    def test_compilation(self):
        result = json.loads((HERE/"results.json").read_bytes())
        selection = json.loads((HERE.parent/"direct_cancel_wealth18/selection.json").read_bytes())
        self.assertEqual(result["source"],lock())
        self.assertEqual(selection["choice"]["commitment"],result["choice"])
        self.assertEqual(result["passes"],PASSES)
        self.assertEqual(result["rounds"],ROUNDS)
        for label,report in result["audit"].items():
            self.assertEqual(report["events"],4052)
            self.assertEqual(report["calls"],4052*(2 if label=="pair" else 1))
        self.assertEqual(len({v["commitment"] for v in result["audit"].values()}),3)
