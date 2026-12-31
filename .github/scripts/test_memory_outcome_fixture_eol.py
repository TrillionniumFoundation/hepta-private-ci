"""Exercise Git's actual checkout filters for the two frozen Memory oracle inputs."""

import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SOURCE = "hia/tests/fixtures/memory_outcome_transition/local_lease_outbox.rs.txt"
SELECTED = "hia/tests/fixtures/memory_outcome_transition/original_step.rs"
FIXTURES = (SOURCE, SELECTED)


class MemoryOutcomeFixtureEolTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.env = {
            **os.environ,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
        }
        self.sources = {
            path: self.git(ROOT, "show", f"HEAD:{path}") for path in FIXTURES
        }
        self.attributes = (ROOT / ".gitattributes").read_bytes()
        original_test = (
            ROOT / "codex-rs/hepta-memory/src/local_outcome_transition_tests.rs"
        ).read_text()
        match = re.search(
            r'Sha256Digest::for_bytes\(source\.as_bytes\(\)\)\.as_str\(\),\s*"([0-9a-f]{64})"',
            original_test,
        )
        self.assertIsNotNone(match)
        self.original_pin = match.group(1)

    def git(self, root, *args):
        return subprocess.run(
            ["git", "-C", str(root), *args],
            env=self.env,
            capture_output=True,
            check=True,
        ).stdout

    def checkout(self, attributes=None, sources=None, autocrlf="true", eol="native"):
        directory = tempfile.TemporaryDirectory(dir=self.root)
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.git(root, "init", "-q")
        (root / ".gitattributes").write_bytes(
            self.attributes if attributes is None else attributes
        )
        sources = self.sources if sources is None else sources
        for path, raw in sources.items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        self.git(
            root, "-c", "core.autocrlf=false", "add", "--", ".gitattributes", *sources
        )
        self.git(root, "config", "core.autocrlf", autocrlf)
        self.git(root, "config", "core.eol", eol)
        for path in sources:
            (root / path).unlink()
        self.git(root, "checkout-index", "--force", "--all")
        return root, {path: (root / path).read_bytes() for path in sources}

    def test_working_oracle_bytes_still_equal_git_blobs_and_original_pin(self):
        for path in FIXTURES:
            self.assertEqual((ROOT / path).read_bytes(), self.sources[path])
        self.assertEqual(
            hashlib.sha256(self.sources[SOURCE]).hexdigest(), self.original_pin
        )

    def test_fresh_checkout_keeps_both_original_inputs_exact_in_all_eol_modes(self):
        for autocrlf, eol in (
            ("true", "native"),
            ("input", "native"),
            ("false", "crlf"),
        ):
            with self.subTest(autocrlf=autocrlf, eol=eol):
                root, checked = self.checkout(autocrlf=autocrlf, eol=eol)
                self.assertEqual(checked, self.sources)
                for path in FIXTURES:
                    self.assertEqual(
                        self.git(root, "check-attr", "eol", "--", path)
                        .decode()
                        .strip(),
                        f"{path}: eol: lf",
                    )

    def test_original_unset_attributes_reproduce_the_windows_failure_hash(self):
        attributes = b"".join(
            line
            for line in self.attributes.splitlines(keepends=True)
            if not any(line.startswith(path.encode() + b" ") for path in FIXTURES)
        )
        # Broad frozen-oracle rules were added after the original failure. Clear
        # their inherited values too, so this negative fixture restores Git's
        # actual Unspecified state for only the two historical input paths.
        attributes += b"".join(path.encode() + b" !text !eol\n" for path in FIXTURES)
        root, checked = self.checkout(attributes=attributes)
        for path in FIXTURES:
            for attribute in ("text", "eol"):
                self.assertEqual(
                    self.git(root, "check-attr", attribute, "--", path)
                    .decode()
                    .strip(),
                    f"{path}: {attribute}: unspecified",
                )
            self.assertEqual(checked[path], self.sources[path].replace(b"\n", b"\r\n"))
        self.assertEqual(
            hashlib.sha256(checked[SOURCE]).hexdigest(),
            "1af27bf1417b025597d7f0d0baa54fcb95e03615a83cf80f0595d5980ecc9070",
        )
        self.assertNotEqual(
            hashlib.sha256(checked[SOURCE]).hexdigest(), self.original_pin
        )

    def test_semantic_and_nonsemantic_source_edits_still_fail_the_unchanged_pin(self):
        original = self.sources[SOURCE]
        edits = (
            original.replace(
                b"pub enum LocalOutcomeState {", b"pub enum ChangedOutcomeState {", 1
            ),
            original.rstrip(b"\n"),
            b"\xef\xbb\xbf" + original,
        )
        for edited in edits:
            with self.subTest(digest=hashlib.sha256(edited).hexdigest()):
                _, checked = self.checkout(sources={**self.sources, SOURCE: edited})
                self.assertEqual(checked[SOURCE], edited)
                self.assertNotEqual(
                    hashlib.sha256(checked[SOURCE]).hexdigest(), self.original_pin
                )

    def test_selected_function_edit_is_not_repaired_by_the_checkout_policy(self):
        source = self.sources[SOURCE]
        begin = source.index(b"fn advance_outcome_state(")
        end = source.index(b"\n\n/// Reject a normal release/rollback", begin)
        block = source[begin:end]
        self.assertEqual(self.sources[SELECTED].count(block), 1)
        edited = self.sources[SELECTED].replace(
            b"fn advance_outcome_state(", b"fn invalid_outcome_state(", 1
        )
        _, checked = self.checkout(sources={**self.sources, SELECTED: edited})
        self.assertEqual(checked[SELECTED], edited)
        self.assertEqual(checked[SELECTED].count(block), 0)

    def test_unrelated_text_paths_keep_their_existing_checkout_policy(self):
        other = "hia/tests/fixtures/unrelated/example.txt"
        _, checked = self.checkout(sources={**self.sources, other: b"ordinary\n"})
        self.assertEqual(checked[other], b"ordinary\r\n")
        for path in FIXTURES:
            self.assertEqual(checked[path], self.sources[path])

    def test_manual_post_checkout_crlf_changes_still_fail_raw_byte_pin(self):
        root, checked = self.checkout()
        self.assertEqual(checked[SOURCE], self.sources[SOURCE])
        path = root / SOURCE
        path.write_bytes(checked[SOURCE].replace(b"\n", b"\r\n"))
        self.assertNotEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(), self.original_pin
        )


if __name__ == "__main__":
    unittest.main()
