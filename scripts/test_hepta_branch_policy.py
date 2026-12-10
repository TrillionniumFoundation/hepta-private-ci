"""Exercise the branch-policy check embedded in the real contract workflow."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/hepta-contract-gate.yml"


class BranchPolicyTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="hepta-branch-policy-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / "docs").mkdir()
        (self.root / ".github/workflows").mkdir(parents=True)
        (self.root / "docs/branch-policy.json").write_text(
            json.dumps(
                {
                    "defaultBranch": "main",
                    "protectedBranches": ["main"],
                    "deprecatedPatterns": [
                        "integration/**",
                        "candidate/**",
                        "codex/**",
                        "vnext-main",
                    ],
                }
            ),
            encoding="utf-8",
        )
        workflow = WORKFLOW.read_text(encoding="utf-8")
        block = workflow.split("          python3 - <<'PY'\n", 1)[1]
        block = block.split("          PY\n", 1)[0]
        self.script = "\n".join(line[10:] for line in block.splitlines()) + "\n"

    def check(self, workflow):
        (self.root / ".github/workflows/candidate.yml").write_text(
            workflow, encoding="utf-8"
        )
        return subprocess.run(
            [sys.executable, "-c", self.script],
            cwd=self.root,
            text=True,
            capture_output=True,
            timeout=10,
        )

    def test_concrete_branch_in_inline_filter_matches_deprecated_glob(self):
        result = self.check(
            "on:\n  push:\n    branches: [integration/single-main-20260922]\n"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("integration/single-main-20260922", result.stderr)
        self.assertIn("matches integration/**", result.stderr)

    def test_multiline_filter_and_all_deprecated_patterns_are_checked(self):
        for branch in ("candidate/stage-one", "codex/fix/manifest", "vnext-main"):
            with self.subTest(branch=branch):
                result = self.check(
                    f"on:\n  push:\n    branches:\n      - '{branch}'\n"
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(branch, result.stderr)

    def test_shell_command_cannot_recreate_deprecated_full_ref(self):
        result = self.check(
            "jobs:\n  stage:\n    steps:\n"
            "      - run: git push origin HEAD:refs/heads/integration/foundation\n"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("integration/foundation matches integration/**", result.stderr)

    def test_main_hia_and_unrelated_branch_names_are_allowed(self):
        result = self.check(
            "on:\n  push:\n    branches: [main, hia/native, fix/integration-parser]\n"
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_glob_trigger_is_still_rejected(self):
        result = self.check("on:\n  push:\n    branches: ['candidate/**']\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("candidate/**", result.stderr)

    def test_branch_name_is_matched_as_a_complete_reference(self):
        result = self.check(
            "on:\n  push:\n    branches: [not-integration/example, vnext-main-suffix]\n"
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
