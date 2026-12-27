from unittest import TestCase
import json
from .run import HERE,lock,ARMS,PASSES,ROUNDS


class Test(TestCase):
    def test_replay(self):
        result = json.loads((HERE/"results.json").read_bytes())
        choices = json.loads((HERE.parent/"direct_cancel_shift8/selection.json").read_bytes())
        self.assertEqual(result["source"],lock())
        self.assertEqual(result["arms"],list(ARMS))
        self.assertEqual((result["passes"],result["rounds"]),(PASSES,ROUNDS))
        receipts = list(choices["choice"]["prices"].values())
        expected = sum(v["calls"]["gradient_checks"] for v in receipts)
        n = sum(v["calls"]["queries"] for v in receipts)
        groups = result["audit"]
        self.assertEqual(groups["forecast"]["rows"],n)
        self.assertEqual(groups["local"]["rows"],n)
        external = groups["incoming"]["rows"]
        self.assertEqual(18*n+9*external,expected)
        self.assertEqual(n+external,result["capture"]["stats"]["steps"])
        self.assertEqual(external+result["capture"]["stats"]["empty"],
                         8*3*sum(r["rounds"]//8 for r in receipts))
        self.assertEqual(len(set(v["commitment"] for v in groups.values())),3)
        for tag in ("hia_direct","hia_gradient"):
            self.assertFalse(result["build"][tag]["compile"]["fallback_used"])
