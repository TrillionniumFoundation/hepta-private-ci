import copy
import unittest

from .model_protocol import digest
from .software_literal_audit import edge_cases
from .software_memory_policy import BoundMemory, key_for, select


class BoundMemoryTests(unittest.TestCase):
    def test_actual_edge_counterexample_is_separated_by_public_value_guard(self):
        cases = edge_cases()
        unit_wrong, nonunit_wrong = cases[3], cases[7]
        self.assertEqual(key_for(unit_wrong["public"], "normalized")["key"],
                         key_for(nonunit_wrong["public"], "normalized")["key"])
        self.assertNotEqual(key_for(unit_wrong["public"], "binding_guarded")["key"],
                            key_for(nonunit_wrong["public"], "binding_guarded")["key"])

    def test_restore_recomputes_counts_and_unknown_cannot_inherit_risk(self):
        original = edge_cases()[7]
        memory = BoundMemory("binding_guarded")
        row = dict(public=original["public"], task_id=original["task_id"],
            source_group="train/fixture/0", goal_error=True, split="train", outcome_sha256="0"*64)
        memory.observe(row)
        restored = BoundMemory.restore(memory.snapshot())
        self.assertEqual(memory.forecast(original["public"]), restored.forecast(original["public"]))
        changed = copy.deepcopy(memory.snapshot())
        next(iter(changed["counts"].values()))["errors"] = 0
        with self.assertRaises(ValueError):
            BoundMemory.restore(changed)
        pair = edge_cases()[2:4]
        result = select(memory, pair)
        self.assertFalse(result["eligible"])
        self.assertEqual(result["decision"], "unqualified_defer")
        self.assertIsNone(result["selected_risk"])


if __name__ == "__main__":
    unittest.main()
