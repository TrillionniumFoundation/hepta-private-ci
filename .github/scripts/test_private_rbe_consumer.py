#!/usr/bin/env python3
"""Exercise consumer evidence and platform admission without remote execution."""

import base64
import copy
import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
import traceback
from unittest.mock import patch

import private_rbe_consumer as consumer
import test_buildbuddy_private_registry as credential_fixtures


def executions():
    rows = [
        {
            "mnemonic": "Rustc",
            "target_label": consumer.TARGETS[0],
            "command_args": ["rustc", "--target=" + consumer.TRIPLE],
        }
    ]
    for target in consumer.TARGETS:
        rows.append(
            {
                "target_label": target,
                "mnemonic": "TestRunner",
                "runner": "remote",
                "platform": {
                    "properties": [
                        {
                            "name": "container-image",
                            "value": "docker://" + consumer.IMAGE,
                        },
                        {"name": "Arch", "value": "arm64"},
                        {"name": "OSFamily", "value": "Linux"},
                    ]
                },
                "cache_hit": False,
                "exit_code": 0,
                "timeout_millis": 300000,
            }
        )
    return rows


def events():
    return [
        {
            "started": {
                "command": "test",
                "buildToolVersion": "9.0.0",
                "uuid": "12345678-1234-1234-1234-123456789012",
                "startTimeMillis": "2000",
            }
        },
        {"buildMetadata": {"metadata": {"COMMIT_SHA": "a" * 40}}},
        {"finished": {"exitCode": {"code": 0}}},
        *(
            {
                "id": {"testSummary": {"label": target}},
                "testSummary": {"overallStatus": "PASSED"},
            }
            for target in consumer.TARGETS
        ),
    ]


class ExecutionEvidenceTests(unittest.TestCase):
    def test_full_actual_platform_and_compiler_target_are_retained(self):
        rows = executions()
        result = consumer.execution_proof(iter(rows))
        self.assertEqual(set(result["operator_attempts"]), set(consumer.TARGETS))
        self.assertEqual(result["target_triples"], [consumer.TRIPLE])
        self.assertEqual(
            [len(value) for value in result["operator_attempts"].values()], [1, 1]
        )

    def test_local_cache_wrong_arch_or_wrong_image_cannot_qualify(self):
        for key, value in (
            ("runner", "linux-sandbox"),
            ("runner", "remote cache hit"),
            ("cache_hit", True),
        ):
            with self.subTest(key=key, value=value):
                rows = executions()
                rows[1][key] = value
                with self.assertRaises(ValueError):
                    consumer.execution_proof(rows)
        for key, value in (
            ("container-image", "docker://public.example/old"),
            ("Arch", "amd64"),
            ("OSFamily", "Windows"),
        ):
            rows = executions()
            for prop in rows[1]["platform"]["properties"]:
                if prop["name"] == key:
                    prop["value"] = value
            with self.subTest(property=key), self.assertRaises(ValueError):
                consumer.execution_proof(rows)

    def test_missing_target_foreign_repository_or_wrong_triple_is_rejected(self):
        rows = executions()
        rows[1]["target_label"] = "@foreign" + consumer.TARGETS[0]
        with self.assertRaises(ValueError):
            consumer.execution_proof(rows)
        with self.assertRaises(ValueError):
            consumer.execution_proof(executions()[:-1])
        rows = executions()
        rows[0]["command_args"] = ["rustc", "--target=x86_64-unknown-linux-gnu"]
        with self.assertRaises(ValueError):
            consumer.execution_proof(rows)

    def test_failed_attempt_is_preserved_when_original_retry_succeeds(self):
        rows = executions()
        failed = copy.deepcopy(rows[1])
        failed.update(exit_code=1, status="NON_ZERO_EXIT")
        rows.insert(1, failed)
        proof = consumer.execution_proof(rows)
        self.assertEqual(
            [
                row["exit_code"]
                for row in proof["operator_attempts"][consumer.TARGETS[0]]
            ],
            [1, 0],
        )

    def test_duplicate_properties_or_contradictory_proto_keys_fail(self):
        rows = executions()
        rows[1]["platform"]["properties"].append({"name": "Arch", "value": "arm64"})
        with self.assertRaises(ValueError):
            consumer.execution_proof(rows)
        rows = executions()
        rows[1]["cacheHit"] = True
        with self.assertRaises(ValueError):
            consumer.execution_proof(rows)

    def test_canonical_labels_and_camel_case_proto_json_are_supported(self):
        rows = executions()
        for row in rows:
            row["targetLabel"] = "@@" + row.pop("target_label")
            if "command_args" in row:
                row["commandArgs"] = row.pop("command_args")
            if "cache_hit" in row:
                row["cacheHit"] = row.pop("cache_hit")
        proof = consumer.execution_proof(rows)
        self.assertEqual(set(proof["operator_attempts"]), set(consumer.TARGETS))

    def test_full_roster_failure_or_incomplete_operator_summary_cannot_qualify(self):
        for mutate in (
            lambda rows: rows[2]["finished"]["exitCode"].update(code=1),
            lambda rows: rows.pop(),
            lambda rows: rows.append(copy.deepcopy(rows[3])),
            lambda rows: rows[3]["testSummary"].update(overallStatus="FAILED"),
        ):
            rows = events()
            mutate(rows)
            with self.assertRaises(ValueError):
                consumer.bep_proof(rows, "a" * 40, 1000)

    def test_original_flaky_result_remains_visible(self):
        rows = events()
        rows[3]["testSummary"]["overallStatus"] = "FLAKY"
        self.assertEqual(
            consumer.bep_proof(rows, "a" * 40, 1000)["operator_summaries"][
                consumer.TARGETS[0]
            ]["overallStatus"],
            "FLAKY",
        )

    def test_stale_invocation_wrong_source_or_missing_uuid_cannot_qualify(self):
        for mutate in (
            lambda rows: rows[0]["started"].update(startTimeMillis="999"),
            lambda rows: rows[0]["started"].pop("uuid"),
            lambda rows: rows[1]["buildMetadata"]["metadata"].update(
                COMMIT_SHA="b" * 40
            ),
        ):
            rows = events()
            mutate(rows)
            with self.assertRaises(ValueError):
                consumer.bep_proof(rows, "a" * 40, 1000)

    def test_real_credential_git_reads_force_no_lazy_fetch(self):
        fixture = credential_fixtures.PrivateRegistryWrapperTests(
            "test_private_file_and_sanitized_environment_live_only_inside_context"
        )
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        environment, _, _ = fixture.carrier_merge()
        environment["GIT_NO_LAZY_FETCH"] = "0"
        with patch.object(
            consumer.private_registry.subprocess,
            "run",
            wraps=consumer.private_registry.subprocess.run,
        ) as calls:
            with consumer.private_registry.credential_environment(
                ["test", "--config=ci-linux"], environment
            ) as child:
                self.assertEqual(child["GIT_NO_LAZY_FETCH"], "1")
        self.assertEqual(
            [call.args[0][1] for call in calls.call_args_list],
            ["rev-parse", "cat-file", "status"],
        )
        for call in calls.call_args_list:
            self.assertEqual(call.kwargs["env"]["GIT_NO_LAZY_FETCH"], "1")
            self.assertFalse(
                set(consumer.private_registry.SECRET_KEYS) & set(call.kwargs["env"])
            )

    def test_junit_requires_execution_and_preserves_all_skip_counts(self):
        raw = b'<testsuite><testcase name="ran"/><testcase name="original-ignored"><skipped/></testcase></testsuite>'
        rows, counts = consumer.junit_proof(raw, {(None, "original-ignored")})
        self.assertEqual(counts, {"total": 2, "executed": 1, "skipped": 1, "failed": 0})
        self.assertEqual([row["skipped"] for row in rows], [False, True])
        with self.assertRaises(ValueError):
            consumer.junit_proof(raw)
        for invalid in (
            b"<testsuite/>",
            b'<testsuite><testcase name="all-skipped"><skipped/></testcase></testsuite>',
            b'<testsuite><testcase name="failed"><failure/></testcase></testsuite>',
            b'<testsuite><testcase name="error"><error/></testcase></testsuite>',
        ):
            with self.subTest(raw=invalid), self.assertRaises(ValueError):
                consumer.junit_proof(invalid)

    def test_actual_artifact_bytes_fence_plain_encoded_and_cross_chunk_tokens(self):
        environment = {
            "BUILDBUDDY_API_KEY": "fixture-buildbuddy-secret",
            "HEPTA_RBE_REGISTRY_USERNAME": "fixture-reader",
            "HEPTA_RBE_REGISTRY_PASSWORD": "fixture-registry-secret",
        }
        token = environment["HEPTA_RBE_REGISTRY_PASSWORD"].encode()
        variants = [
            token,
            base64.b64encode(token),
            base64.b64encode(b"fixture-reader:" + token),
            b"x" * (1048576 - 5) + token,
        ]
        for raw in variants:
            with (
                self.subTest(size=len(raw)),
                tempfile.TemporaryDirectory() as directory,
            ):
                path = Path(directory)
                (path / "execution.json").write_bytes(raw)
                with self.assertRaises(ValueError):
                    consumer.audit(path, environment)
                report = (path / "artifact-audit.json").read_bytes()
                self.assertNotIn(token, report)
                self.assertFalse(json.loads(report)["safe_to_upload"])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "execution.json").write_text('{"runner":"remote"}')
            consumer.audit(path, environment)
            self.assertTrue(
                json.loads((path / "artifact-audit.json").read_text())["safe_to_upload"]
            )

    def test_concatenated_json_complete_and_malformed_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "log.json"
            path.write_text(
                " \n".join(json.dumps(row, indent=2) for row in executions())
            )
            self.assertEqual(list(consumer.objects(path)), executions())
            for invalid in ('{"runner":"remote","runner":"local"}', '{"runner":', "[]"):
                path.write_text(invalid)
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    list(consumer.objects(path))
            path.write_text(json.dumps({"value": "é" * 100}, ensure_ascii=False))
            with (
                patch.object(consumer, "MAX_OBJECT", 32),
                self.assertRaises(ValueError),
            ):
                list(consumer.objects(path))


class PlatformAdmissionTests(unittest.TestCase):
    def render(self, arch, environment):
        namespace = {
            "repository_rule": lambda **kwargs: kwargs,
            "fail": lambda message: (_ for _ in ()).throw(ValueError(message)),
        }
        # These repository-rule statements are also a Python subset. This executes
        # their actual admission branches; formal Bazel evaluation remains separate.
        exec(
            compile(
                (Path(__file__).resolve().parents[2] / "rbe.bzl").read_text(),
                "rbe.bzl",
                "exec",
            ),
            namespace,
        )
        files = {}
        context = SimpleNamespace(
            os=SimpleNamespace(arch=arch, environ=environment),
            file=lambda name, body: files.update({name: body}),
        )
        namespace["_rbe_platform_repo_impl"](context)
        return files["BUILD.bazel"]

    def test_default_both_architectures_keep_baselines(self):
        for arch in ("x86_64", "aarch64"):
            text = self.render(arch, {})
            self.assertIn("docker://docker.io/mbolin491/codex-bazel@sha256:", text)
            self.assertNotIn(consumer.IMAGE, text)

    def test_private_qualified_arm_and_wrong_or_incomplete_opt_ins(self):
        environment = {
            "HEPTA_RBE_PRIVATE_REGISTRY": "true",
            "HEPTA_RBE_PRIVATE_IMAGE": consumer.IMAGE,
        }
        self.assertIn("docker://" + consumer.IMAGE, self.render("aarch64", environment))
        for arch, values in (
            ("x86_64", environment),
            ("aarch64", {"HEPTA_RBE_PRIVATE_IMAGE": consumer.IMAGE}),
            ("aarch64", {"HEPTA_RBE_PRIVATE_REGISTRY": "true"}),
            (
                "aarch64",
                {**environment, "HEPTA_RBE_PRIVATE_IMAGE": consumer.IMAGE[:-1] + "0"},
            ),
        ):
            with self.subTest(arch=arch, values=values), self.assertRaises(ValueError):
                self.render(arch, values)


@unittest.skipUnless(os.name == "posix", "POSIX main-dispatch descriptor qualification")
class MainDispatchAdmissionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hepta-main-dispatch-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.event = self.root / "event.json"
        self.sha = "a" * 40
        self.marker = "fixture-sensitive-event-must-not-be-printed"
        self.expected = self.root / "rbe-private-123-1"
        self.environment = {
            "GITHUB_REPOSITORY": consumer.private_registry.REPOSITORY,
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_EVENT_PATH": str(self.event),
            "GITHUB_SHA": self.sha,
            "GITHUB_WORKFLOW_REF": consumer.private_registry.REPOSITORY
            + "/.github/workflows/hepta-rbe-private-consumer.yml@refs/heads/main",
            "GITHUB_ACTIONS": "true",
            "GITHUB_RUN_ID": "123",
            "GITHUB_RUN_ATTEMPT": "1",
            "HEPTA_RBE_SOURCE_SHA": self.sha,
            "HEPTA_RBE_PRIVATE_IMAGE": consumer.IMAGE,
            "HEPTA_RBE_PRIVATE_REGISTRY": "true",
            "CODEX_BAZEL_CI_RUNNER_EXECUTION": "false",
            "RUNNER_OS": "Linux",
            "RUNNER_ARCH": "ARM64",
            "RUNNER_TEMP": str(self.root),
            "HEPTA_RBE_EVIDENCE": str(self.expected),
        }
        self.write_event({"inputs": {"source_sha": self.sha}, "private": self.marker})

    def write_event(self, value):
        self.event.write_text(json.dumps(value), encoding="utf-8")

    def admitted(self, environment=None, system="Linux", machine="aarch64"):
        with (
            patch.dict(
                consumer.os.environ,
                self.environment if environment is None else environment,
                clear=True,
            ),
            patch.object(consumer.platform, "system", return_value=system),
            patch.object(consumer.platform, "machine", return_value=machine),
        ):
            return consumer.context()

    def assert_rejected(self, environment=None):
        with self.assertRaises(ValueError) as raised:
            self.admitted(environment)
        diagnostic = "".join(
            traceback.format_exception(
                type(raised.exception), raised.exception, raised.exception.__traceback__
            )
        )
        self.assertNotIn(self.marker, diagnostic)
        return str(raised.exception)

    def test_carrier_push_and_dispatch_preserve_optional_input_contract(self):
        environment = dict(self.environment)
        environment["GITHUB_REF"] = "refs/heads/" + consumer.private_registry.CARRIER
        environment.pop("GITHUB_EVENT_PATH")
        environment.pop("GITHUB_WORKFLOW_REF")
        for event_name in ("push", "workflow_dispatch"):
            environment["GITHUB_EVENT_NAME"] = event_name
            with (
                self.subTest(event=event_name),
                patch.object(
                    consumer,
                    "dispatch_source_sha",
                    side_effect=AssertionError("carrier must not read main input"),
                ),
            ):
                self.assertEqual(self.admitted(environment), self.expected)

    def test_main_dispatch_accepts_exact_source_and_public_event_permissions(self):
        self.event.chmod(0o644)
        self.assertEqual(self.admitted(), self.expected)
        os.link(self.event, self.root / "event-alias.json")
        self.assertEqual(self.admitted(machine="arm64"), self.expected)

    def test_main_push_foreign_events_and_other_refs_never_read_dispatch(self):
        for key, value in (
            ("GITHUB_EVENT_NAME", "push"),
            ("GITHUB_EVENT_NAME", "pull_request"),
            ("GITHUB_EVENT_NAME", "workflow_call"),
            ("GITHUB_EVENT_NAME", "schedule"),
            ("GITHUB_REF", "refs/heads/codex/rbe-baseline-v2-20261205"),
            ("GITHUB_REF", "refs/heads/hia-fixture"),
            ("GITHUB_REF", "refs/tags/main"),
        ):
            with (
                self.subTest(key=key, value=value),
                patch.object(
                    consumer,
                    "dispatch_source_sha",
                    side_effect=AssertionError("unadmitted context read event"),
                ),
            ):
                self.assert_rejected({**self.environment, key: value})

    def test_main_requires_exact_repository_workflow_ref_and_canonical_sha(self):
        for key, value in (
            ("GITHUB_REPOSITORY", "someone/fork"),
            ("GITHUB_WORKFLOW_REF", ""),
            (
                "GITHUB_WORKFLOW_REF",
                consumer.private_registry.REPOSITORY
                + "/.github/workflows/other.yml@refs/heads/main",
            ),
            (
                "GITHUB_WORKFLOW_REF",
                consumer.private_registry.REPOSITORY
                + "/.github/workflows/hepta-rbe-private-consumer.yml@refs/heads/other",
            ),
            (
                "GITHUB_WORKFLOW_REF",
                "someone/fork"
                + "/.github/workflows/hepta-rbe-private-consumer.yml@refs/heads/main",
            ),
            ("GITHUB_SHA", ""),
            ("GITHUB_SHA", "a" * 39),
            ("GITHUB_SHA", "A" * 40),
        ):
            with self.subTest(key=key, value=value):
                self.assert_rejected({**self.environment, key: value})

    def test_main_input_must_exactly_match_actual_workflow_sha(self):
        for value in (
            None,
            "",
            "b" * 40,
            "A" * 40,
            "a" * 39,
            "a" * 41,
            "g" * 40,
            self.sha + "\n",
            123,
            True,
            [self.sha],
        ):
            self.write_event({"inputs": {"source_sha": value}, "private": self.marker})
            with self.subTest(value_type=type(value).__name__):
                self.assert_rejected()
        self.write_event({"inputs": {"source_sha": self.sha}})
        self.assert_rejected({**self.environment, "GITHUB_SHA": "b" * 40})

    def test_main_missing_or_wrong_input_schema_is_rejected(self):
        for event in (
            {},
            [],
            {"inputs": {}},
            {"inputs": None},
            {"inputs": []},
            {"inputs": {"source_sha": {"value": self.sha}}},
        ):
            self.write_event(event)
            with self.subTest(event_type=type(event).__name__):
                self.assert_rejected()

    def test_event_errors_and_duplicate_fields_do_not_echo_sensitive_bytes(self):
        invalid = [
            b"",
            ('{"private":"' + self.marker + '",').encode(),
            (
                '{"inputs":{"source_sha":"'
                + self.sha
                + '","source_sha":"'
                + self.sha
                + '"},"private":"'
                + self.marker
                + '"}'
            ).encode(),
            (
                '{"inputs":{"source_sha":"'
                + self.sha
                + '"},"inputs":{"source_sha":"'
                + self.sha
                + '"},"private":"'
                + self.marker
                + '"}'
            ).encode(),
            self.marker.encode() + b"\xff",
            b"[" * 2000 + b"0" + b"]" * 2000,
        ]
        for raw in invalid:
            self.event.write_bytes(raw)
            with self.subTest(size=len(raw)):
                self.assertEqual(
                    self.assert_rejected(),
                    "main dispatch event is not a bounded exact-source request",
                )

    def test_dispatch_event_size_bound_accepts_exact_limit_and_rejects_one_more(self):
        raw = json.dumps({"inputs": {"source_sha": self.sha}}).encode()
        self.event.write_bytes(raw + b" " * (consumer.MAX_DISPATCH_EVENT - len(raw)))
        self.assertEqual(self.admitted(), self.expected)
        with self.event.open("ab") as stream:
            stream.write(b" ")
        self.assert_rejected()

    def test_dispatch_event_requires_absolute_existing_regular_nonsymlink_path(self):
        directory = self.root / "directory"
        directory.mkdir()
        symlink = self.root / "symlink.json"
        symlink.symlink_to(self.event)
        fifo = self.root / "fifo"
        os.mkfifo(fifo, 0o600)
        paths = (
            "event.json",
            str(self.root / self.marker),
            str(directory),
            str(symlink),
            str(fifo),
        )
        for value in paths:
            with self.subTest(path_type=Path(value).name):
                self.assert_rejected({**self.environment, "GITHUB_EVENT_PATH": value})

    def test_fifo_replacement_after_named_validation_does_not_block(self):
        original_open = os.open
        calls = []

        def swapped(path, flags, *args, **kwargs):
            if Path(path) == self.event:
                calls.append(flags)
                self.event.unlink()
                os.mkfifo(self.event, 0o600)
            return original_open(path, flags, *args, **kwargs)

        with patch.object(consumer.os, "open", side_effect=swapped):
            self.assert_rejected()
        self.assertEqual(len(calls), 1)
        self.assertEqual(
            calls[0] & (os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC),
            os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
        )

    def test_same_bytes_new_inode_after_named_validation_is_rejected(self):
        original_open = os.open
        original_inode = self.event.stat().st_ino
        replacement = self.root / "replacement.json"
        replacement.write_bytes(self.event.read_bytes())
        replaced = []

        def swapped(path, flags, *args, **kwargs):
            if Path(path) == self.event:
                replacement.replace(self.event)
                replaced.append(True)
            return original_open(path, flags, *args, **kwargs)

        with patch.object(consumer.os, "open", side_effect=swapped):
            self.assert_rejected()
        self.assertEqual(replaced, [True])
        self.assertNotEqual(self.event.stat().st_ino, original_inode)

    def test_same_inode_content_drift_during_read_is_rejected(self):
        original_fstat = os.fstat
        original_inode = self.event.stat().st_ino
        calls = []

        def drift(descriptor):
            calls.append(descriptor)
            if len(calls) == 2:
                with self.event.open("ab") as stream:
                    stream.write(b" ")
            return original_fstat(descriptor)

        with patch.object(consumer.os, "fstat", side_effect=drift):
            self.assert_rejected()
        self.assertEqual(len(calls), 2)
        self.assertEqual(self.event.stat().st_ino, original_inode)

    def test_named_same_bytes_replacement_after_fd_read_is_rejected(self):
        original_fstat = os.fstat
        original_inode = self.event.stat().st_ino
        raw = self.event.read_bytes()
        calls = []

        def replaced_after_snapshot(descriptor):
            snapshot = original_fstat(descriptor)
            calls.append(descriptor)
            if len(calls) == 2:
                self.event.rename(self.root / "retained-event.json")
                self.event.write_bytes(raw)
            return snapshot

        with patch.object(consumer.os, "fstat", side_effect=replaced_after_snapshot):
            self.assert_rejected()
        self.assertEqual(len(calls), 2)
        self.assertEqual(self.event.read_bytes(), raw)
        self.assertNotEqual(self.event.stat().st_ino, original_inode)

    def test_native_arm_image_optin_and_attempt_evidence_guards_are_unchanged(self):
        for key, value in (
            ("RUNNER_ARCH", "X64"),
            ("HEPTA_RBE_PRIVATE_IMAGE", consumer.IMAGE[:-1] + "0"),
            ("HEPTA_RBE_PRIVATE_REGISTRY", "false"),
            ("CODEX_BAZEL_CI_RUNNER_EXECUTION", "true"),
            ("GITHUB_RUN_ID", "0"),
            ("GITHUB_RUN_ATTEMPT", ""),
            ("HEPTA_RBE_EVIDENCE", str(self.root / "other-evidence")),
        ):
            with self.subTest(key=key):
                self.assert_rejected({**self.environment, key: value})
        for system, machine in (
            ("Windows", "aarch64"),
            ("Darwin", "arm64"),
            ("Linux", "x86_64"),
        ):
            with (
                self.subTest(system=system, machine=machine),
                self.assertRaises(ValueError),
            ):
                self.admitted(system=system, machine=machine)


if __name__ == "__main__":
    unittest.main()
