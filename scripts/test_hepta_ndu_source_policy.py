"""Exercise legacy caller checks against complete and sparse Git checkouts."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
POLICY = Path("scripts/hepta-ndu-source-policy.py")
WORKFLOW = Path(".github/workflows/blocking-ci.yml")


class NduSourcePolicyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "--quiet")
        self.write(POLICY, (ROOT / POLICY).read_text(encoding="utf-8"))
        self.write(
            Path("codex-rs/hepta-ndu/src/evaluator.rs"),
            "pub fn evaluate_candidates() {}\n",
        )
        self.write(
            Path("codex-rs/hepta-ndu/src/evaluator_tests.rs"),
            "fn original_caller() { evaluate_candidates(); }\n",
        )
        self.write(Path("codex-rs/safe/src/lib.rs"), "pub fn safe() {}\n")

    def write(self, path: Path, text: str) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def git(self, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", *args],
            cwd=self.root,
            env=self.env,
            check=True,
            input=stdin,
            capture_output=True,
            text=True,
        )

    def commit(self) -> None:
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Policy Fixture",
            "-c",
            "user.email=policy-fixture@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "--quiet",
            "-m",
            "policy fixture",
        )

    def policy(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-I", "-B", str(self.root / POLICY)],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
        )

    def test_original_allowed_callers_pass(self) -> None:
        self.commit()
        result = self.policy()
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (0, "PASS_NDU_LEGACY_CALLER_POLICY\n", ""),
        )

    def test_forbidden_caller_reports_original_location(self) -> None:
        self.write(
            Path("codex-rs/consumer/src/lib.rs"),
            "// consumer\nevaluate_candidates ();\n",
        )
        self.commit()
        result = self.policy()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"{Path('codex-rs/consumer/src/lib.rs')}:2", result.stderr)
        self.assertIn("use evaluate_candidates_with_policy", result.stderr)

    def test_missing_tracked_rust_fails_even_with_other_sources(self) -> None:
        self.write(Path("codex-rs/consumer/src/lib.rs"), "evaluate_candidates();\n")
        self.commit()
        (self.root / "codex-rs/consumer/src/lib.rs").unlink()
        result = self.policy()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("incomplete Rust checkout", result.stderr)
        self.assertIn(str(Path("codex-rs/consumer/src/lib.rs")), result.stderr)

    def test_empty_rust_inventory_fails(self) -> None:
        shutil.rmtree(self.root / "codex-rs")
        self.commit()
        result = self.policy()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no tracked Rust sources", result.stderr)

    def test_script_only_sparse_checkout_fails(self) -> None:
        self.commit()
        self.git("sparse-checkout", "set", "--no-cone", "--stdin", stdin=f"/{POLICY}\n")
        self.assertFalse((self.root / "codex-rs").exists())
        result = self.policy()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("incomplete Rust checkout", result.stderr)

    def test_scope_workflow_materializes_all_rust_sources(self) -> None:
        self.write(Path("codex-rs/top.rs"), "pub fn top() {}\n")
        self.write(
            Path("codex-rs/deep/nested/src/consumer.rs"), "evaluate_candidates();\n"
        )
        self.commit()
        lines = (ROOT / WORKFLOW).read_text(encoding="utf-8").splitlines()
        start = lines.index("          sparse-checkout: |") + 1
        patterns = []
        for line in lines[start:]:
            if not line.startswith("            "):
                break
            patterns.append(line.strip())
        self.git(
            "sparse-checkout",
            "set",
            "--no-cone",
            "--stdin",
            stdin="\n".join(patterns) + "\n",
        )
        self.assertTrue((self.root / "codex-rs/top.rs").is_file())
        self.assertTrue((self.root / "codex-rs/deep/nested/src/consumer.rs").is_file())
        result = self.policy()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            f"{Path('codex-rs/deep/nested/src/consumer.rs')}:1", result.stderr
        )
        self.assertNotIn("incomplete Rust checkout", result.stderr)

    def test_untracked_rust_is_still_scanned(self) -> None:
        self.commit()
        self.write(Path("codex-rs/untracked/src/lib.rs"), "evaluate_candidates();\n")
        result = self.policy()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"{Path('codex-rs/untracked/src/lib.rs')}:1", result.stderr)

    def test_unavailable_git_inventory_fails(self) -> None:
        self.commit()
        shutil.rmtree(self.root / ".git")
        result = self.policy()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cannot inventory tracked Rust sources", result.stderr)


if __name__ == "__main__":
    unittest.main()
