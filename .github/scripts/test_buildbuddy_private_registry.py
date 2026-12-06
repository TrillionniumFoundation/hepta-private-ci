#!/usr/bin/env python3
"""Exercise private credential ownership through the existing Bazel wrapper."""

import json
import copy
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import buildbuddy_private_registry as PRIVATE
import run_bazel_with_buildbuddy as WRAPPER


@unittest.skipUnless(os.name == "posix", "POSIX process and private-file qualification")
class PrivateRegistryWrapperTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hepta-private-wrapper-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.workspace = self.root / "checkout"
        self.scripts = self.workspace / ".github/scripts"
        self.scripts.mkdir(parents=True)
        for name in (
            "buildbuddy_private_registry.py",
            "buildbuddy_registry_credential_helper.py",
            "run_bazel_with_buildbuddy.py",
            "buildbuddy_api_credentials.py",
        ):
            shutil.copy2(SCRIPTS / name, self.scripts / name)
        self.git("init", "--quiet")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Credential fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "--quiet",
            "-m",
            "credential fixture",
        )
        self.commit = self.git("rev-parse", "HEAD").strip()
        self.environment = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.root),
            "RUNNER_OS": "Linux",
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": PRIVATE.REPOSITORY,
            "GITHUB_REF": "refs/heads/codex/rbe-baseline-v2-20261205",
            "GITHUB_SHA": self.commit,
            "GITHUB_WORKSPACE": str(self.workspace),
            "GITHUB_EVENT_NAME": "push",
            "HEPTA_RBE_SOURCE_SHA": self.commit,
            "HEPTA_RBE_PRIVATE_REGISTRY": "true",
            "HEPTA_RBE_PRIVATE_IMAGE": "ghcr.io/trillionniumfoundation/hepta-rbe-openssh@sha256:"
            + "a" * 64,
            "BUILDBUDDY_API_KEY": "fixture-buildbuddy-key",
            "HEPTA_RBE_REGISTRY_USERNAME": "fixture-reader",
            "HEPTA_RBE_REGISTRY_PASSWORD": "fixture-package-read-token",
            "GITHUB_TOKEN": "fixture-unrelated-ambient-token",
        }
        module_path = self.scripts / "buildbuddy_private_registry.py"
        patcher = patch.object(PRIVATE, "__file__", str(module_path))
        patcher.start()
        self.addCleanup(patcher.stop)

    def git(self, *arguments):
        return subprocess.check_output(
            ["git", *arguments],
            cwd=self.workspace,
            text=True,
            stderr=subprocess.DEVNULL,
        )

    def carrier_merge(self):
        self.git("config", "user.name", "Credential fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("checkout", "-b", PRIVATE.CARRIER)
        (self.workspace / "head.txt").write_text("carrier fixture\n")
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "carrier fixture")
        head = self.git("rev-parse", "HEAD").strip()
        self.git("checkout", "-B", "main", self.commit)
        (self.workspace / "base.txt").write_text("base fixture\n")
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "base fixture")
        base = self.git("rev-parse", "HEAD").strip()
        self.git("merge", "--no-ff", "-m", "carrier merge fixture", head)
        merge = self.git("rev-parse", "HEAD").strip()
        event = {
            "number": 8044,
            "pull_request": {
                "head": {
                    "ref": PRIVATE.CARRIER,
                    "sha": head,
                    "repo": {"full_name": PRIVATE.REPOSITORY, "fork": False},
                },
                "base": {
                    "ref": "main",
                    "sha": base,
                    "repo": {"full_name": PRIVATE.REPOSITORY},
                },
            },
        }
        path = self.root / "event.json"
        path.write_text(json.dumps(event))
        environment = {
            **self.environment,
            "GITHUB_EVENT_NAME": "pull_request",
            "GITHUB_REF": "refs/pull/8044/merge",
            "GITHUB_HEAD_REF": PRIVATE.CARRIER,
            "GITHUB_BASE_REF": "main",
            "GITHUB_EVENT_PATH": str(path),
            "GITHUB_SHA": merge,
            "HEPTA_RBE_SOURCE_SHA": merge,
        }
        return environment, path, event

    def test_real_carrier_merge_checkout_is_accepted_without_fetching_parents(self):
        environment, path, event = self.carrier_merge()
        # Depth-one Git checkouts still contain the raw commit's parent IDs.
        (self.workspace / ".git/shallow").write_text(environment["GITHUB_SHA"] + "\n")
        with PRIVATE.credential_environment(["test"], environment) as child:
            credential = Path(child["HEPTA_RBE_CREDENTIAL_FILE"])
            self.assertTrue(credential.is_file())
            self.assertNotIn("GITHUB_TOKEN", child)
        self.assertFalse(credential.parent.exists())

    def test_fork_foreign_or_different_carrier_merge_events_fail_closed(self):
        environment, path, event = self.carrier_merge()
        changes = (
            ("head", "ref", "hia-unreviewed-fixture"),
            ("base", "ref", "other-base"),
            ("head", "sha", "b" * 40),
            ("base", "sha", "c" * 40),
        )
        for side, key, value in changes:
            changed = copy.deepcopy(event)
            changed["pull_request"][side][key] = value
            path.write_text(json.dumps(changed))
            with (
                self.subTest(side=side, key=key),
                self.assertRaises(ValueError),
                PRIVATE.credential_environment(["test"], environment),
            ):
                self.fail("untrusted merge event was accepted")
        swapped = copy.deepcopy(event)
        swapped["pull_request"]["head"]["sha"] = event["pull_request"]["base"]["sha"]
        swapped["pull_request"]["base"]["sha"] = event["pull_request"]["head"]["sha"]
        path.write_text(json.dumps(swapped))
        with (
            self.assertRaises(ValueError),
            PRIVATE.credential_environment(["test"], environment),
        ):
            self.fail("reversed merge parents were accepted")
        for side, key, value in (
            ("head", "fork", True),
            ("head", "full_name", "someone/fork"),
            ("base", "full_name", "another/repo"),
        ):
            changed = copy.deepcopy(event)
            changed["pull_request"][side]["repo"][key] = value
            path.write_text(json.dumps(changed))
            with self.subTest(side=side, key=key), self.assertRaises(ValueError):
                PRIVATE.validate(["test"], environment)
        path.write_text(json.dumps(event))
        for key, value in (
            ("GITHUB_REF", "refs/pull/9999/merge"),
            ("GITHUB_HEAD_REF", "another-branch"),
            ("GITHUB_BASE_REF", "another-base"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                PRIVATE.validate(["test"], {**environment, key: value})

    def test_other_workflow_scopes_receive_only_api_transport_without_private_opt_in(
        self,
    ):
        for ref in (
            "refs/heads/ordinary-fixture",
            "refs/heads/hia-fixture",
            "refs/pull/9999/merge",
        ):
            environment = {
                **self.environment,
                "GITHUB_REF": ref,
                "GITHUB_EVENT_NAME": "pull_request",
            }
            environment.pop("HEPTA_RBE_PRIVATE_REGISTRY")
            command = WRAPPER.bazel_command(
                "test", "--config=ci-linux", "//:probe", env=environment
            )
            self.assertIn("--config=buildbuddy-generic-rbe", command)
            self.assertIn("--batch", command)
            self.assertTrue(
                any(arg.endswith("/buildbuddy_api_credentials.py") for arg in command)
            )
            self.assertFalse(
                any(
                    arg.endswith("/buildbuddy_registry_credential_helper.py")
                    for arg in command
                )
            )

    def test_private_command_uses_scoped_helper_without_secret_argv(self):
        command = WRAPPER.bazel_command(
            "test", "--config=ci-linux", "--", "//:probe", env=self.environment
        )
        self.assertIn("--config=buildbuddy-generic-rbe", command)
        self.assertIn("--batch", command)
        self.assertTrue(
            any(
                item.startswith("--credential_helper=remote.buildbuddy.io=")
                for item in command
            )
        )
        for name in PRIVATE.SECRET_KEYS:
            self.assertNotIn(self.environment[name], " ".join(command))
        self.assertEqual(command[-2:], ["--", "//:probe"])

    def test_private_file_and_sanitized_environment_live_only_inside_context(self):
        with PRIVATE.credential_environment(
            ["test", "--config=ci-linux"], self.environment
        ) as environment:
            path = Path(environment["HEPTA_RBE_CREDENTIAL_FILE"])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
            self.assertEqual(path.stat().st_nlink, 1)
            self.assertEqual(
                json.loads(path.read_text())["HEPTA_RBE_REGISTRY_PASSWORD"],
                self.environment["HEPTA_RBE_REGISTRY_PASSWORD"],
            )
            self.assertFalse(set(PRIVATE.SECRET_KEYS) & set(environment))
            self.assertNotIn("GITHUB_TOKEN", environment)
        self.assertFalse(path.exists())
        self.assertFalse(path.parent.exists())

    def test_exception_still_removes_private_material(self):
        with self.assertRaisesRegex(RuntimeError, "fixture interruption"):
            with PRIVATE.credential_environment(
                ["test"], self.environment
            ) as environment:
                path = Path(environment["HEPTA_RBE_CREDENTIAL_FILE"])
                raise RuntimeError("fixture interruption")
        self.assertFalse(path.parent.exists())

    def test_untrusted_or_wrong_platform_contexts_fail_closed(self):
        for key, value in (
            ("GITHUB_ACTIONS", "false"),
            ("GITHUB_REPOSITORY", "someone/fork"),
            ("GITHUB_EVENT_NAME", "pull_request"),
            ("GITHUB_REF", "refs/heads/hia-test"),
            ("RUNNER_OS", "Windows"),
            ("HEPTA_RBE_SOURCE_SHA", "0" * 40),
            ("BUILDBUDDY_API_KEY", ""),
            ("CODEX_BAZEL_CI_RUNNER_EXECUTION", "true"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                PRIVATE.validate(["test"], {**self.environment, key: value})

    def test_auth_overrides_or_interpolated_tokens_are_rejected(self):
        for argument in (
            "--remote_header=other=value",
            "--credential_helper=elsewhere=helper",
            "--action_env=LEAK=" + self.environment["HEPTA_RBE_REGISTRY_PASSWORD"],
        ):
            with self.subTest(argument=argument), self.assertRaises(ValueError):
                PRIVATE.validate(["test", argument], self.environment)
        env = {**self.environment, "PATH": self.environment["BUILDBUDDY_API_KEY"]}
        with (
            self.assertRaises(ValueError),
            PRIVATE.credential_environment(["test"], env),
        ):
            self.fail("credential-containing public environment was accepted")

    def test_actual_dirty_or_different_checkout_cannot_create_credentials(self):
        wrong = {
            **self.environment,
            "GITHUB_SHA": "b" * 40,
            "HEPTA_RBE_SOURCE_SHA": "b" * 40,
        }
        with (
            self.assertRaises(ValueError),
            PRIVATE.credential_environment(["test"], wrong),
        ):
            self.fail("different checkout was accepted")
        (self.workspace / "untracked-source").write_text("dirty\n")
        with (
            self.assertRaises(ValueError),
            PRIVATE.credential_environment(["test"], self.environment),
        ):
            self.fail("dirty checkout was accepted")

    def test_real_wrapper_child_preserves_exit_and_cleans_file(self):
        fake = self.root / "fake-bazel"
        fake.write_text(
            "#!/usr/bin/env python3\n"
            "import os,json,pathlib,sys\n"
            "p=pathlib.Path(os.environ['HEPTA_RBE_CREDENTIAL_FILE'])\n"
            "out={'argv':sys.argv[1:],'environment':dict(os.environ),'credential_path':str(p),'credential_file_existed':p.is_file()}\n"
            "pathlib.Path(__file__).with_name('observed.json').write_text(json.dumps(out))\n"
            "raise SystemExit(7)\n"
        )
        fake.chmod(0o755)
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(self.scripts / "run_bazel_with_buildbuddy.py"),
                "test",
                "--config=ci-linux",
                "--",
                "//:probe",
            ],
            cwd=self.workspace,
            env={**self.environment, "CODEX_BAZEL_BIN": str(fake)},
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 7, result.stderr.decode())
        observed = json.loads((self.root / "observed.json").read_text())
        self.assertTrue(observed["credential_file_existed"])
        self.assertFalse(Path(observed["credential_path"]).parent.exists())
        retained = result.stdout + result.stderr + json.dumps(observed).encode()
        for name in (*PRIVATE.SECRET_KEYS, "GITHUB_TOKEN"):
            self.assertNotIn(self.environment[name].encode(), retained)

    def test_real_wrapper_refusals_have_constant_diagnostic_without_credentials(self):
        missing = self.environment.copy()
        missing.pop("HEPTA_RBE_REGISTRY_PASSWORD")
        different = {
            **self.environment,
            "GITHUB_SHA": "b" * 40,
            "HEPTA_RBE_SOURCE_SHA": "b" * 40,
        }
        outside = {**self.environment, "GITHUB_REF": "refs/heads/hia-fixture"}
        for label, environment in (
            ("missing", missing),
            ("different", different),
            ("outside", outside),
        ):
            with self.subTest(case=label):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(self.scripts / "run_bazel_with_buildbuddy.py"),
                        "test",
                        "--config=ci-linux",
                        "//:probe",
                    ],
                    cwd=self.workspace,
                    env=environment,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(
                    result.stderr, b"Private RBE credential request refused.\n"
                )
                for name in PRIVATE.SECRET_KEYS:
                    self.assertNotIn(self.environment[name].encode(), result.stderr)

    def test_interrupt_retires_owned_child_before_removing_credentials(self):
        fake = self.root / "interruptible-bazel"
        fake.write_text(
            "#!/usr/bin/env python3\n"
            "import os,json,pathlib,time\n"
            "out={'pid':os.getpid(),'credential_path':os.environ['HEPTA_RBE_CREDENTIAL_FILE']}\n"
            "pathlib.Path(__file__).with_name('interrupt-observed.json').write_text(json.dumps(out))\n"
            "while True:time.sleep(1)\n"
        )
        fake.chmod(0o755)
        process = subprocess.Popen(
            [
                sys.executable,
                "-B",
                str(self.scripts / "run_bazel_with_buildbuddy.py"),
                "test",
                "--config=ci-linux",
                "--",
                "//:probe",
            ],
            cwd=self.workspace,
            env={**self.environment, "CODEX_BAZEL_BIN": str(fake)},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        observed_path = self.root / "interrupt-observed.json"
        try:
            deadline = time.monotonic() + 5
            while not observed_path.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(observed_path.exists())
            observed = json.loads(observed_path.read_text())
            process.send_signal(signal.SIGTERM)
            stdout, stderr = process.communicate(timeout=15)
            self.assertEqual(process.returncode, 128 + signal.SIGTERM, stderr.decode())
            self.assertFalse(Path(observed["credential_path"]).parent.exists())
            with self.assertRaises(ProcessLookupError):
                os.kill(observed["pid"], 0)
            for name in PRIVATE.SECRET_KEYS:
                self.assertNotIn(self.environment[name].encode(), stdout + stderr)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


if __name__ == "__main__":
    unittest.main(verbosity=2)
