import copy
import json
import random
import unittest

from .model_protocol import digest
from .software_memory_policy import BoundMemory, exact_observation, select
from .software_mixed_cases import alpha_rename
from .software_tasks import BUILDERS, execute
from .source_key_memory import SourceKeyMemory


class SourceKeyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        task = BUILDERS["affine_clip"](random.Random(911001), 0)
        cls.cases, cls.feedback = [], []
        for source in task["sources"][:2]:
            public = dict(schema="hepta.software-view.v1", context="numeric",
                          specification=task["spec"], source=source)
            case = dict(task_id=digest(public), source_group="training/alpha-owner/0", split="train",
                        family="affine_clip", parameters=task["parameters"], inputs=task["inputs"], public=public)
            cls.cases.append(case)
            cls.feedback.append(exact_observation(case, execute(case)))

    def test_identity_control_and_original_credit_survive_cold_replay(self):
        ordinary, identity, alpha = BoundMemory("binding_guarded"), SourceKeyMemory("identity"), SourceKeyMemory("alpha")
        for row in self.feedback:
            for memory in (ordinary, identity, alpha):
                memory.observe(row)
        self.assertEqual(identity.counts, ordinary.counts)
        for case in self.cases:
            renamed = dict(case["public"], source=alpha_rename(case["public"]["source"], 0))
            self.assertFalse(identity.forecast(renamed)["known"])
            self.assertTrue(alpha.forecast(renamed)["known"])
            self.assertEqual(alpha.forecast(renamed)["score"], ordinary.forecast(case["public"])["score"])
        for memory in (identity, alpha):
            frozen = json.loads(json.dumps(memory.snapshot()))
            restored = SourceKeyMemory.restore(frozen)
            self.assertEqual(restored.snapshot(), memory.snapshot())
            self.assertEqual(restored.records, self.feedback)
            self.assertEqual(select(restored, self.cases), select(memory, self.cases))
            changed = copy.deepcopy(frozen)
            changed["projections"][0]["projection"]["key"] = "0"*64
            with self.assertRaises(ValueError):
                SourceKeyMemory.restore(changed)

    def test_unsupported_representation_stays_unqualified(self):
        memory = SourceKeyMemory("alpha")
        for row in self.feedback:
            memory.observe(row)
        cases = []
        for source in ("def solve(x):\n    return str(x)\n", "def solve(x):\n    return repr(x)\n"):
            public = dict(self.cases[0]["public"], source=source)
            cases.append(dict(self.cases[0], public=public, task_id=digest(public)))
        result = select(memory, cases)
        self.assertFalse(result["eligible"])
        self.assertIsNone(result["selected_risk"])
        self.assertEqual(result["decision"], "unqualified_defer")
        with self.assertRaises(ValueError):
            memory.observe(self.feedback[0])


if __name__ == "__main__":
    unittest.main()
