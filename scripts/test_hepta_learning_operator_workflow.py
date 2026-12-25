"""Check learning.operator gate wiring; native Rust execution remains required."""

from pathlib import Path
import re
import shlex
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/learning-operator-required.yml"


class LearningOperatorWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.source = WORKFLOW.read_text()

    def test_three_exact_owner_commands_keep_arguments_and_observe_real_tests(self):
        marker = "              --minimum-tests 1 -- \\\n"
        pieces = self.source.split(marker)
        self.assertEqual(len(pieces), 7)
        names = [
            "real_owner_decision_outcome_freeze_fit_registry_reload_and_withdrawal",
            "clean_agent_recall_replay_training_load_and_source_withdrawal",
            "real_owner_decision_outcome_freeze_fit_registry_reload_and_withdrawal",
        ]
        names = [value for name in names for value in (name, "source16d::" + name)]
        for piece, name in zip(pieces[1:], names, strict=True):
            command = "\n".join(piece.splitlines()[:4]).replace("\\\n", " ")
            self.assertEqual(
                shlex.split(command),
                [
                    "cargo",
                    "test",
                    "--manifest-path",
                    "codex-rs/Cargo.toml",
                    "--locked",
                    "-p",
                    "codex-hepta-agentd",
                    "--test",
                    "terminal_cell_owner",
                    name,
                    "--",
                    "--exact",
                    "--test-threads=1",
                ],
            )
        self.assertEqual(self.source.count("HEPTA_CI_LANE=source-head"), 4)
        self.assertEqual(self.source.count("HEPTA_CI_LANE=base-merge"), 2)
        self.assertIn(
            'BASE_SHA="${BASE_COMMIT}" TESTED_SHA="${MERGE_COMMIT}"',
            self.source,
        )

    def test_evidence_uploads_and_download_share_the_original_relative_directory(self):
        block = self.source.split(
            "      - name: Download both qualification receipts\n", 1
        )[1]
        block = block.split("      - name:", 1)[0]
        self.assertIn("          path: .hepta-evidence/learning-operator/\n", block)
        self.assertIn("          merge-multiple: true\n", block)
        uploads = self.source.split(
            "uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02"
        )[1:]
        self.assertEqual(len(uploads), 3)
        for upload in uploads:
            # Only the narrow evidence subtree is uploaded, never all hidden files.
            step = upload.split("      - name:", 1)[0]
            self.assertIn("path: .hepta-evidence/learning-operator/", step)
            self.assertIn("include-hidden-files: true", step)
            self.assertIn("if-no-files-found: error", step)
        self.assertNotIn("          path: .\n", block)

    def test_original_lane_requirements_and_coverage_floor_are_not_relaxed(self):
        self.assertIn("  workflow_call:\n", self.source)
        self.assertNotIn("continue-on-error:", self.source)
        self.assertIn("            --fail-under-lines 85 \\", self.source)
        self.assertIn('test "${EXACT_RESULT}" = success', self.source)
        self.assertIn('test "${MERGE_RESULT}" = success', self.source)
        required = self.source.split("  required:\n", 1)[1]
        self.assertRegex(
            required, r"needs:\n      - exact-source\n      - synthetic-merge"
        )
        self.assertIn(
            'git diff --check "${BASE_COMMIT}" "${MERGE_COMMIT}"',
            self.source,
        )
        self.assertEqual(len(re.findall(r"toolchain: 1\.99\.0", self.source)), 2)
        self.assertEqual(self.source.count("nextest@0.9.146"), 2)

    def test_default_and_explicit_compatibility_commands_are_both_retained(self):
        logical = self.source.replace("\\\n", "")
        self.assertRegex(
            logical,
            r"cargo test --manifest-path codex-rs/Cargo.toml --locked\s+"
            r"-p codex-hepta-bellman-operator\s*\n",
        )
        self.assertRegex(
            logical,
            r"cargo test --manifest-path codex-rs/Cargo.toml --locked\s+"
            r"-p codex-hepta-bellman-operator --features compatibility-api",
        )
        self.assertIn("test_hepta_learning_operator_merge.py", self.source)
        self.assertIn("python3 -O -m unittest discover", self.source)

    def test_both_profiles_keep_distinct_outside_checkout_execution_receipts(self):
        for profile in ("owner", "source16d-owner"):
            for index in (1, 2, 3):
                self.assertEqual(
                    self.source.count(
                        "RUNNER_TEMP}/learning-operator-"
                        + profile
                        + "-"
                        + str(index)
                        + ".json"
                    ),
                    1,
                )
        self.assertNotIn("--ignored", self.source)


if __name__ == "__main__":
    unittest.main()
