"""The pinned driver must build from a lock before the original UI command."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from with_pinned_clippy import prepare_locked_driver


class LockedDriverTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.package = self.root / "lint"
        bootstrap = self.package / "driver-bootstrap"
        bootstrap.mkdir(parents=True)
        (bootstrap / "Cargo.toml").write_text(
            '[dependencies]\ndylint_driver = "=5.0.0"\n', encoding="utf-8"
        )
        (bootstrap / "Cargo.lock").write_text("version = 4\n", encoding="utf-8")
        self.sysroot = self.root / "sysroot"
        self.sysroot.mkdir()
        self.output = self.root / "output"
        self.output.mkdir()
        self.commands = []
        self.version = "5.0.0"
        self.fail_build = False
        self.environment = {
            "PATH": os.environ["PATH"], "KEEP": "unchanged",
            "CARGO": "parent-cargo", "RUSTC": "parent-rustc",
            "RUSTUP_TOOLCHAIN": "parent-toolchain", "RUSTFLAGS": "--cfg retained",
        }

    def run_command(self, command, **kwargs):
        self.commands.append((command, kwargs))
        if command[3:] == ["rustc", "-vV"]:
            text = "rustc 1.92.0-nightly\nhost: x86_64-unknown-linux-gnu\n"
        elif command[3:] == ["rustc", "--print", "sysroot"]:
            text = str(self.sysroot) + "\n"
        elif command[3:5] == ["cargo", "build"]:
            if self.fail_build:
                raise subprocess.CalledProcessError(101, command)
            target = Path(command[command.index("--target-dir") + 1])
            binary = target / "debug" / (
                "argument-comment-lint-driver" + (".exe" if sys.platform == "win32" else "")
            )
            binary.parent.mkdir(parents=True)
            binary.write_bytes(b"compiled driver fixture")
            binary.chmod(0o755)
            text = ""
        else:
            self.assertEqual(command[-1], "-V")
            text = "dylint-driver " + self.version + "\n"
        return subprocess.CompletedProcess(command, 0, text, "")

    def prepare(self):
        with patch("with_pinned_clippy.subprocess.run", side_effect=self.run_command):
            return prepare_locked_driver(
                self.package, "nightly-2025-09-18", self.output, self.environment
            )

    def test_locked_build_publishes_only_its_new_binary_and_preserves_parent_environment(self):
        original = self.environment.copy()
        lock = self.package / "driver-bootstrap/Cargo.lock"
        before = lock.read_bytes()
        drivers = self.prepare()
        build = next(item for item in self.commands if item[0][3:5] == ["cargo", "build"])
        self.assertIn("--locked", build[0])
        self.assertEqual(build[0][build[0].index("--manifest-path") + 1],
                         str(self.package / "driver-bootstrap/Cargo.toml"))
        self.assertEqual(build[1]["cwd"], self.output)
        self.assertTrue(build[1]["env"]["RUSTFLAGS"].startswith("--cfg retained "))
        for name in ("CARGO", "RUSTC", "RUSTUP_TOOLCHAIN"):
            self.assertNotIn(name, build[1]["env"])
        self.assertEqual(self.environment, original)
        self.assertEqual(lock.read_bytes(), before)
        self.assertEqual(
            (drivers / "nightly-2025-09-18-x86_64-unknown-linux-gnu/dylint-driver").read_bytes(),
            b"compiled driver fixture",
        )

    def test_missing_lock_stops_before_any_driver_build(self):
        (self.package / "driver-bootstrap/Cargo.lock").unlink()
        with self.assertRaisesRegex(ValueError, "committed Cargo.lock"):
            self.prepare()
        self.assertEqual(self.commands, [])

    def test_failed_locked_build_cannot_publish_a_driver(self):
        self.fail_build = True
        with self.assertRaises(subprocess.CalledProcessError):
            self.prepare()
        self.assertFalse((self.output / "drivers").exists())

    def test_wrong_built_driver_version_cannot_be_published(self):
        self.version = "6.0.0"
        with self.assertRaisesRegex(ValueError, "different version"):
            self.prepare()
        self.assertFalse((self.output / "drivers").exists())


if __name__ == "__main__":
    unittest.main()
