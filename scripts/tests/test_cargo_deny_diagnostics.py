"""The host diagnostic must remain complete, private and distinct from the Docker gate."""

import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import urllib.parse

from scripts import cargo_deny_diagnostics as diagnostic


class DiagnosticEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.root = self.directory / "cargo-deny-diagnostic"
        self.root.mkdir(mode=0o700)
        self.output = self.directory / "github-output"
        self.output.touch()
        self.environment = {
            "RUNNER_TEMP": str(self.directory),
            "GITHUB_OUTPUT": str(self.output),
            "EVIDENCE_GITHUB_TOKEN": "test-value-with-at-least-eight-characters",
        }
        source = {
            "head": "1" * 40,
            "tree": "2" * 40,
            "clean": True,
            "inputs_sha256": {name: "3" * 64 for name in diagnostic.INPUTS},
        }
        self.put("source-before.json", source)
        self.put("source-after.json", source)
        self.put(
            "ENVIRONMENT.json",
            {
                "binary_version": "cargo-deny 0.19.0",
                "binary_sha256": "4" * 64,
                "release_archive_sha256": diagnostic.ARCHIVE_SHA256,
                "cargo": "cargo 1.96.0 (test-build)",
                "rustc": "rustc 1.96.0 (test-build)",
            },
        )
        self.log(b"\x1b[31merror\x1b[0m: a dependency was rejected\n", code=7)

    def put(self, name, value):
        (self.root / name).write_text(json.dumps(value) + "\n", encoding="utf-8")

    def log(self, content, code=7):
        (self.root / "cargo-deny.log").write_bytes(content)
        self.put(
            "RESULT.json",
            {
                "command": [str(self.root / "cargo-deny"), *diagnostic.ARGUMENTS],
                "returncode": code,
                "exit_code": code,
                "capture_error": None,
                "scope": diagnostic.SCOPE,
                "original_blocking_gate_unchanged": True,
                "log_sha256": hashlib.sha256(content).hexdigest(),
            },
        )

    def rejected(self, code):
        with self.assertRaisesRegex(diagnostic.EvidenceError, code):
            diagnostic.collect(self.root, self.environment)
        self.assertFalse((self.root / "public").exists())
        self.assertEqual(self.output.read_bytes(), b"")

    def test_complete_nonzero_diagnostic_copies_original_bytes(self):
        originals = {
            name: (self.root / name).read_bytes() for name in diagnostic.LIMITS
        }
        receipt = diagnostic.collect(self.root, self.environment)
        self.assertEqual(receipt["diagnostic_exit_code"], 7)
        self.assertEqual(receipt["scope"], diagnostic.SCOPE)
        self.assertFalse(receipt["original_payloads_rewritten"])
        for name, content in originals.items():
            self.assertEqual((self.root / "public" / name).read_bytes(), content)
        self.assertEqual(
            {path.name for path in (self.root / "public").iterdir()},
            set(originals) | {"evidence-receipt.json"},
        )
        self.assertIn("safe_for_upload=true\n", self.output.read_text())

    def test_known_secret_and_encodings_are_never_published(self):
        secret = self.environment["EVIDENCE_GITHUB_TOKEN"]
        encoded = "".join(f"%{ord(character):02x}" for character in secret)
        for _ in range(3):
            encoded = urllib.parse.quote(encoded, safe="")
        for content in (
            secret.encode(),
            base64.b64encode(secret.encode()),
            encoded.encode(),
        ):
            with self.subTest(content=content):
                self.log(content)
                self.rejected("KNOWN_CREDENTIAL_FOUND")

    def test_credential_syntax_and_unrecognized_uris_are_rejected(self):
        samples = (
            b"Authorization: Bearer abcdefghijklmnop",
            b"-----BEGIN PRIVATE KEY-----",
            b"https://user:password@example.test/path",
            b"https://example.test/path?credential=hidden",
            b"https://example.test/path#unrecognized-data",
        )
        for content in samples:
            with self.subTest(content=content):
                self.log(content)
                self.rejected("CREDENTIAL|URI_")

    def test_invalid_utf8_and_nonterminal_controls_are_rejected(self):
        for content in (b"\xff", b"untrusted\x00record", b"\x1b]bad-control"):
            with self.subTest(content=content):
                self.log(content)
                self.rejected("NON_UTF8|UNSUPPORTED_CONTROL")

    def test_each_source_version_and_log_binding_is_required(self):
        changes = (
            (
                "source-after.json",
                "tree",
                "5" * 40,
                "SOURCE_IDENTITY_OR_INPUTS_CHANGED",
            ),
            ("source-before.json", "clean", False, "SOURCE_NOT_CLEAN"),
            ("ENVIRONMENT.json", "rustc", "rustc 1.95.0", "RUST_VERSION_MISMATCH"),
            (
                "ENVIRONMENT.json",
                "release_archive_sha256",
                "0" * 64,
                "DIAGNOSTIC_IDENTITY",
            ),
            ("RESULT.json", "log_sha256", "0" * 64, "LOG_IDENTITY_MISMATCH"),
            ("RESULT.json", "returncode", True, "INVALID_EXIT_METADATA"),
            (
                "RESULT.json",
                "capture_error",
                "POST_COMMAND_CAPTURE_FAILED",
                "INCOMPLETE",
            ),
            ("RESULT.json", "command", ["cargo-deny", "check"], "DIAGNOSTIC_COMMAND"),
        )
        for name, key, value, error in changes:
            with self.subTest(name=name, key=key):
                original = (self.root / name).read_bytes()
                document = json.loads(original)
                document[key] = value
                self.put(name, document)
                self.rejected(error)
                (self.root / name).write_bytes(original)

    def test_missing_file_symlink_hardlink_and_fifo_fail_without_upload(self):
        log = self.root / "cargo-deny.log"
        original = log.read_bytes()
        other = self.directory / "outside-log"
        other.write_bytes(original)
        for kind in ("missing", "symlink", "hardlink", "fifo"):
            with self.subTest(kind=kind):
                log.unlink()
                if kind == "symlink":
                    log.symlink_to(other)
                elif kind == "hardlink":
                    os.link(other, log)
                elif kind == "fifo":
                    os.mkfifo(log)
                self.rejected("MISSING_OR_UNREADABLE|NON_REGULAR")
                if kind != "missing":
                    log.unlink()
                log.write_bytes(original)

    def test_oversized_evidence_fails_before_publication(self):
        with mock.patch.dict(diagnostic.LIMITS, {"cargo-deny.log": 1}):
            self.rejected("EVIDENCE_SIZE_LIMIT")

    def test_nonprivate_directory_cannot_be_collected(self):
        self.root.chmod(0o755)
        self.rejected("NON_PRIVATE_EVIDENCE_DIRECTORY")

    def test_existing_public_directory_is_not_overwritten_or_authorized(self):
        public = self.root / "public"
        public.mkdir(mode=0o700)
        marker = public / "existing"
        marker.write_bytes(b"unchanged")
        with self.assertRaises(FileExistsError):
            diagnostic.collect(self.root, self.environment)
        self.assertEqual(marker.read_bytes(), b"unchanged")
        self.assertEqual(self.output.read_bytes(), b"")


class DiagnosticCommandTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repository = self.root / "repo"
        self.repository.mkdir()
        (self.repository / "codex-rs").mkdir()
        for path in diagnostic.INPUTS:
            (self.repository / path).write_text("fixed input\n")
        for arguments in (
            ["init", "-q"],
            ["add", "."],
            [
                "-c",
                "user.name=Evidence test",
                "-c",
                "user.email=evidence@example.test",
                "commit",
                "-q",
                "-m",
                "source",
            ],
        ):
            subprocess.run(
                ["git", *arguments],
                cwd=self.repository,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        self.output = self.root / "private"
        self.output.mkdir(mode=0o700)

    def run_script(self, script):
        return diagnostic.run_and_record(
            [sys.executable, "-c", script], self.repository, self.output
        )

    def test_real_command_nonzero_and_both_output_streams_are_retained(self):
        self.assertEqual(
            self.run_script(
                "import os; os.write(1,b'stdout\\n'); os.write(2,b'stderr\\n'); raise SystemExit(7)"
            ),
            7,
        )
        self.assertEqual(
            (self.output / "cargo-deny.log").read_bytes(), b"stdout\nstderr\n"
        )
        record = json.loads((self.output / "RESULT.json").read_bytes())
        self.assertEqual(record["returncode"], 7)
        self.assertIsNone(record["capture_error"])

    def test_original_failure_wins_over_missing_lock_after_command(self):
        self.assertEqual(
            self.run_script(
                "from pathlib import Path; Path('codex-rs/Cargo.lock').unlink(); raise SystemExit(7)"
            ),
            7,
        )
        record = json.loads((self.output / "RESULT.json").read_bytes())
        self.assertEqual(record["capture_error"], "POST_COMMAND_CAPTURE_FAILED")
        self.assertEqual(record["exit_code"], 7)

    def test_success_cannot_hide_a_changed_source_lock(self):
        self.assertEqual(
            self.run_script(
                "from pathlib import Path; Path('codex-rs/Cargo.lock').write_text('changed')"
            ),
            1,
        )
        record = json.loads((self.output / "RESULT.json").read_bytes())
        self.assertEqual(record["returncode"], 0)
        self.assertEqual(record["capture_error"], "POST_COMMAND_CAPTURE_FAILED")

    def test_original_failure_wins_over_result_write_failure(self):
        original = diagnostic.write_json

        def write(path, value):
            if path.name == "RESULT.json":
                raise OSError("test refusal")
            return original(path, value)

        with mock.patch.object(diagnostic, "write_json", side_effect=write):
            self.assertEqual(self.run_script("raise SystemExit(7)"), 7)
        self.assertFalse((self.output / "RESULT.json").exists())


if __name__ == "__main__":
    unittest.main()
