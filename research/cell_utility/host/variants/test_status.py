"""Reference-state conflict is ineligible, even for identity of all replacement pairs."""
from collections import Counter
import unittest
from .test_variants import synthetic
from .review import audit_one, evidence, oracle, trained
from .stats import summary


class Status(unittest.TestCase):
    def test_reference_conflict(self):
        db, seq = synthetic()
        matches = [("K", "m", "n")]
        visible = evidence(seq, db, "a")
        log = Counter()
        calls = [dict(name="exchange_delivered_order_items", arguments=dict(order_id="K"))]
        good = oracle(visible, matches, log, db, calls)
        self.assertFalse(good)
        self.assertEqual((log["status_conflicts"], log["feasible0"]), (1, 0))
        score = trained({"G": {}}, "a")
        result = audit_one(visible, matches, "R", 2, score, good)
        self.assertEqual(result[4], [0, 1, 1, 1, 1, 1, 1, 0])
        yes = audit_one(visible, matches, "R", 2, score, True)
        self.assertEqual(yes[4], [1, 0, 1, 1, 1, 1, 1, 1])
        values = {key+"2": {1: result[4], 2: yes[4]} for key in "NRLGCM"}
        by = summary([(1, 0), (2, 1)], values)["by_policy"]["M2"]
        self.assertEqual((by["score"], by["nonconflict"]["score"]), (-.02, .98))
