"""Exercise the verified archive profile through native test-command selection."""

import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import hepta_ci_v8


SPEC = importlib.util.spec_from_file_location(
    "v8_profile_ci", Path(__file__).with_name("hepta_ci_dependencies.py")
)
CI = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = CI
SPEC.loader.exec_module(CI)
ROOT = Path(__file__).resolve().parents[1]
PROFILE = "ptrcomp_sandbox_release"


class V8FeatureProfileTests(unittest.TestCase):
    def test_resolved_pair_enables_poc_feature_in_intact_workspace_run(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "environment"
            with (
                patch.object(
                    hepta_ci_v8.subprocess,
                    "check_output",
                    return_value="host: x86_64-unknown-linux-gnu\n",
                ),
                patch(
                    "codex_package.v8.resolve_codex_v8_cargo_env",
                    return_value={
                        "RUSTY_V8_ARCHIVE": "/verified/library.a.gz",
                        "RUSTY_V8_SRC_BINDING_PATH": "/verified/binding.rs",
                    },
                ),
            ):
                hepta_ci_v8.configure_v8(ROOT, output)
            environment = dict(
                line.split("=", 1) for line in output.read_text().splitlines()
            )
        selected = {
            "packages": ["codex-code-mode-runtime", "codex-v8-poc", "other"],
            "full_workspace": True,
        }
        self.assertEqual(
            CI.execution_command(
                selected, "test", v8_profile=environment["HEPTA_CI_V8_ARTIFACT_PROFILE"]
            ),
            [
                "just",
                "test",
                "--locked",
                "--workspace",
                "--features",
                "codex-v8-poc/sandbox",
            ],
        )

    def test_scoped_poc_and_clippy_retain_the_exact_owner_selection(self):
        selected = {"packages": ["codex-v8-poc"], "full_workspace": False}
        self.assertEqual(
            CI.execution_command(selected, "test", v8_profile=PROFILE),
            [
                "just",
                "test",
                "--locked",
                "-p",
                "codex-v8-poc",
                "--features",
                "codex-v8-poc/sandbox",
            ],
        )
        self.assertEqual(
            CI.execution_command(selected, "clippy", v8_profile=PROFILE),
            [
                "cargo",
                "clippy",
                "--locked",
                "-p",
                "codex-v8-poc",
                "--features",
                "codex-v8-poc/sandbox",
                "--all-targets",
                "--",
                "-D",
                "clippy::correctness",
            ],
        )

    def test_source_build_or_other_owners_do_not_gain_unselected_features(self):
        for packages, profile in ((["codex-v8-poc"], None), (["other"], PROFILE)):
            with self.subTest(packages=packages, profile=profile):
                self.assertEqual(
                    CI.execution_command(
                        {"packages": packages, "full_workspace": False},
                        "test",
                        v8_profile=profile,
                    ),
                    ["just", "test", "--locked", "-p", packages[0]],
                )

    def test_profile_does_not_change_formatting_or_launch_empty_shards(self):
        selected = {"packages": ["codex-v8-poc"], "full_workspace": True}
        self.assertEqual(
            CI.execution_command(selected, "fmt", v8_profile=PROFILE),
            ["cargo", "fmt", "--all", "--", "--check"],
        )
        self.assertIsNone(CI.execution_command(selected, "plan", v8_profile=PROFILE))
        self.assertIsNone(
            CI.execution_command(
                {**selected, "packages": []}, "test", v8_profile=PROFILE
            )
        )

    def test_unrecognized_profile_is_rejected_before_build(self):
        with self.assertRaisesRegex(ValueError, "unknown verified V8 artifact profile"):
            CI.execution_command(
                {"packages": ["codex-v8-poc"], "full_workspace": True},
                "test",
                v8_profile="unknown",
            )


if __name__ == "__main__":
    unittest.main()
