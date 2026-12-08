"""Old published state plus explicit synthetic prefixes; no environment dispatch."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from .common import canonical, sha
from .stage_belief import checkpoint
from .stage_planner import decide
from .test_planner import fixture as legacy_fixture


ORIGINAL = Path(__file__).resolve().parents[2] / (
    "qualification-results/native-tool-state-owner-chain-v1/native-run-v1-diagnosis/PUBLISHED-GEN2-ORIGINAL.json")
ORIGINAL_SHA = "9a2429551c286d96555b804bd6059b994591e591f3e28d7ea15f1f3cd639a773"


def raw(value):
    return (canonical(value)+"\n").encode("ascii")


def original():
    encoded = ORIGINAL.read_bytes()
    if sha(encoded) != ORIGINAL_SHA or len(encoded) != 22405:
        raise ValueError("complete originally published state changed")
    return json.loads(encoded)


def fixture():
    state = original()["checkpoint"]
    _, values, intents = legacy_fixture()
    context = state["derived"]["contexts"][0]["context"]
    for i, value in enumerate(values):
        value.update(source_id=sha(f"v3 synthetic prefix {i}".encode()),
            world_id=sha(b"v3 synthetic world"), episode_id=sha(b"v3 synthetic episode"), context=deepcopy(context))
        value["request"].update(deployment_id=context["deployment_id"], revision=context["revision"], request_id=f"v3_prefix_{i}")
        if i % 2 == 0:
            intents[i//2].update(context_id=context["context_id"], world_id=value["world_id"],
                episode_id=value["episode_id"], request_id=value["request"]["request_id"])
    return state, values, intents


def run_prefix(state, values, intents, size, goal=26):
    return decide(state, goal, [raw(v) for v in values[:size]], intents[:(size+1)//2])


class StagePlannerTests(unittest.TestCase):
    def test_published_full_v3_is_consumed_without_rewriting_producer_or_windows(self):
        artifact = original()
        root = Path(__file__).resolve().parent
        for name, digest in artifact["identity"]["project_module_sha256"].items():
            self.assertEqual(sha((root/name).read_bytes()), digest)
        state, values, intents = fixture()
        before = raw(state)
        results = [run_prefix(state, values, intents, n) for n in range(1, 6)]
        self.assertEqual([r["status"] for r in results], ["CONDITIONAL_STAGE_PROPOSAL", "AWAIT_FRESH_STAGE_READ",
            "CONDITIONAL_COMMIT_PROPOSAL", "AWAIT_FRESH_GOAL_READ", "OBSERVED_GOAL_STOP"])
        self.assertEqual(results[0]["next_action"]["arguments"]["token"], "k2")
        self.assertEqual(raw(state), before)
        for result in results:
            self.assertEqual(result["memory_checkpoint_sha256"], sha(before))
            self.assertEqual(result["memory_stage_windows"], state["stage_windows"])
            self.assertEqual(len(result["memory_source_sha256"]), 14)
            self.assertEqual((result["checkpoint_recomputations"], result["checkpoint_arithmetic_function_evaluations"],
                result["native_authority"], result["independent_science_n"], result["adoption_status"]),
                (1, 80, False, 0, "NO_ADOPTION"))

    def test_altered_derived_state_or_dropped_window_cannot_be_restored(self):
        state, values, intents = fixture()
        changed = deepcopy(state)
        changed["stage_windows"].pop()
        with self.assertRaises(ValueError):
            run_prefix(changed, values, intents, 1)
        changed = deepcopy(state)
        changed["derived"]["contexts"][0]["possibilities"]["k2"] = ["increment"]
        with self.assertRaises(ValueError):
            run_prefix(changed, values, intents, 1)

    def test_inconsistent_other_context_remains_global_hold_even_at_observed_goal(self):
        state, values, intents = fixture()
        probe = next(json.loads(s) for s in state["sources"] if json.loads(s)["request"]["operation"] == "probe")
        additions = []
        for i, y in enumerate((12, 999)):
            value = deepcopy(probe)
            value.update(source_id=sha(f"synthetic conflict {i}".encode()), world_id=sha(b"conflict world"), episode_id=sha(b"conflict episode"))
            value["context"].update(context_id=sha(b"other inconsistent context"), revision="other_revision")
            value["request"].update(request_id=f"other_conflict_{i}", revision="other_revision", arguments=dict(token="k0", input=11))
            value["observation"] = dict(resolution="new", outcome=dict(status="OBSERVED", input=11, staged_value=y))
            additions.append(raw(value))
        changed = checkpoint([s.encode("ascii") for s in state["sources"]]+additions, state["stage_windows"])
        current = next(c for c in changed["derived"]["contexts"] if c["context"] == values[0]["context"])
        self.assertEqual(current["status"], "CONDITIONAL_COMPATIBLE")
        result = run_prefix(changed, values, intents, 1, goal=13)
        self.assertEqual((result["status"], result["reason"], result["next_action"]),
            ("HOLD_UNKNOWN", "complete_memory_contains_inconsistent_context", None))

    def test_old_exposure_replay_unknown_and_wrong_intent_cannot_be_new_read(self):
        state, values, intents = fixture()
        changed = checkpoint([s.encode("ascii") for s in state["sources"]]+[raw(values[0])], state["stage_windows"])
        with self.assertRaises(ValueError):
            run_prefix(changed, values, intents, 1)
        for resolution in ("replayed", "unresolved"):
            state, values, intents = fixture()
            values[0]["observation"]["resolution"] = resolution
            if resolution == "unresolved":
                values[0]["observation"]["outcome"] = dict(status="UNKNOWN", reason="missing_response")
            self.assertEqual(run_prefix(state, values, intents, 1)["status"], "HOLD_UNKNOWN")
        state, values, intents = fixture()
        intents[0]["request_id"] = "different"
        with self.assertRaises(ValueError):
            run_prefix(state, values, intents, 1)

    def test_stale_cas_wrong_stage_and_commit_ack_never_confirm_goal(self):
        for index in (1, 3):
            state, values, intents = fixture()
            values[index]["observation"]["outcome"] = dict(status="REJECTED", reason="stale_stage_revision")
            self.assertEqual(run_prefix(state, values, intents, index+1)["status"], "HOLD_UNKNOWN")
        for index, field, value in ((2, "staged_value", 13), (2, "stage_revision", 3), (4, "value", 13), (4, "stage_revision", 4)):
            state, values, intents = fixture()
            values[index]["observation"]["outcome"][field] = value
            self.assertEqual(run_prefix(state, values, intents, index+1)["status"], "HOLD_UNKNOWN")
        state, values, intents = fixture()
        self.assertEqual(run_prefix(state, values, intents, 4)["status"], "AWAIT_FRESH_GOAL_READ")

    def test_missing_context_and_nonidentified_function_remain_hold(self):
        state, values, intents = fixture()
        self.assertEqual(run_prefix(state, values, intents, 1, goal=169)["status"], "HOLD_UNKNOWN")
        values[0]["context"]["context_id"] = sha(b"not present in memory")
        intents[0]["context_id"] = values[0]["context"]["context_id"]
        self.assertEqual(run_prefix(state, values, intents, 1, goal=13)["status"], "HOLD_UNKNOWN")


if __name__ == "__main__":
    unittest.main()
