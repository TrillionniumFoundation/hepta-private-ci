"""Pre-execution routing/intent contracts; no new world or subprocess."""

import unittest

from .common import TOOL_PROFILE, canonical
from .loop_io import make_plan, public_ids, wire_request


class LoopContractTests(unittest.TestCase):
    def setUp(self):
        self.plan = make_plan(dict(profile=TOOL_PROFILE, deployment_id="fixture", revision="rev2",
            environment_commitment="e"*64, tokens=[f"k{i}" for i in range(8)]))

    def test_preoutcome_unique_ids_and_read_intent(self):
        self.assertEqual(len({row["source_id"] for row in self.plan["calls"]}), 14)
        self.assertEqual([row["worker"] for row in self.plan["calls"]], [1]*4+[2]*5+[3]*5)
        raw, intent = wire_request(self.plan, 5, dict(operation="read", arguments=dict(object_key="a")))
        self.assertEqual(intent["request_id"], self.plan["calls"][4]["request_id"])
        self.assertEqual(intent["episode_id"], public_ids(self.plan, 5)["episode_id"])
        self.assertNotIn("environment_commitment", canonical(intent))
        self.assertIn(b"environment_commitment", raw)

    def test_wrong_slot_and_missing_cas_counter_fail_before_dispatch(self):
        with self.assertRaises(ValueError):
            wire_request(self.plan, 5, dict(operation="commit", arguments=dict(object_key="a", expected_version=0, expected_stage_revision=0)))
        with self.assertRaises(ValueError):
            wire_request(self.plan, 6, dict(operation="stage", arguments=dict(object_key="a", token="k2", expected_version=0)))

    def test_read_slots_only_get_intents_and_both_versions_stay_in_wire(self):
        raw, intent = wire_request(self.plan, 6, dict(operation="stage", arguments=dict(
            object_key="a", token="k2", expected_version=2, expected_stage_revision=7)))
        self.assertIsNone(intent)
        self.assertIn(b'"expected_stage_revision":7', raw)
        self.assertIn(b'"expected_version":2', raw)


if __name__ == "__main__":
    unittest.main()
