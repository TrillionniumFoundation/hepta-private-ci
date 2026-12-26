from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase
from .replay_v3 import REV,SNAPSHOT


class Replay147(TestCase):
    def test_pin(self):
        here = Path(__file__).parent
        self.assertEqual(sha256((here.parent/"recheck/v3_snapshot.json").read_bytes()).hexdigest(),SNAPSHOT)
        r = json.loads((here/"reproduced_v3.json").read_bytes())
        self.assertEqual(r["main"],REV)
        self.assertEqual((r["checked_python"],r["matched_metrics"],r["resamples"]),(19,168,4000))
        self.assertEqual((r["zero_action_matches"],r["full_checkpoints"]),(64,14))
        self.assertEqual((r["new_worlds"],r["adoptions"]),(0,0))
        self.assertEqual(set(r["rollback"].values()),{"rejected_and_restored_before_bytes"})
        for law,table in r["outcomes"].items():
            e6 = table["e6"]
            for label in ("selected_direct","selected_adam"):
                v = table[label]
                checks = dict(mean=v["mean"]>=e6["mean"],calls=v["calls"]<=e6["calls"],
                              risk=v["pooled_CVaR95"]<=e6["pooled_CVaR95"])
                self.assertEqual(r["gates"][law][label],checks)
                self.assertLess(v["J"],e6["J"])
                self.assertEqual(checks,dict(mean=label=="selected_direct",calls=False,risk=False))
