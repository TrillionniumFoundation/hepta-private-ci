#!/usr/bin/python3
"""Exercise workflow identity, deadline handoff, and actual pull-result checks."""

from contextlib import contextmanager
import copy
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import tempfile
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build
import prepare_baseline
from verify_image import check_c_toolchain_smoke
from registry_flow import REFERENCE, check_pulled_image, handoff_budget


class BuilderTransportTests(unittest.TestCase):
    def test_recorded_transport_is_checked_against_actual_container_environment(self):
        container = {
            "Config": {"Env": ["PATH=/usr/bin", "GODEBUG=" + build.GO_TRANSPORT]}
        }
        build.check_builder_transport(container)
        for environment in (
            ["PATH=/usr/bin"],
            ["GODEBUG=http2client=1,tlsmlkem=1"],
            ["GODEBUG=" + build.GO_TRANSPORT, "GODEBUG=http2client=1"],
        ):
            with (
                self.subTest(environment=environment),
                self.assertRaisesRegex(RuntimeError, "Go transport"),
            ):
                build.check_builder_transport({"Config": {"Env": environment}})


class WorkflowIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.previous = Path.cwd()
        os.chdir(self.source)
        self.addCleanup(os.chdir, self.previous)
        for name in (
            ".github/rbe-openssh/example.py",
            build.PACKAGE + "/example.py",
            build.WORKFLOW,
        ):
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("identity fixture\n")
        self.git("init", "--quiet")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=RBE identity fixture",
            "-c",
            "user.email=rbe@example.invalid",
            "commit",
            "--quiet",
            "-m",
            "identity fixture",
        )
        self.commit = self.git("rev-parse", "HEAD").strip()
        self.environment = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": build.REPOSITORY,
            "GITHUB_REF": build.BRANCH,
            "GITHUB_SHA": self.commit,
            "GITHUB_WORKFLOW_REF": build.REPOSITORY
            + "/"
            + build.WORKFLOW
            + "@"
            + build.BRANCH,
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_RUN_ID": "123",
            "GITHUB_RUN_ATTEMPT": "1",
        }

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args],
            text=True,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        )

    @contextmanager
    def attempt(self, **changes):
        environment = {**self.environment, **changes}
        with (
            patch.dict(os.environ, environment, clear=True),
            patch.object(build, "SOURCE", self.source),
        ):
            attempt = build.Attempt(
                "amd64" if __import__("platform").machine() == "x86_64" else "arm64",
                self.root / ("evidence-" + str(time.time_ns())),
            )
            yield attempt

    def test_real_clean_git_checkout_binds_commit_tree_and_files(self):
        with self.attempt() as attempt:
            identity = attempt.source_identity()
        self.assertEqual(identity["github_commit"], self.commit)
        self.assertEqual(identity["tree"], self.git("rev-parse", "HEAD^{tree}").strip())
        self.assertEqual(len(identity["source_files"]), 3)
        self.assertEqual(identity["kind"], "github-workflow")

    def test_untrusted_workflow_contexts_are_rejected(self):
        for key, value in (
            ("GITHUB_REPOSITORY", "someone/else"),
            ("GITHUB_REF", "refs/heads/main"),
            ("GITHUB_REF", "refs/heads/codex/rbe-baseline-v2-20261205"),
            ("GITHUB_WORKFLOW_REF", "different-workflow"),
            ("GITHUB_EVENT_NAME", "pull_request"),
            ("GITHUB_RUN_ID", "0"),
            ("GITHUB_RUN_ATTEMPT", "0"),
        ):
            with self.subTest(key=key), self.attempt(**{key: value}) as attempt:
                with self.assertRaises(RuntimeError):
                    attempt.source_identity()

    def test_claimed_commit_must_match_actual_git_head(self):
        with self.attempt(GITHUB_SHA="0" * 40) as attempt:
            with self.assertRaisesRegex(RuntimeError, "Git checkout differs"):
                attempt.source_identity()

    def test_changed_tracked_source_is_rejected(self):
        (self.source / build.PACKAGE / "example.py").write_text("changed\n")
        with self.attempt() as attempt:
            with self.assertRaisesRegex(RuntimeError, "Git checkout is dirty"):
                attempt.source_identity()

    def test_symlinked_executed_source_is_rejected(self):
        (self.source / build.PACKAGE / "linked.py").symlink_to(
            self.source / build.WORKFLOW
        )
        with self.attempt() as attempt:
            with self.assertRaisesRegex(RuntimeError, "source symlink rejected"):
                attempt.source_identity()

    def test_dispatch_must_name_actual_source_commit(self):
        event = self.root / "event.json"
        event.write_text(json.dumps({"inputs": {"source_sha": "0" * 40}}))
        with self.attempt(
            GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_EVENT_PATH=str(event)
        ) as attempt:
            with self.assertRaisesRegex(RuntimeError, "dispatch source differs"):
                attempt.source_identity()
        event.write_text(json.dumps({"inputs": {"source_sha": self.commit}}))
        with self.attempt(
            GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_EVENT_PATH=str(event)
        ) as attempt:
            self.assertEqual(attempt.source_identity()["github_commit"], self.commit)

    def test_main_manual_dispatch_binds_actual_source_and_workflow(self):
        event = self.root / "main-event.json"
        event.write_text(json.dumps({"inputs": {"source_sha": self.commit}}))
        environment = {
            "GITHUB_REF": build.DISPATCH_BRANCH,
            "GITHUB_WORKFLOW_REF": build.REPOSITORY
            + "/"
            + build.WORKFLOW
            + "@"
            + build.DISPATCH_BRANCH,
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_EVENT_PATH": str(event),
        }
        with self.attempt(**environment) as attempt:
            identity = attempt.source_identity()
        self.assertEqual(identity["github_commit"], self.commit)
        self.assertEqual(identity["ref"], build.DISPATCH_BRANCH)
        with self.attempt(
            **{
                **environment,
                "GITHUB_WORKFLOW_REF": self.environment["GITHUB_WORKFLOW_REF"],
            }
        ) as attempt:
            with self.assertRaisesRegex(RuntimeError, "workflow source mismatch"):
                attempt.source_identity()
        event.write_text(json.dumps({"inputs": {"source_sha": "0" * 40}}))
        with self.attempt(**environment) as attempt:
            with self.assertRaisesRegex(RuntimeError, "dispatch source differs"):
                attempt.source_identity()


class PublicationHandoffTests(unittest.TestCase):
    def setUp(self):
        self.identity = {
            "kind": "github-workflow",
            "github_commit": "1" * 40,
            "github_run_id": "123",
        }
        self.qualification = {
            "schema": "hepta.rbe-new-baseline.build.v1",
            "status": "new-baseline-image-only-qualified",
            "architecture": "amd64",
            "identity": self.identity,
            "deadline_unix": 2200,
            "original_baseline_equivalence": False,
            "original_operator_tests_run": False,
            "verifier_regressions_passed": True,
        }
        self.receipt = {
            "schema": "hepta.rbe-new-baseline.attempt.v1",
            "status": "new-baseline-image-only-qualified",
            "architecture": "amd64",
            "qualification": self.qualification,
            "exception": None,
            "cleanup_exception": None,
            "original_tests_qualified": False,
            "original_baseline_equivalence": False,
            "consumer_digest_changed": False,
            "registry_write_attempted": False,
            "started_unix": 1000,
            "deadline_unix": 2200,
            "elapsed_seconds": 100,
            "commands": [
                {
                    "state": "completed",
                    "exit_code": 0,
                    "terminal_confirmed": True,
                    "capture_complete": True,
                }
            ],
        }

    def budget(self, now=1500):
        return handoff_budget(
            self.receipt, self.qualification, "amd64", self.identity, now
        )

    def test_queue_time_reduces_original_remainder(self):
        self.assertEqual(self.budget(), 700)
        self.receipt["elapsed_seconds"] = 1100
        self.assertEqual(self.budget(), 100)

    def test_expired_or_restarted_deadline_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "deadline"):
            self.budget(now=2200)
        self.receipt["deadline_unix"] = self.qualification["deadline_unix"] = 2201
        with self.assertRaisesRegex(RuntimeError, "deadline"):
            self.budget()

    def test_nonfinite_or_boolean_elapsed_time_is_rejected(self):
        for value in (float("nan"), float("inf"), True, -1, 1201):
            with self.subTest(value=value):
                self.receipt["elapsed_seconds"] = value
                with self.assertRaises(RuntimeError):
                    self.budget()

    def test_local_or_different_workflow_identity_is_rejected(self):
        self.identity["kind"] = "local-source-snapshot"
        with self.assertRaisesRegex(RuntimeError, "exact native workflow"):
            self.budget()
        self.identity["kind"] = "github-workflow"
        other = {**self.identity, "github_run_id": "124"}
        with self.assertRaisesRegex(RuntimeError, "exact native workflow"):
            handoff_budget(self.receipt, self.qualification, "amd64", other, 1500)

    def test_unknown_child_terminal_state_fences_publication(self):
        self.receipt["commands"][0]["terminal_confirmed"] = False
        with self.assertRaisesRegex(RuntimeError, "terminal command"):
            self.budget()

    def test_cleanup_failure_fences_publication(self):
        self.receipt["cleanup_exception"] = {"type": "TimeoutError"}
        with self.assertRaisesRegex(RuntimeError, "terminal receipt"):
            self.budget()

    def test_image_result_cannot_be_claimed_as_original_suite(self):
        self.qualification["original_operator_tests_run"] = True
        with self.assertRaisesRegex(RuntimeError, "original-suite"):
            self.budget()


class PrivatePullIdentityTests(unittest.TestCase):
    def setUp(self):
        self.manifest, self.config_digest = "sha256:" + "a" * 64, "sha256:" + "b" * 64
        self.config = {
            "rootfs": {"diff_ids": ["sha256:" + "c" * 64]},
            "config": {
                "User": "ubuntu",
                "WorkingDir": "/workspace",
                "Labels": {"source": "fixture"},
            },
        }
        self.image = {
            "Architecture": "amd64",
            "Os": "linux",
            "Id": self.config_digest,
            "RepoDigests": [REFERENCE + "@" + self.manifest],
            "RootFS": {"Type": "layers", "Layers": self.config["rootfs"]["diff_ids"]},
            "Config": copy.deepcopy(self.config["config"]),
        }

    def check(self):
        check_pulled_image(
            [self.image], self.config, self.manifest, self.config_digest, "amd64"
        )

    def test_classic_and_containerd_stores_bind_same_actual_config_and_layers(self):
        self.check()
        self.image.update(Id=self.manifest, Descriptor={"digest": self.manifest})
        self.check()

    def test_matching_digest_does_not_mask_changed_rootfs(self):
        self.image["RootFS"]["Layers"] = ["sha256:" + "d" * 64]
        with self.assertRaisesRegex(RuntimeError, "platform rootfs"):
            self.check()

    def test_matching_digest_does_not_mask_changed_runtime_config(self):
        self.image["Config"]["User"] = "root"
        with self.assertRaisesRegex(RuntimeError, "runtime configuration"):
            self.check()

    def test_other_registry_or_descriptor_is_rejected(self):
        self.image["RepoDigests"] = ["ghcr.io/someone/else@" + self.manifest]
        with self.assertRaisesRegex(RuntimeError, "platform rootfs"):
            self.check()
        self.image["RepoDigests"] = [REFERENCE + "@" + self.manifest]
        self.image["Descriptor"] = {"digest": self.config_digest}
        with self.assertRaisesRegex(RuntimeError, "descriptor"):
            self.check()


class RuntimeCToolchainTests(unittest.TestCase):
    def test_native_elf_accepts_both_exact_target_architectures(self):
        for arch, machine in (("amd64", 62), ("arm64", 183)):
            raw = bytearray(64)
            raw[:6] = b"\x7fELF\x02\x01"
            raw[16:20] = struct.pack("<HH", 3, machine)
            self.assertEqual(
                prepare_baseline.native_c_elf(bytes(raw), arch)["elf_machine"], machine
            )

    def test_native_elf_rejects_other_architecture(self):
        raw = bytearray(64)
        raw[:6] = b"\x7fELF\x02\x01"
        raw[16:20] = struct.pack("<HH", 3, 62)
        with self.assertRaisesRegex(RuntimeError, "architecture"):
            prepare_baseline.native_c_elf(bytes(raw), "arm64")

    def test_native_elf_rejects_truncation_class_byteorder_and_nonloadable_type(self):
        valid = bytearray(64)
        valid[:6] = b"\x7fELF\x02\x01"
        valid[16:20] = struct.pack("<HH", 3, 62)
        for raw in (
            bytes(valid[:63]),
            bytes(valid[:4]) + b"\x01" + bytes(valid[5:]),
            bytes(valid[:5]) + b"\x02" + bytes(valid[6:]),
            bytes(valid[:16]) + struct.pack("<H", 1) + bytes(valid[18:]),
        ):
            with self.subTest(raw=raw.hex()), self.assertRaises(RuntimeError):
                prepare_baseline.native_c_elf(raw, "amd64")

    def test_real_c11_executable_and_preload_compile_run_and_verifier_rejects_false_claims(
        self,
    ):
        arch = {"x86_64": "amd64", "aarch64": "arm64"}[platform.machine()]
        with tempfile.TemporaryDirectory(
            prefix="hepta-native-c11-fixture-"
        ) as directory:
            with patch.object(prepare_baseline, "LOGS", []):
                smoke = prepare_baseline.c_fixture_smoke(Path(directory), arch)
                self.assertEqual(len(prepare_baseline.LOGS), 4)
                self.assertTrue(all(c["exit_code"] == 0 for c in prepare_baseline.LOGS))
        packages = {
            "gcc:" + arch: "unit-inventory",
            "libc6-dev:" + arch: "unit-inventory",
        }
        compiler = check_c_toolchain_smoke(smoke, arch, packages)
        self.assertEqual(compiler["logical"], "/usr/bin/cc")
        for key in ("executable_smoke_passed", "shared_library_smoke_passed"):
            changed = {**smoke, key: False}
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError, "smoke"):
                check_c_toolchain_smoke(changed, arch, packages)
        with self.assertRaisesRegex(RuntimeError, "packages"):
            check_c_toolchain_smoke(smoke, arch, {})
        changed = copy.deepcopy(smoke)
        changed["shared_library"]["elf_machine"] = 62 if arch == "arm64" else 183
        with self.assertRaisesRegex(RuntimeError, "fixture identity"):
            check_c_toolchain_smoke(changed, arch, packages)


if __name__ == "__main__":
    unittest.main(verbosity=2)
