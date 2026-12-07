import tempfile
from pathlib import Path
import unittest

from .model_protocol import digest
from .software_action import ACTION_SCHEMA, execute_action, load_workload, register, resolve_candidate


class RegisteredActionTests(unittest.TestCase):
    def test_actual_selected_programs_and_independent_results_remain_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root/"workload.json"
            pin = register(path)["workload_sha256"]
            workload = load_workload(path, pin)
            episode = workload["episodes"][0]
            outcomes = []
            for index, candidate in enumerate(episode["public_request"]["candidates"]):
                request = dict(schema=ACTION_SCHEMA, run_id="unit/run", action_id=f"unit/action/{index}",
                    episode_id=episode["episode_id"], candidate_id=candidate["candidate_id"],
                    public_evidence_sha256=digest(candidate["view"]),
                    policy_receipt_sha256=digest("unit descriptor only; no native authorization claimed"))
                result = execute_action(path, pin, request, root/str(index))
                self.assertEqual((result["status"], result["completed_observations"], result["candidate_id"]),
                                 ("COMPLETED", 1, candidate["candidate_id"]))
                self.assertEqual(result["outcome"]["evidence_sha256"], request["public_evidence_sha256"])
                outcomes.append(result["outcome"]["goal_error"])
                with self.assertRaises(FileExistsError):
                    execute_action(path, pin, request, root/str(index))
            self.assertEqual(sorted(outcomes), [False, True])

    def test_registered_scope_does_not_accept_unknown_or_substituted_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"workload.json"
            pin = register(path)["workload_sha256"]
            workload = load_workload(path, pin)
            episode = workload["episodes"][0]
            candidate = episode["public_request"]["candidates"][0]
            request = dict(schema=ACTION_SCHEMA, run_id="unit/run", action_id="unit/action",
                episode_id=episode["episode_id"], candidate_id=candidate["candidate_id"],
                public_evidence_sha256=digest(candidate["view"]), policy_receipt_sha256=digest("unit"))
            self.assertEqual(resolve_candidate(workload, request)["public"], candidate["view"])
            for field, value in (("episode_id", "unknown"), ("candidate_id", "unknown"),
                                  ("public_evidence_sha256", digest("another program"))):
                with self.assertRaises(ValueError):
                    resolve_candidate(workload, {**request, field: value})
            with self.assertRaises(ValueError):
                resolve_candidate(workload, {**request, "target": 0})


if __name__ == "__main__":
    unittest.main()
