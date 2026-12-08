#!/usr/bin/python3
"""Prove private-package and activation failures fence actual publisher calls."""

import hashlib
import io
import json
import os
from contextlib import contextmanager
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build
import guard_tests
import registry_flow as flow
from package_metadata import METADATA_URL, PackageMetadata, validate_package_metadata


def package(visibility="private"):
    return {
        "id": 17,
        "name": "hepta-rbe-openssh",
        "package_type": "container",
        "visibility": visibility,
        "owner": {"login": "TrillionniumFoundation"},
        "repository": {"full_name": flow.REPOSITORY},
    }


class MetadataTests(unittest.TestCase):
    def test_private_package_is_bound_to_exact_repository_and_id(self):
        result = validate_package_metadata(200, package(), allow_missing=False)
        self.assertEqual(result["state"], "private")
        self.assertEqual(result["package_id"], 17)
        self.assertTrue(result["visibility_confirmed"])
        for change in (
            {"visibility": "public"},
            {"visibility": "internal"},
            {"name": "different"},
            {"owner": {"login": "someone"}},
            {"repository": None},
            {"repository": {"full_name": "someone/else"}},
            {"id": True},
            {"id": 0},
        ):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                validate_package_metadata(
                    200, {**package(), **change}, allow_missing=False
                )

    def test_first_publication_404_is_unconfirmed_and_reader_rejects_it(self):
        result = validate_package_metadata(
            404, {"message": "Package not found."}, allow_missing=True
        )
        self.assertEqual(result["state"], "not-found")
        self.assertFalse(result["visibility_confirmed"])
        with self.assertRaises(RuntimeError):
            validate_package_metadata(
                404, {"message": "Package not found."}, allow_missing=False
            )

    def test_authorization_failure_or_redirect_never_means_new_private_package(self):
        for status in (301, 307, 401, 403, 429, 500):
            with self.subTest(status=status), self.assertRaises(RuntimeError):
                validate_package_metadata(
                    status, {"message": "Not Found"}, allow_missing=True
                )
        with self.assertRaises(RuntimeError):
            validate_package_metadata(
                404, {"message": "Unknown upstream error"}, allow_missing=True
            )

    def test_http_metadata_check_never_retains_its_authorization_value(self):
        token = "synthetic-package-test-token-never-retain"
        attempt = SimpleNamespace(state={}, remaining=lambda: 60)
        response = io.BytesIO(json.dumps(package()).encode())
        response.status, response.headers = 200, {}
        opener = Mock()
        opener.open.return_value = response
        with (
            patch.dict(os.environ, {"GITHUB_TOKEN": token}),
            patch("package_metadata.urllib.request.build_opener", return_value=opener),
        ):
            result = PackageMetadata(attempt).read(
                purpose="fixture", allow_missing=False
            )
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, METADATA_URL)
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer " + token)
        self.assertTrue(result["visibility_confirmed"])
        self.assertNotIn(token, json.dumps(attempt.state))
        self.assertNotIn("Authorization", json.dumps(attempt.state))

    def test_post_publication_404_cannot_be_a_success_receipt(self):
        attempt = SimpleNamespace(state={}, remaining=lambda: 60)
        metadata = PackageMetadata(attempt)
        metadata.read = Mock(
            return_value={"state": "not-found", "visibility_confirmed": False}
        )
        with (
            patch("package_metadata.time.sleep"),
            self.assertRaisesRegex(RuntimeError, "not confirmed"),
        ):
            metadata.confirm_after_publication()
        self.assertEqual(metadata.read.call_count, 3)


class PublicationBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.attempt = SimpleNamespace(
            root=self.root, state={}, arch="amd64", remaining=lambda: 60, run=Mock()
        )
        self.identity = {
            "kind": "github-workflow",
            "repository": flow.REPOSITORY,
            "github_commit": "1" * 40,
            "github_run_id": "123",
            "github_run_attempt": "1",
        }
        self.config_digest = "sha256:" + "b" * 64
        self.manifest = {"config": {"digest": self.config_digest}, "layers": []}
        self.raw = json.dumps(self.manifest).encode()
        self.digest = "sha256:" + hashlib.sha256(self.raw).hexdigest()
        (self.root / "platform-manifest.json").write_bytes(self.raw)
        self.qualification = {
            "platform_manifest": {"digest": self.digest},
            "image_config_digest": self.config_digest,
            "deadline_unix": 2200,
        }

    def test_existing_public_package_stops_before_any_registry_operation(self):
        with (
            patch.object(flow, "PackageMetadata") as metadata,
            patch.object(flow, "Registry") as registry,
        ):
            metadata.return_value.read.side_effect = lambda **kwargs: (
                validate_package_metadata(
                    200, package("public"), allow_missing=kwargs["allow_missing"]
                )
            )
            with self.assertRaisesRegex(RuntimeError, "not private"):
                flow.publish(self.attempt, self.qualification, self.identity)
            registry.assert_not_called()
        self.assertNotIn("registry_write_attempted", self.attempt.state)

    def test_first_publish_requires_real_post_publication_private_check(self):
        with (
            patch.object(flow, "PackageMetadata") as metadata,
            patch.object(flow, "Registry") as registry,
        ):
            metadata.return_value.read.return_value = {
                "state": "not-found",
                "visibility_confirmed": False,
            }
            metadata.return_value.confirm_after_publication.side_effect = RuntimeError(
                "private visibility not confirmed"
            )
            registry.return_value.prefix = (
                "/v2/trillionniumfoundation/hepta-rbe-openssh/"
            )
            registry.return_value.manifest.side_effect = [
                None,
                None,
                self.raw,
                self.raw,
            ]
            registry.return_value.request.return_value = (
                201,
                {"docker-content-digest": self.digest},
                b"",
            )
            with self.assertRaisesRegex(RuntimeError, "not confirmed"):
                flow.publish(self.attempt, self.qualification, self.identity)
        self.assertTrue(self.attempt.state["registry_publication_confirmed"])
        self.assertFalse((self.root / "published-manifest.json").exists())

    def test_success_receipt_contains_observed_package_identity(self):
        actual = validate_package_metadata(200, package(), allow_missing=False)
        with (
            patch.object(flow, "PackageMetadata") as metadata,
            patch.object(flow, "Registry") as registry,
        ):
            metadata.return_value.read.return_value = actual
            metadata.return_value.confirm_after_publication.return_value = actual
            registry.return_value.manifest.return_value = self.raw
            result = flow.publish(self.attempt, self.qualification, self.identity)
        receipt = json.loads((self.root / "published-manifest.json").read_bytes())
        self.assertEqual(result, "published-private-not-original-tests-qualified")
        self.assertEqual(receipt["package"], actual)
        self.assertTrue(receipt["private_metadata_confirmed"])

    def test_independent_reader_checks_private_metadata_before_registry_pull(self):
        actual = validate_package_metadata(200, package(), allow_missing=False)
        publication = {
            "schema": "hepta.rbe-new-baseline.private-publication.v1",
            "identity": self.identity,
            "architecture": "amd64",
            "manifest_digest": self.digest,
            "config_digest": self.config_digest,
            "image": flow.REFERENCE + "@" + self.digest,
            "deadline_unix": 2200,
            "registry_publication_confirmed": True,
            "package_visibility_changed": False,
            "package_acl_changed": False,
            "private_metadata_confirmed": True,
            "package": actual,
        }
        (self.root / "published-manifest.json").write_text(json.dumps(publication))
        with (
            patch.object(flow, "PackageMetadata") as metadata,
            patch.object(flow, "Registry") as registry,
        ):
            metadata.return_value.read.side_effect = lambda **kwargs: (
                validate_package_metadata(
                    200, package("public"), allow_missing=kwargs["allow_missing"]
                )
            )
            with self.assertRaisesRegex(RuntimeError, "not private"):
                flow.consume(self.attempt, self.qualification, self.identity, self.root)
            registry.assert_not_called()
        self.attempt.run.assert_not_called()


class HandoffEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.input = self.root / "build"
        self.input.mkdir()
        self.output = self.root / "publication"
        fixture = guard_tests.PublicationHandoffTests()
        fixture.setUp()
        self.receipt = fixture.receipt
        self.qualification = fixture.qualification
        self.event = self.root / "event.json"
        self.event.write_text(
            json.dumps({"ref": flow.BRANCH, "after": "1" * 40, "deleted": False})
        )
        self.environment = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": flow.REPOSITORY,
            "GITHUB_REF": flow.BRANCH,
            "GITHUB_SHA": "1" * 40,
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_EVENT_PATH": str(self.event),
        }

    def reject_handoff(self, now):
        (self.input / "receipt.json").write_text(json.dumps(self.receipt))
        (self.input / "qualification.json").write_text(json.dumps(self.qualification))
        argv = [
            "registry_flow.py",
            "publish",
            "amd64",
            str(self.input),
            str(self.output),
        ]
        with (
            patch.dict(os.environ, self.environment, clear=True),
            patch.object(sys, "argv", argv),
            patch.object(flow.time, "time", return_value=now),
            patch.object(flow, "Attempt") as attempt,
            patch.object(flow, "Registry") as registry,
        ):
            self.assertEqual(flow.main(), 1)
        attempt.assert_not_called()
        registry.assert_not_called()
        observed = json.loads((self.output / "receipt.json").read_bytes())
        self.assertEqual(observed["status"], "failed-not-qualified")
        self.assertEqual(observed["phase"], "handoff-validation")
        self.assertEqual(observed["commands"], [])
        self.assertEqual(
            observed["state"],
            {
                "mode": "publish",
                "registry_write_attempted": False,
                "registry_publication_confirmed": False,
                "private_pull_confirmed": False,
            },
        )
        self.assertEqual(
            json.loads((self.input / "receipt.json").read_bytes()), self.receipt
        )
        return observed

    def test_queue_expiry_retains_failed_receipt_without_new_deadline(self):
        observed = self.reject_handoff(2201)
        self.assertIn("deadline exhausted", observed["exception"]["message"])
        self.assertIsNone(observed["deadline_unix"])

    def test_unconfirmed_terminal_build_retains_failed_receipt(self):
        self.receipt["commands"][0]["terminal_confirmed"] = False
        observed = self.reject_handoff(1500)
        self.assertIn("incomplete terminal", observed["exception"]["message"])


class PublisherHostTests(unittest.TestCase):
    @contextmanager
    def attempt(self, mode="publish", arch="arm64", host="x86_64", system="linux"):
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch.dict(os.environ, {"GITHUB_JOB": mode + "_" + arch}),
            patch.object(build.platform, "machine", return_value=host),
            patch.object(build.sys, "platform", system),
            patch.object(build.time, "time", return_value=1000),
            patch.object(build.time, "monotonic", return_value=500),
        ):
            yield flow.registry_attempt(
                mode,
                arch,
                Path(temporary) / "evidence",
                seconds=100,
                deadline_unix=1050,
            )

    def test_arm_publication_records_amd64_host_without_resetting_deadline(self):
        with self.attempt() as attempt:
            self.assertEqual(attempt.deadline_unix, 1050)
            self.assertEqual(attempt.remaining(cleanup=True), 50)
            self.assertEqual(
                flow.execution_identity(attempt),
                {
                    "host_os": "linux",
                    "host_architecture": "amd64",
                    "artifact_architecture": "arm64",
                    "bytes_only_cross_arch_publication": True,
                },
            )

    def test_arm_native_publication_preserves_deadline_and_truthful_identity(self):
        with self.attempt(host="aarch64") as attempt:
            self.assertEqual(attempt.deadline_unix, 1050)
            self.assertEqual(attempt.remaining(cleanup=True), 50)
            self.assertEqual(
                flow.execution_identity(attempt),
                {
                    "host_os": "linux",
                    "host_architecture": "arm64",
                    "artifact_architecture": "arm64",
                    "bytes_only_cross_arch_publication": False,
                },
            )

    def test_arm_publication_rejects_unsupported_native_hosts(self):
        for host, system in (
            ("riscv64", "linux"),
            ("armv7l", "linux"),
            ("aarch64", "darwin"),
            ("aarch64", "win32"),
        ):
            with (
                self.subTest(host=host, system=system),
                self.assertRaisesRegex(RuntimeError, "native Linux architecture"),
            ):
                with self.attempt(host=host, system=system):
                    self.fail("unsupported publication host was admitted")

    def test_original_native_paths_still_require_matching_hosts(self):
        for mode, arch, host in (
            ("publish", "amd64", "x86_64"),
            ("consume", "amd64", "x86_64"),
            ("consume", "arm64", "aarch64"),
        ):
            with (
                self.subTest(mode=mode, arch=arch),
                self.attempt(mode, arch, host) as attempt,
            ):
                self.assertFalse(attempt.bytes_only_publication)
                self.assertEqual(attempt.host_arch, arch)

    def test_arm_consumer_cannot_borrow_amd64_publication_mode(self):
        with self.assertRaisesRegex(RuntimeError, "native Linux architecture"):
            with self.attempt("consume"):
                self.fail("cross-architecture consumer was admitted")

    def test_native_builder_still_rejects_arm_image_on_amd64(self):
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch.object(build.platform, "machine", return_value="x86_64"),
            patch.object(build.sys, "platform", "linux"),
            self.assertRaisesRegex(RuntimeError, "native Linux architecture"),
        ):
            build.Attempt("arm64", Path(temporary) / "evidence")

    def test_publication_exception_requires_exact_host_and_role(self):
        for host, system in (
            ("aarch64", "linux"),
            ("x86_64", "darwin"),
            ("x86_64", "win32"),
        ):
            with (
                self.subTest(host=host, system=system),
                self.assertRaisesRegex(RuntimeError, "Linux AMD64 publisher role"),
            ):
                with (
                    tempfile.TemporaryDirectory() as temporary,
                    patch.dict(os.environ, {"GITHUB_JOB": "publish_arm64"}),
                    patch.object(build.platform, "machine", return_value=host),
                    patch.object(build.sys, "platform", system),
                ):
                    build.Attempt(
                        "arm64",
                        Path(temporary) / "evidence",
                        bytes_only_publication=True,
                    )
        for role in (
            "build",
            "consume",
            "",
            "publish",
            "publish_amd64",
            "build_arm64",
            "consume_arm64",
        ):
            with (
                tempfile.TemporaryDirectory() as temporary,
                patch.dict(os.environ, {"GITHUB_JOB": role}),
                patch.object(build.platform, "machine", return_value="x86_64"),
                patch.object(build.sys, "platform", "linux"),
                self.subTest(role=role),
                self.assertRaisesRegex(RuntimeError, "Linux AMD64 publisher role"),
            ):
                build.Attempt(
                    "arm64", Path(temporary) / "evidence", bytes_only_publication=True
                )

    def test_publication_object_cannot_execute_build_or_consume(self):
        with self.attempt() as attempt:
            with patch.object(attempt, "source_identity") as source:
                with self.assertRaisesRegex(RuntimeError, "cannot build"):
                    attempt.build()
                source.assert_not_called()
            with patch.object(flow, "read_json") as read:
                with self.assertRaisesRegex(RuntimeError, "independent consumption"):
                    flow.consume(attempt, {}, {}, Path("unused"))
                read.assert_not_called()

    def test_publication_commands_cannot_execute_image_or_other_programs(self):
        with (
            self.attempt() as attempt,
            patch.object(build.subprocess, "Popen") as child,
        ):
            for argv in (
                ["docker", "pull", "image"],
                ["docker", "run", "image"],
                ["python3", "build.py"],
                ["/usr/bin/ssh-keygen", "-h"],
                ["git", "checkout", "main"],
            ):
                with (
                    self.subTest(argv=argv),
                    self.assertRaisesRegex(RuntimeError, "source identity commands"),
                ):
                    attempt.run(argv)
            child.assert_not_called()
            self.assertEqual(attempt.commands, [])

    def test_publication_still_captures_terminal_git_identity_commands(self):
        with (
            self.attempt() as attempt,
            patch.object(build.subprocess, "Popen") as child,
        ):
            child.return_value.wait.return_value = 0
            for argv in (
                ["git", "rev-parse", "HEAD"],
                ["git", "status", "--porcelain=v1"],
                ["git", "rev-parse", "HEAD^{tree}"],
            ):
                self.assertEqual(attempt.run(argv), b"")
            self.assertEqual(child.call_count, 3)
            self.assertTrue(
                all(
                    item["terminal_confirmed"] and item["capture_complete"]
                    for item in attempt.commands
                )
            )

    def test_build_role_cannot_use_registry_attempt_factory(self):
        with patch.object(flow, "Attempt") as attempt:
            with self.assertRaisesRegex(RuntimeError, "invalid publication role"):
                flow.registry_attempt(
                    "build", "arm64", Path("unused"), seconds=1, deadline_unix=1
                )
            attempt.assert_not_called()


class ActivationTests(unittest.TestCase):
    def setUp(self):
        self.environment = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": flow.REPOSITORY,
            "GITHUB_REF": flow.BRANCH,
            "GITHUB_SHA": "1" * 40,
            "GITHUB_EVENT_NAME": "push",
        }
        self.event = {"ref": flow.BRANCH, "after": "1" * 40, "deleted": False}

    def test_exact_dedicated_branch_push_needs_no_dispatch_registration(self):
        flow.validate_activation(self.environment, self.event)

    def test_other_branch_deleted_ref_or_wrong_commit_cannot_publish(self):
        for change in (
            {"ref": "refs/heads/main"},
            {"ref": "refs/heads/hia-new"},
            {"ref": "refs/heads/codex/rbe-baseline-v2-20261205"},
            {"after": "2" * 40},
            {"deleted": True},
        ):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                flow.validate_activation(self.environment, {**self.event, **change})
        for change in (
            {"GITHUB_REF": "refs/heads/main"},
            {"GITHUB_REF": "refs/heads/codex/rbe-baseline-v2-20261205"},
            {"GITHUB_REPOSITORY": "someone/else"},
            {"GITHUB_ACTIONS": "false"},
            {"GITHUB_EVENT_NAME": "pull_request"},
        ):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                flow.validate_activation({**self.environment, **change}, self.event)

    def test_optional_dispatch_requires_explicit_private_opt_in_for_exact_sha(self):
        environment = {**self.environment, "GITHUB_EVENT_NAME": "workflow_dispatch"}
        event = {"inputs": {"source_sha": "1" * 40, "publish_private": "true"}}
        flow.validate_activation(environment, event)
        for change in ({"publish_private": "false"}, {"source_sha": "2" * 40}):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                flow.validate_activation(
                    environment, {"inputs": {**event["inputs"], **change}}
                )

    def test_main_manual_publication_requires_private_opt_in_for_exact_sha(self):
        environment = {
            **self.environment,
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
        }
        event = {"inputs": {"source_sha": "1" * 40, "publish_private": "true"}}
        flow.validate_activation(environment, event)
        for change in (
            {"publish_private": "false"},
            {"publish_private": False},
            {"source_sha": "2" * 40},
        ):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                flow.validate_activation(
                    environment, {"inputs": {**event["inputs"], **change}}
                )
        with self.assertRaises(RuntimeError):
            flow.validate_activation(
                {**environment, "GITHUB_EVENT_NAME": "push"}, self.event
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
