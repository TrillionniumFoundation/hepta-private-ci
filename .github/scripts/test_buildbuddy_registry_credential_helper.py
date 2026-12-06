#!/usr/bin/env python3
"""Behavioral checks for the proposed credential transport boundary."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PATH = Path(__file__).resolve().parent / "buildbuddy_registry_credential_helper.py"
SPEC = importlib.util.spec_from_file_location("registry_helper", PATH)
HELPER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(HELPER)
ENVIRONMENT = {
    "HEPTA_RBE_PRIVATE_REGISTRY": "true",
    "HEPTA_RBE_PRIVATE_IMAGE": "ghcr.io/trillionniumfoundation/hepta-rbe-openssh@sha256:"
    + "a" * 64,
}
CREDENTIALS = {
    "schema": "hepta.buildbuddy.credentials.v1",
    "BUILDBUDDY_API_KEY": "fixture-api-key",
    "HEPTA_RBE_REGISTRY_USERNAME": "fixture-reader",
    "HEPTA_RBE_REGISTRY_PASSWORD": "fixture-package-token",
}
REQUEST = {"uri": "https://remote.buildbuddy.io" + HELPER.EXECUTION_SERVICE}


@unittest.skipUnless(os.name == "posix", "POSIX private-file qualification")
class CredentialTransportTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hepta-helper-test-")
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "credentials.json"
        self.path.touch(mode=0o600)
        self.write_credentials(CREDENTIALS)
        self.environment = {
            **ENVIRONMENT,
            "HEPTA_RBE_CREDENTIAL_FILE": str(self.path),
        }

    def write_credentials(self, credentials):
        self.path.write_text(json.dumps(credentials))

    def test_execution_receives_only_expected_headers_and_short_expiry(self):
        result = HELPER.response(REQUEST, self.environment, now=0)
        self.assertEqual(result["expires"], "1970-01-01T00:01:00Z")
        self.assertEqual(
            result["headers"],
            {
                "x-buildbuddy-api-key": ["fixture-api-key"],
                "x-buildbuddy-platform.container-registry-username": ["fixture-reader"],
                "x-buildbuddy-platform.container-registry-password": [
                    "fixture-package-token"
                ],
            },
        )

    def test_other_services_do_not_receive_registry_credentials(self):
        for service in (
            "build.bazel.remote.execution.v2.Capabilities",
            "build.bazel.remote.execution.v2.ContentAddressableStorage",
            "build.bazel.remote.execution.v2.ActionCache",
            "google.bytestream.ByteStream",
            "google.devtools.build.v1.PublishBuildEvent",
            "build.bazel.remote.asset.v1.Fetch",
            "build.bazel.remote.execution.v2.ExecutionUnexpected",
        ):
            with self.subTest(service=service):
                result = HELPER.response(
                    {"uri": "https://remote.buildbuddy.io/" + service}, self.environment
                )
                self.assertEqual(
                    result["headers"], {"x-buildbuddy-api-key": ["fixture-api-key"]}
                )

    def test_similar_or_plaintext_origins_cannot_obtain_credentials(self):
        for origin in (
            "http://remote.buildbuddy.io",
            "grpc://remote.buildbuddy.io",
            "https://openai.buildbuddy.io",
            "https://remote.buildbuddy.io.example.org",
            "https://remote.buildbuddy.io:444",
            "https://username@remote.buildbuddy.io",
            "https://remote.buildbuddy.io@elsewhere.example",
        ):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                HELPER.response(
                    {"uri": origin + HELPER.EXECUTION_SERVICE}, self.environment
                )
        for suffix in ("?query=credential", "#fragment"):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                HELPER.response({"uri": REQUEST["uri"] + suffix}, self.environment)

    def test_private_mode_requires_fixed_package_and_immutable_digest(self):
        for image in (
            "ghcr.io/trillionniumfoundation/hepta-rbe-openssh:latest",
            "ghcr.io/another-owner/hepta-rbe-openssh@sha256:" + "a" * 64,
            "ghcr.io/trillionniumfoundation/other@sha256:" + "a" * 64,
            ENVIRONMENT["HEPTA_RBE_PRIVATE_IMAGE"] + "\n",
        ):
            env = {**self.environment, "HEPTA_RBE_PRIVATE_IMAGE": image}
            with self.subTest(image=image), self.assertRaises(ValueError):
                HELPER.response(REQUEST, env)
        with self.assertRaises(ValueError):
            HELPER.response(
                REQUEST, {**self.environment, "HEPTA_RBE_PRIVATE_REGISTRY": "false"}
            )

    def test_absent_or_header_injecting_values_fail_closed(self):
        for key in (
            "BUILDBUDDY_API_KEY",
            "HEPTA_RBE_REGISTRY_USERNAME",
            "HEPTA_RBE_REGISTRY_PASSWORD",
        ):
            for value in (
                None,
                "",
                "line\r\nother-header:value",
                "\u00e9",
                "with space",
            ):
                self.write_credentials({**CREDENTIALS, key: value})
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    HELPER.response(REQUEST, self.environment)

    def test_request_extension_does_not_modify_headers(self):
        request = {**REQUEST, "future-extension": {"ignored": True}}
        self.assertEqual(
            HELPER.response(request, self.environment, now=0),
            HELPER.response(REQUEST, self.environment, now=0),
        )

    def test_subprocess_get_reads_private_file_and_returns_only_to_pipe(self):
        command = [sys.executable, "-B", str(PATH), "get"]
        result = subprocess.run(
            command,
            input=json.dumps(REQUEST).encode(),
            env={"PATH": os.defpath, **self.environment},
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, b"")
        self.assertNotIn("fixture-package-token", " ".join(command))
        self.assertEqual(
            json.loads(result.stdout)["headers"][
                "x-buildbuddy-platform.container-registry-password"
            ],
            ["fixture-package-token"],
        )

    def test_subprocess_errors_never_echo_credential_values(self):
        cases = [b"{", b"x" * 16385, json.dumps(REQUEST).encode()]
        credentials = copy.copy(CREDENTIALS)
        credentials["HEPTA_RBE_REGISTRY_PASSWORD"] += "\ninvalid"
        self.write_credentials(credentials)
        for raw in cases:
            with self.subTest(length=len(raw)):
                result = subprocess.run(
                    [sys.executable, "-B", str(PATH), "get"],
                    input=raw,
                    env={"PATH": os.defpath, **self.environment},
                    capture_output=True,
                    check=False,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(
                    result.stderr, b"BuildBuddy credential request refused.\n"
                )

    def test_credentials_in_client_environment_are_rejected(self):
        for key in HELPER.SECRET_KEYS:
            with self.subTest(key=key), self.assertRaises(ValueError):
                HELPER.response(REQUEST, {**self.environment, key: CREDENTIALS[key]})

    def test_shared_permissions_fail_closed(self):
        for mode in (0o644, 0o640, 0o666):
            self.path.chmod(mode)
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                HELPER.response(REQUEST, self.environment)
        self.path.chmod(0o600)
        self.path.parent.chmod(0o755)
        with self.assertRaises(ValueError):
            HELPER.response(REQUEST, self.environment)
        self.path.parent.chmod(0o700)

    def test_symlinks_and_hardlinks_fail_closed(self):
        original = self.path.with_name("original.json")
        self.path.rename(original)
        self.path.symlink_to(original)
        with self.assertRaises(OSError):
            HELPER.response(REQUEST, self.environment)
        self.path.unlink()
        os.link(original, self.path)
        with self.assertRaises(ValueError):
            HELPER.response(REQUEST, self.environment)

    def test_nonregular_oversized_or_malformed_files_fail_closed(self):
        for raw in ("x" * 16385, "{", "[]", '{"schema":"unexpected"}'):
            self.path.write_text(raw)
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                HELPER.response(REQUEST, self.environment)
        self.path.unlink()
        os.mkfifo(self.path, 0o600)
        with self.assertRaises(ValueError):
            HELPER.response(REQUEST, self.environment)

    def test_deleted_credentials_fail_with_constant_error(self):
        self.path.unlink()
        result = subprocess.run(
            [sys.executable, "-B", str(PATH), "get"],
            input=json.dumps(REQUEST).encode(),
            env={"PATH": os.defpath, **self.environment},
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(result.stderr, b"BuildBuddy credential request refused.\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
