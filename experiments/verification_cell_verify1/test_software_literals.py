import copy
import random
import unittest

from .software_literals import CanonicalRiskMemory, normalize, public_bindings, verify_record
from .software_tasks import BUILDERS, CONTEXTS, execute
from .model_protocol import digest


class LiteralBindingTests(unittest.TestCase):
    def cases(self):
        for family, builder in BUILDERS.items():
            task = builder(random.Random(31), 128)
            for source in task["sources"][:2]:
                public = dict(schema="hepta.software-view.v1", context=CONTEXTS[family],
                    specification=task["spec"], source=source)
                yield dict(public=public, task_id=digest(public), family=family,
                    parameters=task["parameters"], inputs=task["inputs"])

    def test_reconstruction_preserves_actual_program_outputs_and_rejects_forgery(self):
        for case in self.cases():
            record = normalize(case["public"])
            self.assertTrue(verify_record(record, case["public"]))
            rewritten = copy.deepcopy(case)
            rewritten["public"]["source"] = record["reconstructed_source"]
            rewritten["task_id"] = digest(rewritten["public"])
            before, after = execute(case), execute(rewritten)
            self.assertEqual(before["observed"], after["observed"])
            self.assertEqual(before["goal_error"], after["goal_error"])
            changed = copy.deepcopy(record)
            changed["bindings"][0]["value"] = "changed"
            with self.assertRaises(ValueError):
                verify_record(changed, case["public"])

    def test_unknown_is_explicit_and_training_does_not_look_at_confirmation(self):
        memory = CanonicalRiskMemory()
        case = next(self.cases())
        self.assertFalse(memory.forecast(case["public"])["known"])
        memory.observe(case["public"], False, "original-source/0", "train")
        self.assertTrue(memory.forecast(case["public"])["known"])
        self.assertEqual(memory.forecast(case["public"])["score"], 1/3)
        with self.assertRaises(ValueError):
            memory.observe(case["public"], False, "new-source", "confirmation")
        with self.assertRaises(ValueError):
            memory.observe(case["public"], False, "original-source/0", "train")
        collision = dict(case["public"], source="def solve(__hepta_literal_0):\n    return 1\n")
        with self.assertRaises(ValueError):
            normalize(collision)

    def test_sentence_period_is_not_a_decimal_continuation(self):
        abstract, _, bindings = public_bindings("At least -20 and less than -13. Scale by 2.5.")
        self.assertEqual([item["value"] for item in bindings], [-20, -13, 2.5])
        self.assertIn("__hepta_literal_1. Scale", abstract)
        self.assertIn("__hepta_literal_2.", abstract)
        _, _, embedded = public_bindings("Leave version v1.2 and malformed 3.4.5 unchanged.")
        self.assertEqual(embedded, [])


if __name__ == "__main__":
    unittest.main()
