import json
import unittest

if __package__:
    from .task_credit import HERE, audit
else:
    from task_credit import HERE, audit


class AuditTests(unittest.TestCase):
    def test_conditions(self):
        result = audit()
        self.assertEqual(result,json.loads((HERE/"task_credit.json").read_bytes()))
        self.assertEqual(result["retail"]["lift_bp65"]["min_full_drop_one"],5)
        self.assertEqual(result["airline"]["temporal_bp130"]["min_full_drop_one"],-3)
        score = json.loads((HERE/"folds_eval.json").read_bytes())
        for d in result:
            self.assertFalse(score[d]["comparisons"]["temporal_bp130"]["passed"])
        self.assertTrue(score["retail"]["comparisons"]["lift_bp65"]["passed"])
