"""Boundary tests for immutable spelling exceptions; no scientific execution."""

import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import codespell_artifacts as guard


class ArtifactCheckTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.path = self.root / "evidence" / "original.txt"
        self.path.parent.mkdir()
        self.raw = b"Retained source bytes.\n"
        self.path.write_bytes(self.raw)
        self.manifest = {
            "schema": guard.SCHEMA,
            "review_base": "1" * 40,
            "files": [
                {
                    "path": "evidence/original.txt",
                    "bytes": len(self.raw),
                    "sha256": hashlib.sha256(self.raw).hexdigest(),
                    "kind": "captured_output",
                    "source": "evidence/original-receipt.json",
                    "reason": "Retain the reviewed original process output.",
                }
            ],
        }

    def test_reviewed_bytes_emit_only_literal_paths(self):
        result = guard.verify(self.root, self.manifest)
        self.assertEqual(
            result,
            {"skip": "./evidence/original.txt", "files": 1, "bytes": len(self.raw)},
        )

    def test_equal_length_edit_fails(self):
        self.path.write_bytes(self.raw.replace(b"source", b"SOURCE"))
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            guard.verify(self.root, self.manifest)

    def test_missing_file_and_directory_fail(self):
        self.path.unlink()
        with self.assertRaises(OSError):
            guard.verify(self.root, self.manifest)
        self.path.mkdir()
        with self.assertRaisesRegex(ValueError, "regular file"):
            guard.verify(self.root, self.manifest)

    def test_patterns_and_noncanonical_paths_fail(self):
        names = [
            "evidence/*",
            "evidence/?.txt",
            "evidence/[a].txt",
            "evidence",
            "../original.txt",
            "/original.txt",
            "evidence//original.txt",
            "evidence/./original.txt",
            "evidence\\original.txt",
            "evidence/original.txt,other",
            "evidence/original.txt\nother",
        ]
        for name in names:
            with self.subTest(name=name):
                manifest = copy.deepcopy(self.manifest)
                manifest["files"][0]["path"] = name
                with self.assertRaises((ValueError, OSError)):
                    guard.verify(self.root, manifest)

    def test_controls_cannot_exclude_themselves(self):
        for name in guard.CONTROLS:
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, "cannot exclude themselves"):
                    guard.exact_path(self.root, name)

    def test_symbolic_file_and_parent_fail(self):
        target = self.root / "target.txt"
        target.write_bytes(self.raw)
        self.path.unlink()
        try:
            self.path.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links are unavailable on this platform")
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            guard.verify(self.root, self.manifest)
        self.path.unlink()
        self.path.parent.rmdir()
        directory = self.root / "other"
        directory.mkdir()
        (directory / "original.txt").write_bytes(self.raw)
        self.path.parent.symlink_to(directory, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            guard.verify(self.root, self.manifest)

    def test_duplicate_paths_and_unreviewed_metadata_fail(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["files"].append(copy.deepcopy(manifest["files"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate artifact"):
            guard.verify(self.root, manifest)
        for key, value in [
            ("source", ""),
            ("reason", ""),
            ("kind", "automatic_baseline"),
            ("bytes", True),
            ("sha256", "a" * 63),
        ]:
            with self.subTest(key=key):
                manifest = copy.deepcopy(self.manifest)
                manifest["files"][0][key] = value
                with self.assertRaises(ValueError):
                    guard.verify(self.root, manifest)

    def test_manifest_schema_and_duplicate_keys_fail(self):
        with self.assertRaisesRegex(ValueError, "duplicate manifest"):
            json.loads('{"schema":1,"schema":2}', object_pairs_hook=guard.unique_object)
        for value in [
            [],
            {},
            {**self.manifest, "extra": True},
            {**self.manifest, "schema": "other"},
            {**self.manifest, "files": []},
        ]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    guard.verify(self.root, value)

    def test_cli_does_not_publish_partial_skip_on_failure(self):
        manifest = copy.deepcopy(self.manifest)
        second = copy.deepcopy(manifest["files"][0])
        second["path"] = "evidence/missing.txt"
        manifest["files"].append(second)
        source = self.root / guard.MANIFEST
        source.parent.mkdir()
        source.write_text(json.dumps(manifest), encoding="utf-8")
        output = self.root / "workflow-output.txt"
        output.write_text("existing=value\n", encoding="utf-8")
        result = subprocess.run(
            [
                sys.executable,
                str(Path(guard.__file__)),
                "--root",
                str(self.root),
                "--github-output",
                str(output),
            ],
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(output.read_text(encoding="utf-8"), "existing=value\n")


class SpellingIntegrationTests(unittest.TestCase):
    """Run the actual installed Codespell; a missing installation is a failure."""

    # Each negative token is deliberate test data, limited to its definition line.
    contexts = [
        ("O(nd+n log n)", "nd"),  # codespell:ignore nd
        ("E^TJE", "TJE"),  # codespell:ignore tje
        ("comparative statics.", "statics"),  # codespell:ignore statics
        ("was retuned after the outcome.", "retuned"),  # codespell:ignore retuned
        ("no retuned tolerance", "retuned"),  # codespell:ignore retuned
        ("Az+Bu,", "Bu"),  # codespell:ignore bu
        ("X=bu", "bu"),  # codespell:ignore bu
        (r"=nD(p\Vert q)", "nD"),  # codespell:ignore nd
        ("Luc Van Gool", "Gool"),  # codespell:ignore gool
        (
            "https://people.bu.edu/lepstein/files-research/SDU1992.pdf",
            "bu",  # codespell:ignore bu
        ),
        ("Chow–Tamar–Mannor–Pavone", "Mannor"),  # codespell:ignore mannor
        ("Enew=7F/2", "Enew"),  # codespell:ignore enew
        ("let dout =", "dout"),  # codespell:ignore dout
        ("mass * DT * dout;", "dout"),  # codespell:ignore dout
        ("Müller、Nowe，ICML 2026", "Nowe"),  # codespell:ignore nowe
        ("Müller & Nowe, *Preserving Plasticity", "Nowe"),  # codespell:ignore nowe
    ]

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        repository = Path(__file__).resolve().parents[1]
        for name in (".codespellrc", ".codespellignore"):
            shutil.copyfile(repository / name, self.root / name)
        # A canonical dictionary error, encoded so the test implementation is clean.
        self.typo = bytes.fromhex("746568").decode("ascii")

    def scan(self, paths, skip="./.git"):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "codespell_lib",
                "--count",
                "--ignore-words",
                ".codespellignore",
                "--skip",
                skip,
            ]
            + paths,
            cwd=self.root,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_precise_contexts_keep_other_words_checked(self):
        path = self.root / "case.txt"
        path.write_text(
            "\n".join(context for context, _ in self.contexts) + "\n", encoding="utf-8"
        )
        positive = self.scan(["case.txt"])
        self.assertEqual(positive.returncode, 0, positive.stdout + positive.stderr)
        path.write_text(
            "\n".join(context + " " + self.typo for context, _ in self.contexts) + "\n",
            encoding="utf-8",
        )
        negative = self.scan(["case.txt"])
        self.assertEqual(negative.returncode, 65, negative.stdout + negative.stderr)
        self.assertEqual(
            re.findall(r"^case\.txt:(\d+):", negative.stdout, re.MULTILINE),
            [str(index) for index in range(1, len(self.contexts) + 1)],
        )

    def test_same_tokens_outside_context_are_reported(self):
        (self.root / "case.txt").write_text(
            "\n".join(token for _, token in self.contexts) + "\n", encoding="utf-8"
        )
        result = self.scan(["case.txt"])
        self.assertEqual(result.returncode, 65, result.stdout + result.stderr)
        self.assertEqual(
            re.findall(r"^case\.txt:(\d+):", result.stdout, re.MULTILINE),
            [str(index) for index in range(1, len(self.contexts) + 1)],
        )

    def test_new_prose_fails_alongside_preserved_capture(self):
        evidence = self.root / "research" / "original.txt"
        evidence.parent.mkdir()
        raw = (self.typo + "\n").encode("utf-8")
        evidence.write_bytes(raw)
        manifest = {
            "schema": guard.SCHEMA,
            "review_base": "1" * 40,
            "files": [
                {
                    "path": "research/original.txt",
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "kind": "captured_output",
                    "source": "test fixture only",
                    "reason": "Intentional input for the spelling boundary test.",
                }
            ],
        }
        self.assertEqual(self.scan(["research"]).returncode, 65)
        skip = "./.git," + guard.verify(self.root, manifest)["skip"]
        self.assertEqual(self.scan(["."], skip).returncode, 0)
        (evidence.parent / "new_prose.md").write_bytes(raw)
        result = self.scan(["."], skip)
        self.assertEqual(result.returncode, 65, result.stdout + result.stderr)
        self.assertIn("new_prose.md:1:", result.stdout)
        self.assertNotIn("original.txt:1:", result.stdout)


if __name__ == "__main__":
    unittest.main()
