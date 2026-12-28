"""The source guard rejects incomplete data before invoking an owner binary."""

import argparse
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location(
    "bazel_owner_source", Path(__file__).resolve().parents[1] / "bazel_owner_source.py"
)
OWNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OWNER)


def row(path, content):
    return {
        "path": path,
        "mode": "100644",
        "bytes": len(content),
        "sha256": OWNER.digest(content),
        "git_blob": OWNER.hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest(),
    }


class OwnerSourceAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        values = {
            "codex-rs/core/src/lib.rs": b"// independent product source\n",
            "codex-rs/hepta-memory-retrieval/src/generator_tests.rs": b"// original owner source\n",
            "codex-rs/hepta-memory-retrieval/src/lib.rs": b"// owner library\n",
            OWNER.MARKER: b"\n",
        }
        for name, content in values.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        rows = sorted([row(name, content) for name, content in values.items()], key=lambda item: item["path"])
        rust = OWNER.source_rows(rows)
        self.manifest = self.root / "snapshot.json"
        self.manifest.write_text(json.dumps({
            "schema": OWNER.SCHEMA,
            "source_manifest_sha256": "a" * 64,
            "source_file_count": len(rows),
            "rust_file_count": len(rust),
            "rust_bytes": sum(item["bytes"] for item in rust),
            "sources": rust,
            "marker": next(item for item in rows if item["path"] == OWNER.MARKER),
        }))
        self.args = argparse.Namespace(
            manifest=str(self.manifest),
            binary=str(self.root / "never-execute"),
            test_args=["--include-ignored"],
        )

    def test_missing_other_product_source_rejects_before_owner_execution(self):
        (self.root / "codex-rs/core/src/lib.rs").unlink()
        with mock.patch.object(OWNER.subprocess, "run") as execute:
            with self.assertRaisesRegex(ValueError, "membership"):
                OWNER.run(self.args)
            execute.assert_not_called()

    def test_unlisted_rust_source_cannot_expand_the_audited_workspace(self):
        (self.root / "codex-rs/core/src/unlisted.rs").write_text("// new input\n")
        with mock.patch.object(OWNER.subprocess, "run") as execute:
            with self.assertRaisesRegex(ValueError, "membership"):
                OWNER.run(self.args)
            execute.assert_not_called()

    def test_changed_declared_source_rejects_before_owner_execution(self):
        (self.root / "codex-rs/core/src/lib.rs").write_text("// different content\n")
        with mock.patch.object(OWNER.subprocess, "run") as execute:
            with self.assertRaisesRegex(ValueError, "source bytes changed"):
                OWNER.run(self.args)
            execute.assert_not_called()

    def test_wrong_manifest_authority_creates_no_snapshot(self):
        source_manifest = self.root / "full-source.json"
        source_manifest.write_text("[]\n")
        output = self.root.parent / (self.root.name + "-not-created")
        args = argparse.Namespace(
            source_root=str(self.root),
            source_manifest=str(source_manifest),
            source_manifest_sha256="0" * 64,
            output=str(output),
        )
        with self.assertRaisesRegex(ValueError, "manifest identity"):
            OWNER.prepare(args)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()

