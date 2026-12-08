"""Prospective binding tests on exposed fixtures; no scientific new samples."""

import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .model_protocol import canonical, digest, file_sha
from .software_action import ACTION_SCHEMA, execute_action, register
from .software_behavior import REQUEST_SCHEMA, observe_behavior, prepare_behavior, read_prepared


class ProspectiveBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hepta-prospective-unit-")
        self.root = Path(self.temporary.name)
        self.workload = self.root/"workload.json"
        register(self.workload)
        self.workload_sha = file_sha(self.workload)
        self.episode = json.loads(self.workload.read_text())["episodes"][0]
        public = self.episode["public_request"]
        policies = {}
        for role, probabilities in (("baseline", [1.0, 0.0]), ("candidate", [.25, .75])):
            policies[role] = dict(policy_id="unit/"+role, source_sha256=file_sha(__file__),
                artifact_sha256=digest(dict(unit_only=True, role=role, probabilities=probabilities)),
                public_request_sha256=digest(public), candidate_ids=[row["candidate_id"] for row in public["candidates"]],
                action_probabilities=probabilities)
        self.request = dict(schema=REQUEST_SCHEMA, run_id="unit/run", action_id="unit/action",
            workload_episode_id=self.episode["episode_id"],
            owner_context={name: "unit/unqualified/"+name for name in
                           ("principal_id", "fold_id", "window_id", "episode_id", "objective_id")},
            policies=policies)

    def tearDown(self):
        self.temporary.cleanup()

    def test_both_real_sampled_actions_keep_the_unexecuted_target_unknown(self):
        for bit in (0, 1):
            with self.subTest(bit=bit):
                directory = self.root/("prepare-"+str(bit))
                with patch("os.urandom", return_value=bit.to_bytes(8, "little")) as entropy:
                    prepared = prepare_behavior(self.workload, self.workload_sha, self.request, directory)
                    with self.assertRaises(FileExistsError):
                        prepare_behavior(self.workload, self.workload_sha, self.request, directory)
                    entropy.assert_called_once_with(8)
                self.assertEqual(prepared["actual_program_attempts"], 0)
                receipt = read_prepared(directory/"PREPARED.json", prepared["prepared_sha256"])
                self.assertEqual(receipt["chosen_index"], bit)
                actor = self.root/("actor-"+str(bit))
                action = dict(schema=ACTION_SCHEMA, run_id=self.request["run_id"], action_id=self.request["action_id"],
                    episode_id=self.request["workload_episode_id"], candidate_id=prepared["chosen_candidate_id"],
                    public_evidence_sha256=prepared["chosen_public_sha256"], policy_receipt_sha256=digest("unit/no-native-authority"))
                result = execute_action(self.workload, self.workload_sha, action, actor)
                observed = observe_behavior(directory/"PREPARED.json", prepared["prepared_sha256"], self.workload,
                    self.workload_sha, actor, file_sha(actor/"request.json"), file_sha(actor/"result.json"),
                    self.root/("observed-"+str(bit)+".json"))
                expected_targets = [None, None]
                expected_targets[bit] = result["outcome"]["goal_error"]
                self.assertEqual(observed["targets"], expected_targets)
                self.assertEqual(observed["status"], "OBSERVED_CHOSEN_ONLY")
                self.assertEqual(observed["actual_program_attempts"], 1)
                self.assertFalse(observed["native_folds_or_future_windows_certified"])
                for row in observed["ope_rows"]:
                    self.assertEqual(row["behavior_probability"], .5)
                    self.assertEqual(row["evaluation_probability"], self.request["policies"][row["policy_role"]]["action_probabilities"][bit])
                    self.assertEqual(row["outcome_operation_id"], result["outcome"]["operation_id"])
                # A different original actor action cannot be re-labelled as this draw.
                if bit == 1:
                    with self.assertRaisesRegex(ValueError, "originally sampled action"):
                        observe_behavior(self.root/"prepare-0/PREPARED.json", file_sha(self.root/"prepare-0/PREPARED.json"),
                            self.workload, self.workload_sha, actor, file_sha(actor/"request.json"),
                            file_sha(actor/"result.json"), self.root/"wrong-action.json")
                # Unit-only unknown-result fixture: no extra program is executed.
                unknown = copy.deepcopy(result)
                unknown.update(status="UNKNOWN", verdict="NO_VERDICT", completed_observations=0)
                unknown.pop("outcome")
                (actor/"result.json").write_text(canonical(unknown)+"\n")
                held = observe_behavior(directory/"PREPARED.json", prepared["prepared_sha256"], self.workload,
                    self.workload_sha, actor, file_sha(actor/"request.json"), file_sha(actor/"result.json"),
                    self.root/("unknown-"+str(bit)+".json"))
                self.assertEqual((held["targets"], held["ope_rows"], held["actual_program_attempts"]), ([None, None], [], 1))
                self.assertEqual(held["status"], "HOLD_NO_QUALIFIED_OUTCOME")

    def test_changed_policy_or_probability_is_rejected_before_sampling(self):
        variants = []
        for key, value in (("public_request_sha256", digest("wrong/public")), ("action_probabilities", [True, 0.0]),
                           ("action_probabilities", [.4, .4])):
            request = copy.deepcopy(self.request)
            request["policies"]["candidate"][key] = value
            variants.append(request)
        for request in variants:
            with patch("os.urandom") as entropy:
                with self.assertRaises(ValueError):
                    prepare_behavior(self.workload, self.workload_sha, request, self.root/"invalid")
                entropy.assert_not_called()

    def test_rehashed_false_draw_cannot_change_the_recorded_probability(self):
        with patch("os.urandom", return_value=b"\x00"*8):
            prepare_behavior(self.workload, self.workload_sha, self.request, self.root/"prepare")
        path = self.root/"prepare/PREPARED.json"
        prepared = json.loads(path.read_text())
        prepared["sample"]["behavior_probability"] = .75
        sample_path = path.with_name("SAMPLE.json")
        sample_path.write_text(canonical(prepared["sample"])+"\n")
        prepared["sample_sha256"] = file_sha(sample_path)
        path.write_text(canonical(prepared)+"\n")
        with self.assertRaisesRegex(ValueError, "behavior probability"):
            read_prepared(path, file_sha(path))


if __name__ == "__main__":
    unittest.main()
