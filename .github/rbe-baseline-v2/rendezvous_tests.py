#!/usr/bin/python3
"""Exercise source-bound native role admission without allocating a new budget."""

from datetime import datetime, timezone
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rendezvous as coordination


class CoordinationTests(unittest.TestCase):
    def setUp(self):
        self.context = {"source_sha": "1" * 40, "run_id": "123", "attempt": "2"}
        self.jobs = []
        for index, role in enumerate(coordination.ROLE_NAMES):
            self.jobs.append(
                {
                    "id": index + 1,
                    "name": coordination.ROLE_NAMES[role] + " (amd64)",
                    "status": "in_progress",
                    "conclusion": None,
                    "runner_id": index + 10,
                    "started_at": datetime.fromtimestamp(
                        950, tz=timezone.utc
                    ).isoformat(),
                    "steps": (
                        [
                            {
                                "name": coordination.WAIT_STEPS[role],
                                "status": "in_progress",
                            }
                        ]
                        if role != "build"
                        else []
                    ),
                }
            )
        self.artifacts = [
            {
                "id": 1,
                "name": coordination.artifact_name("build", "amd64", self.context),
                "expired": False,
                "size_in_bytes": 42,
            }
        ]

    def test_build_starts_only_when_each_isolated_role_is_waiting(self):
        self.assertTrue(coordination.ready(self.jobs, "amd64", 1000))
        for role in ("publish", "consume"):
            for change in (
                {"status": "queued", "runner_id": 0},
                {"steps": []},
                {"steps": [{"name": "Checkout", "status": "in_progress"}]},
            ):
                jobs = copy.deepcopy(self.jobs)
                coordination.role_job(jobs, role, "amd64").update(change)
                with self.subTest(role=role, change=change):
                    self.assertFalse(coordination.ready(jobs, "amd64", 1000))

    def test_waiting_longer_cannot_reset_existing_job_deadlines(self):
        with self.assertRaisesRegex(RuntimeError, "original image budget"):
            coordination.ready(self.jobs, "amd64", 1006)
        self.assertTrue(coordination.ready(self.jobs, "amd64", 1000))

    def test_terminal_or_duplicate_reader_cannot_reserve_build(self):
        jobs = copy.deepcopy(self.jobs)
        coordination.role_job(jobs, "consume", "amd64")["status"] = "completed"
        with self.assertRaisesRegex(RuntimeError, "ended before"):
            coordination.ready(jobs, "amd64", 1000)
        with self.assertRaisesRegex(RuntimeError, "ambiguous"):
            coordination.ready(self.jobs + [self.jobs[-1]], "amd64", 1000)

    def test_artifact_cannot_replace_successful_producer(self):
        self.assertFalse(
            coordination.available(
                self.jobs, self.artifacts, "build", "amd64", self.context
            )
        )
        self.jobs[0].update(status="completed", conclusion="failure")
        with self.assertRaisesRegex(RuntimeError, "did not succeed"):
            coordination.available(
                self.jobs, self.artifacts, "build", "amd64", self.context
            )

    def test_successful_producer_requires_exact_live_artifact(self):
        self.jobs[0].update(status="completed", conclusion="success")
        self.assertTrue(
            coordination.available(
                self.jobs, self.artifacts, "build", "amd64", self.context
            )
        )
        for context in (
            {**self.context, "attempt": "1"},
            {**self.context, "source_sha": "2" * 40},
            {**self.context, "run_id": "124"},
        ):
            with self.subTest(context=context):
                self.assertFalse(
                    coordination.available(
                        self.jobs, self.artifacts, "build", "amd64", context
                    )
                )
        self.artifacts[0]["expired"] = True
        with self.assertRaisesRegex(RuntimeError, "not available"):
            coordination.available(
                self.jobs, self.artifacts, "build", "amd64", self.context
            )

    def test_duplicate_artifact_is_not_arbitrarily_selected(self):
        self.jobs[0].update(status="completed", conclusion="success")
        with self.assertRaisesRegex(RuntimeError, "ambiguous"):
            coordination.available(
                self.jobs, self.artifacts * 2, "build", "amd64", self.context
            )

    def test_other_architecture_cannot_supply_ready_reader(self):
        self.jobs[-1]["name"] = coordination.ROLE_NAMES["consume"] + " (arm64)"
        self.assertFalse(coordination.ready(self.jobs, "amd64", 1000))

    def test_jobs_api_cannot_substitute_run_attempt_or_source(self):
        jobs = [
            {
                **job,
                "run_id": 123,
                "run_attempt": 2,
                "head_sha": "1" * 40,
            }
            for job in self.jobs
        ]
        api = object.__new__(coordination.Actions)
        api.context, api.attempt = self.context, "2"
        api.read = Mock(return_value={"total_count": len(jobs), "jobs": jobs})
        self.assertEqual(api.jobs(), jobs)
        api.read.assert_called_once_with("/attempts/2/jobs?per_page=100")
        for change in (
            {"run_id": 124},
            {"run_attempt": 1},
            {"head_sha": "2" * 40},
            {"head_sha": None},
        ):
            altered = copy.deepcopy(jobs)
            altered[0].update(change)
            api.read.return_value = {"total_count": len(altered), "jobs": altered}
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(RuntimeError, "source, run or attempt differs"),
            ):
                api.jobs()

    def test_preflight_failure_is_retained_and_creates_no_image_deadline(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = Path(temporary) / "coordination" / "receipt.json"
            api = Mock()
            api.jobs.return_value = self.jobs
            with (
                patch.object(
                    sys, "argv", ["rendezvous.py", "build", "amd64", str(evidence)]
                ),
                patch.object(coordination, "identity", return_value=self.context),
                patch.object(coordination, "Actions", return_value=api),
                patch.object(coordination.time, "time", return_value=1006),
            ):
                self.assertEqual(coordination.main(), 1)
            observed = json.loads(evidence.read_bytes())
            self.assertEqual(observed["status"], "failed-not-qualified")
            self.assertFalse(observed["image_deadline_created"])
            self.assertFalse(observed["registry_write_attempted"])
            self.assertIn("original image budget", observed["exception"]["message"])
            api.artifacts.assert_not_called()

    def test_other_repository_or_workflow_cannot_request_coordination(self):
        environment = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": coordination.REPOSITORY,
            "GITHUB_REF": coordination.BRANCH,
            "GITHUB_WORKFLOW_REF": coordination.REPOSITORY
            + "/"
            + coordination.WORKFLOW
            + "@"
            + coordination.BRANCH,
            "GITHUB_RUN_ID": "123",
            "GITHUB_RUN_ATTEMPT": "2",
            "GITHUB_SHA": "1" * 40,
        }
        self.assertEqual(coordination.identity(environment), self.context)
        for change in (
            {"GITHUB_REPOSITORY": "someone/else"},
            {"GITHUB_REF": "refs/heads/main"},
            {"GITHUB_REF": "refs/heads/hia"},
            {"GITHUB_REF": "refs/heads/codex/rbe-baseline-v2-20261205"},
            {"GITHUB_WORKFLOW_REF": "different"},
        ):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                coordination.identity({**environment, **change})


if __name__ == "__main__":
    unittest.main(verbosity=2)
