from unittest import TestCase
from .run import HERE,lock
import json


class Test(TestCase):
    def test_replay(self):
        data = json.loads((HERE/"results.json").read_bytes())
        prior = json.loads((HERE.parent/"direct_cancel_delta/selection.json").read_bytes())
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["choice"],prior["choice"])
        counts = data["choice"]["kernels"]
        for k in ("single","batch"):
            self.assertEqual(data["audit"][k]["calls"],counts[k])
            self.assertEqual(data["audit"][k]["events"],counts[k+"_events"])
        for k in ("binding","driver","c_source","source","flags"):
            self.assertEqual(data["native"][k],prior["native"][k])
