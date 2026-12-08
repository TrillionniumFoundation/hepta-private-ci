"""Cross-platform rejection checks that do not create POSIX resources."""

import unittest
from unittest.mock import patch

import buildbuddy_private_registry as private_registry
import buildbuddy_registry_credential_helper as helper


class PrivateRegistryPlatformBoundaryTests(unittest.TestCase):
    def test_windows_credential_reader_refuses_before_opening_a_file(self):
        with (
            patch.object(helper.os, "name", "nt"),
            patch.object(helper.os, "open") as open_file,
            self.assertRaises(ValueError),
        ):
            helper.read_credentials({"HEPTA_RBE_CREDENTIAL_FILE": "fixture"})
        open_file.assert_not_called()

    def test_non_linux_jobs_refuse_before_source_or_credential_access(self):
        environment = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": private_registry.REPOSITORY,
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_SHA": "b" * 40,
            "HEPTA_RBE_SOURCE_SHA": "b" * 40,
            "HEPTA_RBE_PRIVATE_IMAGE": "ghcr.io/trillionniumfoundation/hepta-rbe-openssh@sha256:"
            + "a" * 64,
        }
        for platform in ("Windows", "macOS", ""):
            with (
                self.subTest(platform=platform),
                patch.object(
                    private_registry,
                    "source_parents",
                    side_effect=AssertionError(
                        "source access before platform rejection"
                    ),
                ),
                patch.object(
                    private_registry,
                    "checked_value",
                    side_effect=AssertionError(
                        "credential access before platform rejection"
                    ),
                ),
                self.assertRaises(ValueError),
            ):
                private_registry.validate(
                    ["test"], {**environment, "RUNNER_OS": platform}
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
