"""Public ABI/cold-worker checks on old state and synthetic task prefixes."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .common import sha
from .public_process import copy_public, run_public, validate_copy
from .stage_planner_child import REQUEST, execute
from .stage_planner_identity import SCHEMA, identity
from .test_stage_planner import ORIGINAL, ORIGINAL_SHA, fixture, raw


def payload(size=1):
    _, steps, intents = fixture()
    original = ORIGINAL.read_bytes()
    return dict(schema=REQUEST, operation_id=f"synthetic_v3_consumer_{size}", mode="decide", expected_identity=identity(),
        original_artifact_utf8=original.decode("ascii"), original_artifact_sha256=ORIGINAL_SHA,
        goal=26, current_steps=[dict(body_utf8=raw(v).decode("ascii"), body_sha256=sha(raw(v))) for v in steps[:size]],
        read_intents=intents[:(size+1)//2])


def run(value):
    encoded = raw(value)
    return execute(encoded, sha(encoded))


class StagePlannerChildTests(unittest.TestCase):
    def test_preserves_entire_original_producer_identity_and_source_window_costs(self):
        request = payload(5)
        result = run(request)
        self.assertEqual(result["retained_artifact_utf8"], request["original_artifact_utf8"])
        self.assertEqual((result["retained_artifact_sha256"], result["retained_artifact_bytes"]), (ORIGINAL_SHA, 22405))
        self.assertEqual(result["consumer_identity"], request["expected_identity"])
        producer = json.loads(result["retained_artifact_utf8"])["identity"]
        self.assertEqual(producer, json.loads(ORIGINAL.read_bytes())["identity"])
        self.assertNotEqual(producer["schema"], result["consumer_identity"]["schema"])
        self.assertEqual((result["decision"]["status"], len(result["actual_source_read_manifest"]),
            len(result["actual_window_read_manifest"]), result["checkpoint_recomputations"],
            result["arithmetic_function_evaluations"], result["native_authority"], result["independent_science_n"]),
            ("OBSERVED_GOAL_STOP", 14, 2, 1, 88, False, 0))

    def test_strict_complete_pin_old_code_and_consumer_epoch_are_required(self):
        cases = []
        value = payload(); value["original_artifact_sha256"] = "0"*64; cases.append(value)
        value = payload(); value["private_owner_path"] = "/not-allowed"; cases.append(value)
        value = payload(); value["expected_identity"]["runtime"]["unicode_version"] = "changed"; cases.append(value)
        value = payload(); value["current_steps"][0]["body_sha256"] = "0"*64; cases.append(value)
        for pointer in ("code", "window", "derived", "producer_kind"):
            value = payload()
            artifact = json.loads(value["original_artifact_utf8"])
            if pointer == "code":
                artifact["identity"]["project_module_sha256"]["stage_belief.py"] = "0"*64
            elif pointer == "window":
                artifact["checkpoint"]["stage_windows"].pop()
            elif pointer == "derived":
                artifact["checkpoint"]["derived"]["contexts"][0]["compatible_bijections"] = 1
            else:
                artifact["identity"]["runtime"]["implementation"] = "unrecognized"
            value["original_artifact_utf8"] = raw(artifact).decode("ascii")
            value["original_artifact_sha256"] = sha(raw(artifact))
            cases.append(value)
        for value in cases:
            with self.subTest(keys=list(value)), self.assertRaises(ValueError):
                run(value)
        encoded = raw(payload())
        with self.assertRaises(ValueError):
            execute(encoded, "0"*64)
        with self.assertRaises(ValueError):
            execute(encoded+b"\n", sha(encoded+b"\n"))

    def test_actual_fresh_public_worker_has_only_thirteen_files_and_no_owner_sources(self):
        with tempfile.TemporaryDirectory(prefix="hepta-v3-consumer-", dir="/tmp") as name:
            root = Path(name)
            expected = copy_public(root/"public", SCHEMA)
            self.assertEqual(len(validate_copy(root/"public", expected)), 13)
            request = payload(3)
            self.assertEqual(request["expected_identity"], expected)
            result, process = run_public(root/"original-attempt", root/"public", request)
            self.assertEqual((process["returncode"], process["response_status"], result["decision"]["status"]),
                (0, "COMPLETED", "CONDITIONAL_COMMIT_PROPOSAL"))
            self.assertEqual(result["retained_artifact_sha256"], ORIGINAL_SHA)
            self.assertEqual(result["native_authority"], False)
            (root/"public/experiments/stateful_tool_loop_v2/owner.py").write_text("private = True\n")
            with self.assertRaises(ValueError):
                validate_copy(root/"public", expected)

    def test_changed_consumer_during_processing_cannot_return_a_decision(self):
        request = payload()
        before = request["expected_identity"]
        after = deepcopy(before)
        after["project_module_sha256"]["stage_planner.py"] = "0"*64
        with patch("experiments.stateful_tool_loop_v2.stage_planner_child.identity", side_effect=[before, after]):
            with self.assertRaisesRegex(ValueError, "changed while processing"):
                run(request)


if __name__ == "__main__":
    unittest.main()
