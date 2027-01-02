"""Regressions for recorded runtime builds with a quiet CI executor."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "runtime_record_under_test",
    Path(__file__).resolve().parents[1] / "hepta_ci_runtime_binaries.py",
)
runtime = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runtime)


class RecordedBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.workspace = self.root / "repo" / "codex-rs"
        self.workspace.mkdir(parents=True)
        self.output = self.root / "records" / "runtime-build.json"
        self.output.parent.mkdir()
        self.log = self.output.with_name(self.output.name + "." + "a" * 32 + ".log")
        self.data = b'{"reason":"build-finished","success":true}\n'
        self.log.write_bytes(self.data)
        self.command = ["cargo", "build", "--locked", "-p", "codex-arg0"]
        identity = {"commit": "7" * 40, "tree": "8" * 40, "parents": [], "dirty": False}
        self.record = {
            "schema_version": 1,
            "status": "passed",
            "command_exit_code": 0,
            "exit_code": 0,
            "returncode": 0,
            "timed_out": False,
            "output_limit_exceeded": False,
            "command": self.command,
            "working_directory": str(self.workspace.resolve()),
            "before": identity,
            "after": copy.deepcopy(identity),
            "tested_sha": identity["commit"],
            "log_file": self.log.name,
            "log_bytes": len(self.data),
            "log_sha256": hashlib.sha256(self.data).hexdigest(),
        }
        self.save()

    def save(self):
        self.output.write_text(json.dumps(self.record), encoding="utf-8")

    def read(self):
        return runtime.recorded_build_output(self.output, self.workspace, self.command)

    def test_complete_bound_log_is_the_recorded_result(self):
        self.assertEqual(self.read(), self.data.decode("utf-8"))

    def test_missing_record_cannot_use_unrecorded_console_output(self):
        self.output.unlink()
        with self.assertRaises(FileNotFoundError):
            self.read()

    def test_failed_incomplete_or_different_command_records_are_rejected(self):
        original = copy.deepcopy(self.record)
        mutations = [
            ("schema_version", True),
            ("status", "running"),
            ("status", "failed"),
            ("command_exit_code", 1),
            ("exit_code", False),
            ("returncode", -9),
            ("timed_out", True),
            ("output_limit_exceeded", True),
            ("command", ["cargo", "test"]),
            ("working_directory", str(self.root)),
        ]
        for key, value in mutations:
            with self.subTest(key=key, value=value):
                self.record = copy.deepcopy(original)
                self.record[key] = value
                self.save()
                with self.assertRaises(ValueError):
                    self.read()

    def test_changed_dirty_or_unbound_source_identity_is_rejected(self):
        original = copy.deepcopy(self.record)
        for mutation in ("dirty", "after", "tested", "missing"):
            with self.subTest(mutation=mutation):
                self.record = copy.deepcopy(original)
                if mutation == "dirty":
                    self.record["before"]["dirty"] = True
                    self.record["after"]["dirty"] = True
                elif mutation == "after":
                    self.record["after"]["tree"] = "9" * 40
                elif mutation == "tested":
                    self.record["tested_sha"] = "9" * 40
                else:
                    self.record.pop("before")
                self.save()
                with self.assertRaises(ValueError):
                    self.read()

    def test_log_identity_rejects_wrong_bytes_length_and_digest(self):
        original = copy.deepcopy(self.record)
        for mutation in ("bytes", "short", "long", "digest"):
            with self.subTest(mutation=mutation):
                self.record = copy.deepcopy(original)
                self.log.write_bytes(self.data)
                if mutation == "bytes":
                    self.log.write_bytes(self.data.replace(b"true", b"null"))
                elif mutation == "short":
                    self.log.write_bytes(self.data[:-1])
                elif mutation == "long":
                    self.log.write_bytes(self.data + b"x")
                else:
                    self.record["log_sha256"] = "0" * 64
                self.save()
                with self.assertRaises(ValueError):
                    self.read()

    def test_log_binding_rejects_other_paths_and_unbounded_sizes(self):
        original = copy.deepcopy(self.record)
        mutations = [
            ("log_file", str(self.log)),
            ("log_file", "../" + self.log.name),
            ("log_file", "other." + "a" * 32 + ".log"),
            ("log_file", self.output.name + ".not-an-invocation.log"),
            ("log_bytes", True),
            ("log_bytes", -1),
            ("log_bytes", 64 * 1024 * 1024 + 1),
            ("log_sha256", "bad"),
        ]
        for key, value in mutations:
            with self.subTest(key=key, value=value):
                self.record = copy.deepcopy(original)
                self.record[key] = value
                self.save()
                with self.assertRaises(ValueError):
                    self.read()

    @unittest.skipUnless(hasattr(os, "symlink"), "requires symlink support")
    def test_log_and_record_symlinks_are_rejected(self):
        for path in (self.log, self.output):
            with self.subTest(path=path.name):
                saved = path.with_name(path.name + ".saved")
                path.rename(saved)
                path.symlink_to(saved)
                try:
                    with self.assertRaises(ValueError):
                        self.read()
                finally:
                    path.unlink()
                    saved.rename(path)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires a POSIX FIFO")
    def test_nonregular_log_is_rejected_without_waiting_for_a_writer(self):
        self.log.unlink()
        os.mkfifo(self.log)
        with self.assertRaises(ValueError):
            self.read()

    def test_real_quiet_executor_delivers_the_required_compiler_artifact(self):
        # The compiler is a small process fixture; the executor, source checks,
        # subprocesses, result files and producer/consumer boundary are real.
        repo = self.workspace.parent
        manifest = self.workspace / "arg0" / "Cargo.toml"
        source = self.workspace / "arg0" / "src" / "bin" / "test_arg0_preflight.rs"
        source.parent.mkdir(parents=True)
        source.write_text("fn main() {}\n", encoding="utf-8")
        manifest.write_text(
            '[package]\nname="codex-arg0"\nversion="0.0.0"\n',
            encoding="utf-8",
        )
        (self.workspace / "Cargo.toml").write_text(
            '[workspace]\nmembers=["arg0"]\n', encoding="utf-8"
        )

        def git(*args):
            return subprocess.check_output(
                ["git", "-C", str(repo), *args],
                text=True,
                stderr=subprocess.PIPE,
            ).strip()

        git("init", "-q")
        git("config", "user.name", "Runtime record regression")
        git("config", "user.email", "ci@example.invalid")
        git("config", "maintenance.auto", "false")
        git("config", "gc.auto", "0")
        git("add", ".")
        git("commit", "-qm", "runtime fixture")
        head = git("rev-parse", "HEAD")
        target_directory = self.root / "target"
        binary = target_directory / "debug" / "test_arg0_preflight"
        target = {
            "name": "test_arg0_preflight",
            "kind": ["bin"],
            "src_path": str(source),
        }
        package = {
            "id": "path+" + manifest.parent.as_uri() + "#codex-arg0@0.0.0",
            "name": "codex-arg0",
            "manifest_path": str(manifest),
            "targets": [target],
        }
        metadata = {"target_directory": str(target_directory), "packages": [package]}
        artifact = {
            "reason": "compiler-artifact",
            "package_id": package["id"],
            "target": target,
            "profile": {"test": False},
            "executable": str(binary),
        }
        tools = self.root / "tools"
        tools.mkdir()
        cargo = tools / "cargo"
        cargo.write_text(
            "#!" + sys.executable + "\n"
            "import json,sys\nfrom pathlib import Path\n"
            "if sys.argv[1] == 'metadata':\n"
            " print(" + repr(json.dumps(metadata)) + ")\n"
            "elif sys.argv[1] == 'build':\n"
            " p=Path(" + repr(str(binary)) + ")\n"
            " p.parent.mkdir(parents=True,exist_ok=True)\n"
            " p.write_bytes(b'compiled runtime process fixture')\n"
            " p.chmod(0o755)\n"
            " print(" + repr(json.dumps(artifact)) + ")\n"
            " print('compiler diagnostic',file=sys.stderr)\n"
            "else: raise SystemExit(9)\n",
            encoding="utf-8",
        )
        cargo.chmod(0o755)
        record = self.output.parent / "actual.json"
        console = io.StringIO()
        environment = {
            "PATH": str(tools) + os.pathsep + os.environ.get("PATH", ""),
            "SOURCE_SHA": head,
            "TESTED_SHA": head,
            "BASE_SHA": head,
            "HEPTA_CI_LANE": "source-head",
        }
        with patch.dict(os.environ, environment), contextlib.redirect_stdout(console):
            artifacts = runtime.build_binaries(
                self.workspace, runtime.binary_plan(["codex-arg0"]), record
            )
        self.assertEqual(console.getvalue(), "")
        self.assertEqual(len(artifacts), 1)
        self.assertEqual(artifacts[0]["path"], str(binary))
        self.assertEqual(artifacts[0]["sha256"], runtime.file_digest(binary))
        actual = json.loads(
            record.with_name(record.name + ".runtime-build-0").read_text()
        )
        self.assertEqual(actual["status"], "passed")
        self.assertEqual(actual["before"], actual["after"])
        self.assertEqual(actual["tested_sha"], head)
        self.assertFalse(actual["before"]["dirty"])
        self.assertEqual(git("status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
