"""Conditional transcript fixtures, never actual environment success evidence."""

from copy import deepcopy
import unittest

from .belief import checkpoint
from .planner import INTENT, decide
from .test_public import body, raw


def fixture():
    state = checkpoint([raw(body(i+1, f"k{i}", y)) for i, y in enumerate((12, 10, 22, -11))])
    definitions = [
        ("read", dict(object_key="a"), dict(status="OBSERVED", value=13, version=0, stage_revision=0, staged_value=None, staged_base=None)),
        ("stage", dict(object_key="a", token="k2", expected_version=0, expected_stage_revision=0), dict(status="ACCEPTED", version=0, stage_revision=1)),
        ("read", dict(object_key="a"), dict(status="OBSERVED", value=13, version=0, stage_revision=1, staged_value=26, staged_base=0)),
        ("commit", dict(object_key="a", expected_version=0, expected_stage_revision=1), dict(status="ACCEPTED", version=1, stage_revision=2)),
        ("read", dict(object_key="a"), dict(status="OBSERVED", value=26, version=1, stage_revision=2, staged_value=None, staged_base=None))]
    values, intents = [], []
    for i, (operation, args, outcome) in enumerate(definitions):
        value = body(i+10)
        value["request"].update(operation=operation, arguments=args)
        value["observation"]["outcome"] = outcome
        values.append(value)
        if operation == "read":
            intents.append(dict(schema=INTENT, context_id=value["context"]["context_id"], world_id=value["world_id"],
                episode_id=value["episode_id"], request_id=value["request"]["request_id"], object_key="a"))
    return state, values, intents


def run_prefix(state, values, intents, size):
    return decide(state, 26, [raw(v) for v in values[:size]], intents[:(size+1)//2])


class PlannerTests(unittest.TestCase):
    def test_complete_prefix_never_uses_ack_as_goal_read(self):
        state, values, intents = fixture()
        results = [run_prefix(state, values, intents, n) for n in range(1, 6)]
        self.assertEqual([r["status"] for r in results], ["CONDITIONAL_STAGE_PROPOSAL", "AWAIT_FRESH_STAGE_READ",
            "CONDITIONAL_COMMIT_PROPOSAL", "AWAIT_FRESH_GOAL_READ", "OBSERVED_GOAL_STOP"])
        self.assertEqual(results[0]["next_action"]["arguments"]["token"], "k2")
        self.assertEqual(results[2]["next_action"]["arguments"], dict(object_key="a", expected_version=0, expected_stage_revision=1))
        self.assertIsNone(results[-1]["next_action"])

    def test_replayed_unknown_and_wrong_read_intent_cannot_be_current(self):
        for resolution, outcome in (("replayed", None), ("unresolved", dict(status="UNKNOWN", reason="missing_response"))):
            state, values, intents = fixture()
            values[0]["observation"]["resolution"] = resolution
            if outcome:
                values[0]["observation"]["outcome"] = outcome
            self.assertEqual(run_prefix(state, values, intents, 1)["status"], "HOLD_UNKNOWN")
        state, values, intents = fixture()
        intents[0]["request_id"] = "different"
        with self.assertRaises(ValueError):
            run_prefix(state, values, intents, 1)

    def test_checkpoint_read_does_not_supply_a_new_observation(self):
        state, values, intents = fixture()
        state = checkpoint([s.encode() for s in state["sources"]]+[raw(values[0])])
        with self.assertRaises(ValueError):
            run_prefix(state, values, intents, 1)

    def test_conflicting_stage_cas_or_goal_causes_hold(self):
        for index, replacement in ((1, dict(status="REJECTED", reason="stale_stage_revision")),
                (3, dict(status="REJECTED", reason="stale_stage_revision"))):
            state, values, intents = fixture()
            values[index]["observation"]["outcome"] = replacement
            self.assertEqual(run_prefix(state, values, intents, index+1)["status"], "HOLD_UNKNOWN")
        for index, key, value in ((2, "staged_value", 14), (2, "stage_revision", 3), (4, "value", 14), (4, "stage_revision", 4)):
            state, values, intents = fixture()
            values[index]["observation"]["outcome"][key] = value
            self.assertEqual(run_prefix(state, values, intents, index+1)["status"], "HOLD_UNKNOWN")

    def test_unknown_function_never_becomes_a_guessed_action(self):
        state, values, intents = fixture()
        result = decide(state, 169, [raw(values[0])], intents[:1])
        self.assertEqual((result["status"], result["next_action"]), ("HOLD_UNKNOWN", None))

    def test_initial_pending_stage_and_cross_episode_rejected(self):
        state, values, intents = fixture()
        values[0]["observation"]["outcome"].update(staged_value=26, staged_base=0)
        self.assertEqual(run_prefix(state, values, intents, 1)["status"], "HOLD_UNKNOWN")
        state, values, intents = fixture()
        values[1]["episode_id"] = "f"*64
        with self.assertRaises(ValueError):
            run_prefix(state, values, intents, 2)


if __name__ == "__main__":
    unittest.main()
