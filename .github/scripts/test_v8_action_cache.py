import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import v8_action_cache as cache


class CacheIdentityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "source"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Cache identity test")
        self.git("config", "user.email", "cache-test@example.invalid")
        (self.root / ".bazelversion").write_text("9.0.0\n")
        self.git("add", ".")
        self.git("commit", "-qm", "fixed input")
        self.env = {
            "RUNNER_OS": "Linux",
            "RUNNER_ARCH": "X64",
            "ImageOS": "ubuntu24",
            "ImageVersion": "20261129.29",
            "V8_MKSNAPSHOT_CONFIG": "v8-native-mksnapshot",
            "V8_CACHE_MATRIX": json.dumps(
                {
                    "runner": "ubuntu-24.04",
                    "bazel_config": "ci-v8-native",
                    "platform": "linux_amd64",
                    "sandbox": True,
                    "target": "x86_64-unknown-linux-gnu",
                    "v8_cpu": "x64",
                    "variant": "ptrcomp-sandbox",
                }
            ),
        }
        self.path = Path(self.temp.name) / "cache"

    def git(self, *args: str) -> str:
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def inputs(self) -> dict[str, object]:
        return cache.checked_inputs(self.root, self.env)

    def test_same_tree_has_same_key_despite_new_commit(self) -> None:
        before = cache.namespace(self.inputs())
        self.git("commit", "--allow-empty", "-qm", "same tree")
        self.assertEqual(before, cache.namespace(self.inputs()))

    def test_every_tracked_change_invalidates_even_outside_known_build_paths(
        self,
    ) -> None:
        before = cache.namespace(self.inputs())
        (self.root / "new-toolchain.bzl").write_text("# new build input\n")
        self.git("add", ".")
        self.git("commit", "-qm", "new input")
        self.assertNotEqual(before, cache.namespace(self.inputs()))

    def test_dirty_tracked_and_untracked_inputs_are_refused(self) -> None:
        for path in [self.root / ".bazelversion", self.root / "untracked.bzl"]:
            with self.subTest(path=path.name):
                old = path.read_bytes() if path.exists() else None
                path.write_text("unbound input\n")
                with self.assertRaisesRegex(ValueError, "clean checkout"):
                    self.inputs()
                if old is None:
                    path.unlink()
                else:
                    path.write_bytes(old)

    def test_runner_image_matrix_and_generator_cannot_share_namespace(self) -> None:
        base = self.inputs()
        for field in base:
            changed = copy.deepcopy(base)
            changed[field] = (
                {"different": True} if isinstance(changed[field], dict) else "different"
            )
            with self.subTest(field=field):
                self.assertNotEqual(cache.namespace(base), cache.namespace(changed))

    def test_missing_runner_and_generator_inputs_are_refused(self) -> None:
        for key in self.env:
            altered = dict(self.env)
            del altered[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                cache.checked_inputs(self.root, altered)

    def test_unknown_matrix_schema_and_generator_are_refused(self) -> None:
        for key, value in [
            ("V8_CACHE_MATRIX", "{}"),
            ("V8_MKSNAPSHOT_CONFIG", "cross-target"),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                cache.checked_inputs(self.root, dict(self.env, **{key: value}))

    def test_cache_miss_then_copy_restore_preserves_payload_bytes(self) -> None:
        inputs = self.inputs()
        cache.admit_cache(self.path, inputs, "")
        (self.path / "payload").write_bytes(bytes(range(256)))
        restored = Path(self.temp.name) / "restored"
        shutil.copytree(self.path, restored)
        cache.admit_cache(restored, inputs, cache.namespace(inputs) + "123-2")
        self.assertEqual((restored / "payload").read_bytes(), bytes(range(256)))

    def test_different_key_and_invalid_run_suffix_are_refused(self) -> None:
        inputs = self.inputs()
        cache.admit_cache(self.path, inputs, "")
        for key in [
            "unrelated-123-2",
            cache.namespace(inputs) + "123-2-extra",
            cache.namespace(inputs),
        ]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "key"):
                cache.admit_cache(self.path, inputs, key)

    def test_wrong_manifest_is_refused_without_changing_bytes(self) -> None:
        inputs = self.inputs()
        self.path.mkdir()
        manifest = self.path / cache.MANIFEST
        manifest.write_bytes(b"{}\n")
        with self.assertRaisesRegex(ValueError, "manifest"):
            cache.admit_cache(self.path, inputs, cache.namespace(inputs) + "123-2")
        self.assertEqual(manifest.read_bytes(), b"{}\n")

    def test_missing_manifest_and_unidentified_miss_bytes_are_refused(self) -> None:
        inputs = self.inputs()
        self.path.mkdir()
        (self.path / "unidentified").write_bytes(b"retained")
        with self.assertRaisesRegex(ValueError, "manifest"):
            cache.admit_cache(self.path, inputs, cache.namespace(inputs) + "123-2")
        with self.assertRaisesRegex(ValueError, "Unidentified"):
            cache.admit_cache(self.path, inputs, "")
        self.assertEqual((self.path / "unidentified").read_bytes(), b"retained")

    def test_symlink_root_and_manifest_are_refused(self) -> None:
        inputs = self.inputs()
        real = Path(self.temp.name) / "real"
        real.mkdir()
        self.path.symlink_to(real, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            cache.admit_cache(self.path, inputs, "")
        self.path.unlink()
        self.path.mkdir()
        target = real / "manifest"
        target.write_bytes(cache.canonical(inputs))
        (self.path / cache.MANIFEST).symlink_to(target)
        with self.assertRaisesRegex(ValueError, "regular input manifest"):
            cache.admit_cache(self.path, inputs, cache.namespace(inputs) + "123-2")

    def test_real_cli_binds_before_restore_and_refuses_changed_inputs_before_save(
        self,
    ) -> None:
        runtime = Path(self.temp.name) / "runtime"
        runtime.mkdir()
        output = runtime / "github-output"
        env = dict(
            os.environ,
            **self.env,
            GITHUB_WORKSPACE=str(self.root),
            RUNNER_TEMP=str(runtime),
            GITHUB_OUTPUT=str(output),
            GITHUB_RUN_ID="123",
            GITHUB_RUN_ATTEMPT="2",
        )

        def run(operation: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [sys.executable, cache.__file__, operation],
                env=env,
                capture_output=True,
                text=True,
            )

        self.assertEqual(run("prepare").returncode, 0)
        values = dict(line.split("=", 1) for line in output.read_text().splitlines())
        self.assertEqual(values["key"], values["restore_prefix"] + "123-2")
        self.assertFalse(Path(values["cache_path"]).exists())
        self.assertEqual(run("admit").returncode, 0)
        self.assertEqual(run("check").returncode, 0)
        manifest = Path(values["cache_path"]) / cache.MANIFEST
        before = manifest.read_bytes()
        (self.root / ".bazelversion").write_text("different\n")
        failed = run("check")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("clean checkout", failed.stderr)
        self.assertEqual(manifest.read_bytes(), before)

    def test_helper_edits_schedule_the_affected_canary(self) -> None:
        import v8_canary_changes as changes

        for path in [
            ".github/scripts/v8_action_cache.py",
            ".github/scripts/test_v8_action_cache.py",
        ]:
            with self.subTest(path=path):
                self.assertEqual(changes.matching_canary_paths({path}), {path})
                self.assertEqual(changes.matching_windows_source_paths({path}), set())


if __name__ == "__main__":
    unittest.main()
