#!/usr/bin/env python3
"""Exercise default API credential transport using only synthetic values."""

import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

import buildbuddy_api_credentials as API
import run_bazel_with_buildbuddy as WRAPPER


@unittest.skipUnless(os.name == "posix", "POSIX owned credential-file transport")
class ApiCredentialTests(unittest.TestCase):
    def setUp(self):
        self.environment = {
            "PATH": os.defpath,
            "BUILDBUDDY_API_KEY": "synthetic-api-key-1",
        }

    def test_private_file_is_host_bound_and_removed_after_use(self):
        for host in sorted(API.HOSTS):
            with (
                self.subTest(host=host),
                API.credential_environment(
                    ["build", "//..."], self.environment, host
                ) as environment,
            ):
                path = Path(environment["HEPTA_RBE_CREDENTIAL_FILE"])
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
                self.assertNotIn("BUILDBUDDY_API_KEY", environment)
                self.assertNotIn("synthetic-api-key-1", json.dumps(environment))
                self.assertEqual(
                    json.loads(path.read_text()),
                    {
                        "schema": API.SCHEMA,
                        "host": host,
                        **{"BUILDBUDDY_API_KEY": "synthetic-api-key-1"},
                    },
                )
                self.assertEqual(
                    API.response({"uri": f"https://{host}/service"}, environment),
                    {"headers": {"x-buildbuddy-api-key": ["synthetic-api-key-1"]}},
                )
            self.assertFalse(path.exists())

    def test_wrong_host_plaintext_authority_and_registry_material_are_refused(self):
        original = {
            **self.environment,
            "HEPTA_RBE_REGISTRY_USERNAME": "synthetic-user",
            "HEPTA_RBE_REGISTRY_PASSWORD": "synthetic-package-key",
        }
        with API.credential_environment(
            ["build"], original, "remote.buildbuddy.io"
        ) as env:
            self.assertTrue(set(API.SECRET_KEYS).isdisjoint(env))
            for uri in (
                "https://openai.buildbuddy.io/service",
                "http://remote.buildbuddy.io/service",
                "grpc://remote.buildbuddy.io/service",
                "https://remote.buildbuddy.io.attacker.invalid/service",
                "https://remote.buildbuddy.io:444/service",
                "https://user@remote.buildbuddy.io/service",
                "https://remote.buildbuddy.io/service?query",
                "https://remote.buildbuddy.io/service#fragment",
            ):
                with self.subTest(uri=uri), self.assertRaises(ValueError):
                    API.response({"uri": uri}, env)
            self.assertEqual(
                API.response({"uri": "grpcs://remote.buildbuddy.io/service"}, env),
                {"headers": {"x-buildbuddy-api-key": ["synthetic-api-key-1"]}},
            )

    def test_auth_overrides_and_secret_interpolation_are_refused(self):
        for option in sorted(API.AUTH_OPTIONS):
            for args in (["build", option + "=value"], ["build", option, "value"]):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    WRAPPER.bazel_command(*args, env=self.environment)
        for args in (
            ["build", "synthetic-api-key-1"],
            ["build", "--", "synthetic-api-key-1"],
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                WRAPPER.bazel_command(*args, env=self.environment)
        with (
            self.assertRaises(ValueError),
            API.credential_environment(
                ["build"],
                {**self.environment, "OTHER_VARIABLE": "synthetic-api-key-1"},
                "remote.buildbuddy.io",
            ),
        ):
            self.fail("aliased credential reached the child environment")

    def test_authentication_requires_batch_but_keyless_commands_are_unchanged(self):
        for option in ("--nobatch", "--batch=false", "--batch=0", "--batch=no"):
            with self.subTest(option=option), self.assertRaises(ValueError):
                WRAPPER.bazel_command(option, "build", env=self.environment)
        for startup in ([], ["--batch"], ["--batch=true"]):
            command = WRAPPER.bazel_command(*startup, "build", env=self.environment)
            self.assertEqual(
                sum(arg in ("--batch", "--batch=true") for arg in command), 1
            )
            self.assertLess(
                next(i for i, arg in enumerate(command) if arg.startswith("--batch")),
                command.index("build"),
            )
        self.assertEqual(
            WRAPPER.bazel_command("build", "//...", env={}), ["bazel", "build", "//..."]
        )
        self.assertEqual(
            WRAPPER.bazel_command("--nobatch", "build", env={}),
            ["bazel", "--nobatch", "build"],
        )
        command = WRAPPER.bazel_command(
            "run", "//target", "--", "--nobatch", env=self.environment
        )
        self.assertEqual(command[-3:], ["//target", "--", "--nobatch"])

    def test_invalid_file_refuses_with_constant_subprocess_error(self):
        with API.credential_environment(
            ["build"], self.environment, "remote.buildbuddy.io"
        ) as env:
            path = Path(env["HEPTA_RBE_CREDENTIAL_FILE"])
            path.chmod(0o644)
            result = subprocess.run(
                [sys.executable, "-B", str(Path(API.__file__)), "get"],
                input=b'{"uri":"https://remote.buildbuddy.io/service"}',
                env=env,
                capture_output=True,
                check=False,
            )
            self.assertEqual(
                (result.returncode, result.stdout, result.stderr),
                (1, b"", b"BuildBuddy credential request refused.\n"),
            )

    def test_real_wrapper_child_and_helper_keep_two_invocations_separate(self):
        with tempfile.TemporaryDirectory(prefix="hepta-api-wrapper-test-") as directory:
            root = Path(directory)
            executable = root / "native-child"
            executable.write_text(
                f"#!{sys.executable}\n"
                + """import json, os, subprocess, sys
from pathlib import Path
helper = next(arg.split("=", 2)[2] for arg in sys.argv if arg.startswith("--credential_helper="))
result = subprocess.run([helper, "get"], input=b'{"uri":"https://remote.buildbuddy.io/service"}', env=os.environ, capture_output=True, check=False)
expected = Path(os.environ["EXPECTED_FIXTURE"]).read_text()
print(json.dumps({"argv": sys.argv[1:], "environment_exposes_key": any(expected in value for value in os.environ.values()), "helper_exit": result.returncode, "helper_stderr": result.stderr.decode(), "key_matches": json.loads(result.stdout)["headers"] == {"x-buildbuddy-api-key": [expected]}, "credential_path": os.environ["HEPTA_RBE_CREDENTIAL_FILE"]}))
sys.exit(37)
"""
            )
            executable.chmod(0o700)
            expected = root / "expected"
            paths = []
            for key in ("synthetic-api-key-1", "synthetic-api-key-2"):
                expected.write_text(key)
                result = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        WRAPPER.__file__,
                        "build",
                        "--",
                        "//fixture",
                    ],
                    env={
                        "PATH": os.environ["PATH"],
                        "CODEX_BAZEL_BIN": str(executable),
                        "BUILDBUDDY_API_KEY": key,
                        "EXPECTED_FIXTURE": str(expected),
                        "PYTHONDONTWRITEBYTECODE": "1",
                    },
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 37, result.stderr)
                observation = json.loads(result.stdout)
                self.assertEqual(
                    {
                        name: observation[name]
                        for name in (
                            "environment_exposes_key",
                            "helper_exit",
                            "helper_stderr",
                            "key_matches",
                        )
                    },
                    {
                        "environment_exposes_key": False,
                        "helper_exit": 0,
                        "helper_stderr": "",
                        "key_matches": True,
                    },
                )
                self.assertEqual(observation["argv"][0], "--batch")
                self.assertEqual(observation["argv"][-2:], ["--", "//fixture"])
                self.assertNotIn(key, result.stdout + result.stderr)
                paths.append(Path(observation["credential_path"]))
                self.assertFalse(paths[-1].exists())
            self.assertNotEqual(paths[0], paths[1])


if __name__ == "__main__":
    unittest.main()
