import unittest
from unittest.mock import Mock, patch

from control_engineering_v2.workflow_gate import (
    GitHubActionsReader,
    observe_workflow,
    select_exact_run,
    verify_required_jobs,
)


class WorkflowGateTests(unittest.TestCase):
    def test_selects_latest_attempt_for_exact_sha_and_event(self):
        runs = [
            {
                "id": 1,
                "head_sha": "a" * 40,
                "event": "pull_request",
                "run_attempt": 1,
                "created_at": "2026-01-01T00:00:00Z",
            },
            {
                "id": 2,
                "head_sha": "a" * 40,
                "event": "pull_request",
                "run_attempt": 2,
                "created_at": "2026-01-01T00:00:00Z",
            },
            {
                "id": 3,
                "head_sha": "b" * 40,
                "event": "pull_request",
                "run_attempt": 1,
                "created_at": "2026-01-02T00:00:00Z",
            },
        ]
        self.assertEqual(
            select_exact_run(runs, head_sha="a" * 40, expected_event="pull_request")[
                "id"
            ],
            2,
        )

    def test_required_job_failure_is_not_reinterpreted(self):
        names = (
            "Engineering strong sandbox (source-head)",
            "control.engineering product caller (source-head)",
            "Engineering strong sandbox (base-merge)",
            "control.engineering product caller (base-merge)",
            "control.engineering dual-lane product evidence",
        )
        jobs = [
            {"id": index, "name": name, "status": "completed", "conclusion": "success"}
            for index, name in enumerate(names)
        ]
        self.assertEqual(
            len(verify_required_jobs(jobs, pull_request=True)["requiredJobs"]), 5
        )
        jobs[-1]["conclusion"] = "failure"
        with self.assertRaisesRegex(ValueError, "workflow_required_job_not_success"):
            verify_required_jobs(jobs, pull_request=True)

    def reader(self, *, status="completed", conclusion="success"):
        run = {
            "id": 7,
            "head_sha": "a" * 40,
            "event": "push",
            "run_attempt": 2,
            "created_at": "2026-01-01T00:00:00Z",
            "status": status,
            "conclusion": conclusion,
        }
        reader = Mock(repository="owner/repository")
        reader.runs.return_value = [run]
        reader.jobs.return_value = [
            {"id": i, "name": name, "status": "completed", "conclusion": "success"}
            for i, name in enumerate(
                (
                    "Engineering strong sandbox (source-head)",
                    "control.engineering product caller (source-head)",
                ),
                1,
            )
        ]
        return reader, run

    def test_whole_run_must_finish_before_successful_jobs_can_certify_it(self):
        reader, _ = self.reader(status="in_progress", conclusion=None)
        with (
            patch(
                "control_engineering_v2.workflow_gate.time.monotonic",
                side_effect=[0, 1, 2, 11],
            ),
            patch("control_engineering_v2.workflow_gate.time.sleep"),
            self.assertRaisesRegex(ValueError, "workflow_observation_timeout"),
        ):
            observe_workflow(
                reader, head_sha="a" * 40, pull_request=False, timeout_seconds=10
            )
        reader.jobs.assert_not_called()

    def test_completed_failure_rejects_and_completed_success_binds_exact_attempt(self):
        reader, run = self.reader(conclusion="failure")
        with self.assertRaisesRegex(ValueError, "workflow_run_not_success"):
            observe_workflow(reader, head_sha="a" * 40, pull_request=False)
        reader.jobs.assert_not_called()
        run["conclusion"] = "success"
        result = observe_workflow(reader, head_sha="a" * 40, pull_request=False)
        reader.jobs.assert_called_once_with(7, 2)
        self.assertEqual(
            {
                k: result[k]
                for k in ("runId", "runAttempt", "runStatus", "runConclusion")
            },
            {
                "runId": 7,
                "runAttempt": 2,
                "runStatus": "completed",
                "runConclusion": "success",
            },
        )
        self.assertFalse(result["mergeAuthority"])

    def test_newer_attempt_during_readback_is_not_certified(self):
        reader, run = self.reader()
        newer = {**run, "run_attempt": 3, "status": "in_progress", "conclusion": None}
        reader.runs.side_effect = [[run], [newer]]
        with (
            patch(
                "control_engineering_v2.workflow_gate.time.monotonic",
                side_effect=[0, 1, 2, 11],
            ),
            patch("control_engineering_v2.workflow_gate.time.sleep"),
            self.assertRaisesRegex(
                ValueError, "workflow_run_changed_during_observation"
            ),
        ):
            observe_workflow(
                reader, head_sha="a" * 40, pull_request=False, timeout_seconds=10
            )

    def test_duplicate_required_job_name_is_ambiguous(self):
        reader, _ = self.reader()
        jobs = reader.jobs.return_value
        with self.assertRaisesRegex(ValueError, "workflow_duplicate_job_name"):
            verify_required_jobs([*jobs, {**jobs[0], "id": 9}], pull_request=False)

    def test_attempt_jobs_read_all_pages_and_reject_incomplete_results(self):
        reader = GitHubActionsReader("owner/repository", "unused-local-fixture")
        first = [{"id": i} for i in range(1, 101)]
        reader._json = Mock(
            side_effect=[
                {"total_count": 101, "jobs": first},
                {"total_count": 101, "jobs": [{"id": 101}]},
            ]
        )
        self.assertEqual(len(reader.jobs(7, 2)), 101)
        self.assertEqual(
            reader._json.call_args_list[1].args[0],
            "/repos/owner/repository/actions/runs/7/attempts/2/jobs?per_page=100&page=2",
        )
        reader._json = Mock(return_value={"total_count": 2, "jobs": [{"id": 1}]})
        with self.assertRaisesRegex(ValueError, "github_pagination_incomplete"):
            reader.jobs(7, 2)


if __name__ == "__main__":
    unittest.main()
