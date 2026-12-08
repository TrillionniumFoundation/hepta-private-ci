#!/usr/bin/python3
"""Exercise source-bound native role admission without allocating a new budget."""

from datetime import datetime, timezone
import copy
import json
import os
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
                    "status": "in_progress" if role == "build" else "queued",
                    "conclusion": None,
                    "runner_id": index + 10 if role == "build" else 0,
                    "runner_name": "native-builder" if role == "build" else "",
                    "started_at": datetime.fromtimestamp(
                        950, tz=timezone.utc
                    ).isoformat(),
                    "steps": [],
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

    def test_build_starts_without_reserving_queued_downstream_runners(self):
        self.assertTrue(coordination.ready(self.jobs, "amd64", 1000))
        # GitHub may omit jobs blocked on needs until they are runnable.
        self.assertTrue(coordination.ready(self.jobs[:1], "amd64", 1000))
        for role in ("publish", "consume"):
            jobs = copy.deepcopy(self.jobs)
            coordination.role_job(jobs, role, "amd64").update(
                status="in_progress", runner_id=99, runner_name="allocated-runner"
            )
            with (
                self.subTest(role=role),
                self.assertRaisesRegex(
                    RuntimeError, "downstream role started or ended before"
                ),
            ):
                coordination.ready(jobs, "amd64", 1000)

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

    def test_other_architecture_cannot_supply_current_native_builder(self):
        self.jobs[0]["name"] = coordination.ROLE_NAMES["build"] + " (arm64)"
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
                patch.dict(os.environ, {"GITHUB_JOB": "build_amd64"}),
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

    def test_build_admission_keeps_exact_original_fifty_five_second_window(self):
        self.assertTrue(coordination.ready(self.jobs, "amd64", 1005))
        with self.assertRaisesRegex(RuntimeError, "original image budget"):
            coordination.ready(self.jobs, "amd64", 1005.001)
        with self.assertRaisesRegex(RuntimeError, "clock is ahead"):
            coordination.ready(self.jobs, "amd64", 949)

    def test_unallocated_or_completed_current_build_cannot_start_image(self):
        for change in ({"runner_id": 0}, {"status": "queued"}):
            jobs = copy.deepcopy(self.jobs)
            jobs[0].update(change)
            with self.subTest(change=change):
                self.assertFalse(coordination.ready(jobs, "amd64", 1000))
        self.jobs[0]["status"] = "completed"
        with self.assertRaisesRegex(RuntimeError, "ended before"):
            coordination.ready(self.jobs, "amd64", 1000)

    def test_sequenced_build_receipt_does_not_claim_downstream_reservation(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = Path(temporary) / "coordination" / "receipt.json"
            api = Mock()
            api.jobs.return_value = self.jobs[:1]
            with (
                patch.object(
                    sys, "argv", ["rendezvous.py", "build", "amd64", str(evidence)]
                ),
                patch.dict(os.environ, {"GITHUB_JOB": "build_amd64"}),
                patch.object(coordination, "identity", return_value=self.context),
                patch.object(coordination, "Actions", return_value=api),
                patch.object(coordination.time, "time", return_value=1000),
            ):
                self.assertEqual(coordination.main(), 0)
            result = json.loads(evidence.read_bytes())
            self.assertEqual(
                result["status"], "native-build-admitted-with-original-budget"
            )
            self.assertFalse(result["downstream_runner_reservation_claimed"])
            self.assertFalse(result["image_deadline_created"])
            self.assertFalse(result["registry_write_attempted"])
            self.assertEqual(result["job_timeout_seconds"], 1260)
            self.assertEqual(result["original_image_budget_seconds"], 1200)
            self.assertEqual(len(result["jobs"]), 1)
            api.artifacts.assert_not_called()

    def test_other_job_role_or_architecture_cannot_borrow_build_admission(self):
        for job in ("build", "build_arm64", "publish_amd64", "consume_amd64", ""):
            with self.subTest(job=job), tempfile.TemporaryDirectory() as temporary:
                evidence = Path(temporary) / "coordination" / "receipt.json"
                api = Mock()
                with (
                    patch.object(
                        sys, "argv", ["rendezvous.py", "build", "amd64", str(evidence)]
                    ),
                    patch.dict(os.environ, {"GITHUB_JOB": job}),
                    patch.object(coordination, "identity", return_value=self.context),
                    patch.object(coordination, "Actions", return_value=api),
                ):
                    self.assertEqual(coordination.main(), 1)
                observed = json.loads(evidence.read_bytes())
                self.assertIn(
                    "exact architecture-specific job role",
                    observed["exception"]["message"],
                )
                self.assertFalse(observed["image_deadline_created"])
                api.jobs.assert_not_called()

    def test_sequenced_publish_and_consume_require_completed_exact_producers(self):
        for role in ("publish", "consume"):
            with self.subTest(role=role), tempfile.TemporaryDirectory() as temporary:
                jobs = copy.deepcopy(self.jobs)
                jobs[0].update(status="completed", conclusion="success")
                current = coordination.role_job(jobs, role, "amd64")
                current.update(
                    status="in_progress", runner_id=88, runner_name="current-runner"
                )
                artifacts = copy.deepcopy(self.artifacts)
                if role == "consume":
                    coordination.role_job(jobs, "publish", "amd64").update(
                        status="completed",
                        conclusion="success",
                        runner_id=77,
                        runner_name="publisher",
                    )
                    artifacts.append(
                        {
                            **artifacts[0],
                            "id": 2,
                            "name": coordination.artifact_name(
                                "publish", "amd64", self.context
                            ),
                        }
                    )
                api = Mock()
                api.jobs.return_value = jobs
                api.artifacts.return_value = artifacts
                evidence = Path(temporary) / "coordination" / "receipt.json"
                with (
                    patch.object(
                        sys, "argv", ["rendezvous.py", role, "amd64", str(evidence)]
                    ),
                    patch.dict(os.environ, {"GITHUB_JOB": role + "_amd64"}),
                    patch.object(coordination, "identity", return_value=self.context),
                    patch.object(coordination, "Actions", return_value=api),
                    patch.object(coordination.time, "time", return_value=1000),
                ):
                    self.assertEqual(coordination.main(), 0)
                self.assertEqual(
                    json.loads(evidence.read_bytes())["status"], "exact-artifacts-ready"
                )

    def test_downstream_unknown_or_contradictory_allocation_is_rejected(self):
        unknown = object()
        changes = (
            ("runner_id", None),
            ("runner_id", False),
            ("runner_id", "0"),
            ("runner_id", unknown),
            ("runner_name", None),
            ("runner_name", "allocated-runner"),
            ("runner_name", unknown),
            ("steps", None),
            ("steps", {}),
            ("steps", [{"name": "started", "status": "in_progress"}]),
            ("steps", unknown),
            ("status", None),
            ("status", unknown),
        )
        for role in ("publish", "consume"):
            for key, value in changes:
                jobs = copy.deepcopy(self.jobs)
                job = coordination.role_job(jobs, role, "amd64")
                if value is unknown:
                    job.pop(key)
                else:
                    job[key] = value
                with (
                    self.subTest(role=role, key=key, value=repr(value)),
                    self.assertRaisesRegex(
                        RuntimeError, "downstream role started or ended before"
                    ),
                ):
                    coordination.ready(jobs, "amd64", 1000)

    def test_all_supported_unallocated_queue_states_keep_original_budget(self):
        for status in ("queued", "pending", "waiting"):
            jobs = copy.deepcopy(self.jobs)
            for job in jobs[1:]:
                job["status"] = status
            with self.subTest(status=status):
                self.assertTrue(coordination.ready(jobs, "amd64", 1000))
                with self.assertRaisesRegex(RuntimeError, "original image budget"):
                    coordination.ready(jobs, "amd64", 1006)

    def test_main_coordination_requires_manual_exact_workflow_ref(self):
        environment = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": coordination.REPOSITORY,
            "GITHUB_REF": coordination.DISPATCH_BRANCH,
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_WORKFLOW_REF": coordination.REPOSITORY
            + "/"
            + coordination.WORKFLOW
            + "@"
            + coordination.DISPATCH_BRANCH,
            "GITHUB_RUN_ID": "123",
            "GITHUB_RUN_ATTEMPT": "2",
            "GITHUB_SHA": "1" * 40,
        }
        self.assertEqual(coordination.identity(environment), self.context)
        for change in (
            {"GITHUB_EVENT_NAME": "push"},
            {"GITHUB_EVENT_NAME": "pull_request"},
            {"GITHUB_WORKFLOW_REF": environment["GITHUB_WORKFLOW_REF"] + "-other"},
        ):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                coordination.identity({**environment, **change})

    def test_builder_unknown_or_invalid_allocation_cannot_start_image(self):
        unknown = object()
        changes = (
            ("runner_id", None),
            ("runner_id", False),
            ("runner_id", True),
            ("runner_id", "10"),
            ("runner_id", -1),
            ("runner_id", unknown),
            ("runner_name", None),
            ("runner_name", ""),
            ("runner_name", 10),
            ("runner_name", unknown),
            ("steps", None),
            ("steps", {}),
            ("steps", unknown),
        )
        for key, value in changes:
            jobs = copy.deepcopy(self.jobs)
            if value is unknown:
                jobs[0].pop(key)
            else:
                jobs[0][key] = value
            with self.subTest(key=key, value=repr(value)):
                self.assertFalse(coordination.ready(jobs, "amd64", 1000))


if __name__ == "__main__":
    unittest.main(verbosity=2)
