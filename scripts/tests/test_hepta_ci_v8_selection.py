"""Exercise production V8 feature selection through actual CI shard planning."""

import unittest

from scripts.hepta_ci_dependencies import execution_command, execution_shard


class V8SelectionTests(unittest.TestCase):
    def commands(self, packages, full_workspace, action):
        selected = {"packages": packages, "full_workspace": full_workspace}
        return [
            execution_command(
                {**selected, "packages": execution_shard(selected, i, 4)["packages"]},
                action,
            )
            for i in range(4)
        ]

    def test_full_workspace_keeps_all_tests_in_one_feature_unified_run(self):
        self.assertEqual(
            self.commands(["codex-core", "codex-v8-poc"], True, "test"),
            [
                [
                    "just",
                    "test",
                    "--locked",
                    "--workspace",
                    "--features",
                    "codex-v8-poc/sandbox",
                ],
                None,
                None,
                None,
            ],
        )

    def test_only_the_selected_wrapper_shard_receives_its_cargo_feature(self):
        self.assertEqual(
            self.commands(["codex-core", "codex-v8-poc"], False, "test"),
            [
                ["just", "test", "--locked", "-p", "codex-core"],
                [
                    "just",
                    "test",
                    "--locked",
                    "-p",
                    "codex-v8-poc",
                    "--features",
                    "codex-v8-poc/sandbox",
                ],
                None,
                None,
            ],
        )

    def test_lint_feature_is_a_cargo_argument_before_rustc_options(self):
        for full, selectors in (
            (False, ["-p", "codex-v8-poc"]),
            (True, ["--workspace"]),
        ):
            with self.subTest(full_workspace=full):
                self.assertEqual(
                    self.commands(["codex-v8-poc"], full, "clippy"),
                    [
                        [
                            "cargo",
                            "clippy",
                            "--locked",
                            *selectors,
                            "--all-targets",
                            "--features",
                            "codex-v8-poc/sandbox",
                            "--",
                            "-D",
                            "clippy::correctness",
                        ],
                        None,
                        None,
                        None,
                    ],
                )

    def test_format_and_plan_do_not_activate_build_features(self):
        self.assertEqual(
            self.commands(["codex-v8-poc"], False, "fmt"),
            [["cargo", "fmt", "-p", "codex-v8-poc", "--", "--check"], None, None, None],
        )
        self.assertEqual(
            self.commands(["codex-v8-poc"], True, "plan"),
            [None] * 4,
        )


if __name__ == "__main__":
    unittest.main()
