import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from v8_canary_changes import changed_files
from v8_canary_changes import canary_required
from v8_canary_changes import merge_base
from v8_canary_changes import resolved_v8_version
from v8_canary_changes import windows_source_required


class V8CanaryChangesTest(unittest.TestCase):
    def test_native_cargo_smoke_uses_pinned_cargo_and_rustc(self) -> None:
        workflow = (
            Path(__file__).resolve().parent.parent / "workflows" / "v8-canary.yml"
        ).read_text()
        step = workflow.split("      - name: Smoke test staged artifact with Cargo", 1)[
            1
        ]
        step = step.split("      - name: Upload staged artifacts", 1)[0]
        self.assertIn('RUSTUP_TOOLCHAIN="${workspace_toolchain%% *}"', step)
        self.assertIn('RUSTC="$(dirname "${CARGO_1_95}")/rustc"', step)
        self.assertIn('"${CARGO_1_95}" "${cargo_args[@]}"', step)
        self.assertIn(
            'if [[ "${cargo_version}" != "cargo 1.96.0 "* || '
            '"${rustc_version}" != "rustc 1.96.0 "* ]]; then',
            step,
        )

    def test_resolved_v8_version(self) -> None:
        cargo_lock = b"""\
[[package]]
name = "other"
version = "1.0.0"

[[package]]
name = "v8"
version = "149.2.0"
"""

        self.assertEqual(resolved_v8_version(cargo_lock), "149.2.0")

    def test_unrelated_cargo_manifest_change_does_not_require_source_build(
        self,
    ) -> None:
        self.assertFalse(
            windows_source_required(
                {"codex-rs/Cargo.toml"},
                "149.2.0",
                "149.2.0",
            )
        )

    def test_v8_version_change_requires_source_build(self) -> None:
        self.assertTrue(windows_source_required(set(), "149.2.0", "150.0.0"))

    def test_module_helper_change_requires_source_build(self) -> None:
        self.assertTrue(
            windows_source_required(
                {".github/scripts/rusty_v8_module_bazel.py"},
                "149.2.0",
                "149.2.0",
            )
        )

    def test_shared_ci_setup_changes_require_canary_and_source_build(self) -> None:
        for path in (
            ".github/actions/setup-ci/action.yml",
            ".github/scripts/setup-dev-drive.ps1",
        ):
            with self.subTest(path=path):
                changed_files = {path}
                self.assertTrue(canary_required(changed_files, "149.2.0", "149.2.0"))
                self.assertTrue(
                    windows_source_required(changed_files, "149.2.0", "149.2.0")
                )

    def test_v8_poc_changes_require_canary(self) -> None:
        for path in (
            "codex-rs/v8-poc/BUILD.bazel",
            "codex-rs/v8-poc/Cargo.toml",
            "codex-rs/v8-poc/src/lib.rs",
        ):
            with self.subTest(path=path):
                self.assertTrue(canary_required({path}, "149.2.0", "149.2.0"))

    def test_v8_poc_bazel_sandbox_feature_change_requires_both_matrices(self) -> None:
        paths = {"codex-rs/v8-poc/BUILD.bazel"}
        self.assertTrue(canary_required(paths, "149.2.0", "149.2.0"))
        self.assertTrue(windows_source_required(paths, "149.2.0", "149.2.0"))

    def test_manual_dispatch_requires_source_build(self) -> None:
        self.assertTrue(
            windows_source_required(
                set(),
                "149.2.0",
                "149.2.0",
                force=True,
            )
        )

    def test_changed_files_excludes_changes_made_only_on_base_branch(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.run_git(root, "init", "--initial-branch=main")
            self.run_git(root, "config", "user.name", "Test User")
            self.run_git(root, "config", "user.email", "test@example.com")

            self.write_and_commit(root, "initial", "initial.txt")
            common = self.run_git(root, "rev-parse", "HEAD")
            self.run_git(root, "switch", "-c", "feature")
            self.run_git(root, "switch", "main")
            self.write_and_commit(root, "base-only", "base-only.txt")
            base = self.run_git(root, "rev-parse", "HEAD")

            self.run_git(root, "switch", "feature")
            self.write_and_commit(root, "feature-only", "feature-only.txt")
            head = self.run_git(root, "rev-parse", "HEAD")

            self.assertEqual(
                changed_files(base, head, root=root),
                {"feature-only.txt"},
            )
            self.assertEqual(merge_base(base, head, root=root), common)

    def test_unusable_historical_lock_requires_both_matrices(self) -> None:
        for lock in (None, "[not valid", 'package = "not a package list"'):
            with self.subTest(lock=lock), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                self.init_detector_repo(root)
                if lock is None:
                    self.write_and_commit(root, "initial", "initial.txt")
                else:
                    self.write_and_commit(root, lock, "codex-rs/Cargo.lock")
                base = self.run_git(root, "rev-parse", "HEAD")

                self.write_and_commit(
                    root,
                    '[[package]]\nname = "v8"\nversion = "149.2.0"\n',
                    "codex-rs/Cargo.lock",
                )
                result = self.run_detector(root, base, "HEAD")

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("canary_required=true", result.stdout.splitlines())
                self.assertIn(
                    "windows_source_required=true", result.stdout.splitlines()
                )

    def test_invalid_head_lock_fails_without_workflow_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.init_detector_repo(root)
            self.write_and_commit(root, "[invalid history", "codex-rs/Cargo.lock")
            base = self.run_git(root, "rev-parse", "HEAD")
            self.write_and_commit(
                root,
                '[[package]]\nname = "v8"\nversion = false\n',
                "codex-rs/Cargo.lock",
            )

            result = self.run_detector(root, base, "HEAD")

            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertIn("invalid v8 version", result.stderr)

    def init_detector_repo(self, root: Path) -> None:
        self.run_git(root, "init", "--initial-branch=main")
        self.run_git(root, "config", "user.name", "Test User")
        self.run_git(root, "config", "user.email", "test@example.com")
        (root / "codex-rs").mkdir()
        scripts = root / ".github" / "scripts"
        scripts.mkdir(parents=True)
        source = Path(__file__).with_name("v8_canary_changes.py")
        (scripts / source.name).write_bytes(source.read_bytes())

    def run_detector(
        self, root: Path, base: str, head: str
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                ".github/scripts/v8_canary_changes.py",
                "--base",
                base,
                "--head",
                head,
            ],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )

    def write_and_commit(self, root: Path, contents: str, path: str) -> None:
        (root / path).write_text(contents)
        self.run_git(root, "add", path)
        self.run_git(root, "commit", "-m", contents)

    def run_git(self, root: Path, *args: str) -> str:
        return subprocess.check_output(
            ["git", *args],
            cwd=root,
            stderr=subprocess.PIPE,
            text=True,
        ).strip()


if __name__ == "__main__":
    unittest.main()
