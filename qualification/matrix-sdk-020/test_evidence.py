"""Source-binding tests; these do not execute a Matrix migration."""

import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import evidence as audit


class SourceIdentityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.rows = [
            {
                "name": name,
                "version": "0.20.1",
                "source": audit.REGISTRY_SOURCE,
                "checksum": checksum,
            }
            for name, checksum in audit.MATRIX_REGISTRY_PACKAGES.items()
        ]
        self.rows.append({"name": "matrix-sdk-sqlite", "version": "0.20.1"})
        self.vendor = self.root / "codex-rs" / audit.SQLITE_PATCH_PATH
        (self.vendor / "src").mkdir(parents=True)
        (self.vendor / "Cargo.toml").write_text(
            '[package]\nname = "matrix-sdk-sqlite"\nversion = "0.20.1"\n'
        )
        (self.vendor / "src/lib.rs").write_text("// qualification fixture\n")
        self.workspace = self.root / "codex-rs/Cargo.toml"
        self.workspace.write_text(
            '[patch.crates-io]\nmatrix-sdk-sqlite = { path = "'
            + audit.SQLITE_PATCH_PATH
            + '" }\n'
        )
        self.write_lock()
        self.git("init", "--quiet")
        self.commit()
        tree = self.git(
            "rev-parse", "HEAD:codex-rs/" + audit.SQLITE_PATCH_PATH
        )
        self.tree_patch = patch.object(audit, "SQLITE_PATCH_TREE", tree)
        self.tree_patch.start()
        self.addCleanup(self.tree_patch.stop)

    def git(self, *args):
        return subprocess.check_output(
            [
                "git", "-c", "core.hooksPath=/dev/null",
                "-c", "commit.gpgSign=false", "-c", "core.autocrlf=false",
                "-c", "user.name=Qualification Fixture",
                "-c", "user.email=qualification-fixture@local.invalid",
                "-C", str(self.root), *args,
            ],
            text=True,
        ).strip()

    def write_lock(self):
        text = "version = 4\n"
        for row in self.rows:
            text += "\n[[package]]\n"
            text += "".join(f"{key} = {json.dumps(value)}\n" for key, value in row.items())
        (self.root / "codex-rs/Cargo.lock").write_text(text)

    def commit(self):
        self.git("add", ".")
        self.git("commit", "--quiet", "--allow-empty", "-m", "Qualification fixture")

    def check_rejected(self, message):
        with self.assertRaisesRegex(RuntimeError, message):
            audit.source(self.root)

    def test_exact_registry_family_and_local_patch_are_bound(self):
        identity = audit.source(self.root)
        self.assertTrue(identity["source_is_committed"])
        self.assertEqual(len(identity["matrix_packages"]), 7)
        self.assertEqual(
            identity["matrix_sqlite_local_integration"]["git_tree"],
            audit.SQLITE_PATCH_TREE,
        )
        self.assertEqual(
            identity["matrix_sqlite_local_integration"]["workspace_manifest_sha256"],
            audit.sha256(self.workspace),
        )
        self.assertEqual(
            identity["matrix_sqlite_local_integration"]["manifest_sha256"],
            audit.sha256(self.vendor / "Cargo.toml"),
        )
        self.assertEqual(identity["cargo_lock_sha256"], audit.sha256(self.root / "codex-rs/Cargo.lock"))
        sqlite = next(row for row in identity["matrix_packages"] if row["name"] == "matrix-sdk-sqlite")
        self.assertIsNone(sqlite["source"])
        self.assertIsNone(sqlite["checksum"])

    def test_wrong_package_version_is_rejected(self):
        self.rows[0]["version"] = "0.19.1"
        self.write_lock()
        self.commit()
        self.check_rejected("version differs")

    def test_missing_duplicate_and_unknown_family_members_are_rejected(self):
        original = copy.deepcopy(self.rows)
        changes = [
            original[:-1],
            original + [copy.deepcopy(original[0])],
            original + [{"name": "matrix-sdk-unreviewed", "version": "0.20.1"}],
        ]
        for rows in changes:
            with self.subTest(rows=rows):
                self.rows = rows
                self.write_lock()
                self.commit()
                self.check_rejected("complete reviewed")

    def test_each_registry_checksum_is_required(self):
        for index in range(len(audit.MATRIX_REGISTRY_PACKAGES)):
            with self.subTest(package=self.rows[index]["name"]):
                original = self.rows[index]["checksum"]
                self.rows[index]["checksum"] = "0" * 64
                self.write_lock()
                self.commit()
                self.check_rejected("registry package identity differs")
                self.rows[index]["checksum"] = original

    def test_registry_source_cannot_be_replaced_or_removed(self):
        original = self.rows[0]["source"]
        for source in ["git+https://example.invalid/source", "registry+https://example.invalid/index", None]:
            with self.subTest(source=source):
                if source is None:
                    self.rows[0].pop("source", None)
                else:
                    self.rows[0]["source"] = source
                self.write_lock()
                self.commit()
                self.check_rejected("registry package identity differs")
        self.rows[0]["source"] = original

    def test_local_sqlite_cannot_gain_registry_or_git_identity(self):
        for key, value in [("source", audit.REGISTRY_SOURCE), ("checksum", "0" * 64)]:
            with self.subTest(field=key):
                self.rows[-1][key] = value
                self.write_lock()
                self.commit()
                self.check_rejected("reviewed local integration")
                self.rows[-1].pop(key)

    def test_wrong_local_patch_path_is_rejected(self):
        self.workspace.write_text(
            '[patch.crates-io]\nmatrix-sdk-sqlite = { path = "third_party/other" }\n'
        )
        self.commit()
        self.check_rejected("patch path differs")

    def test_extra_patch_configuration_is_rejected(self):
        self.workspace.write_text(
            '[patch.crates-io]\nmatrix-sdk-sqlite = { path = "'
            + audit.SQLITE_PATCH_PATH
            + '", default-features = false }\n'
        )
        self.commit()
        self.check_rejected("patch path differs")

    def test_missing_patch_is_rejected(self):
        self.workspace.write_text("[workspace]\n")
        self.commit()
        self.check_rejected("patch path differs")

    def test_local_package_name_and_version_are_required(self):
        for name, version in [("unreviewed-sqlite", "0.20.1"), ("matrix-sdk-sqlite", "0.19.1")]:
            with self.subTest(name=name, version=version):
                (self.vendor / "Cargo.toml").write_text(
                    f'[package]\nname = "{name}"\nversion = "{version}"\n'
                )
                self.commit()
                self.check_rejected("local package identity differs")

    def test_committed_vendor_drift_is_rejected(self):
        (self.vendor / "src/lib.rs").write_text("// altered qualification fixture\n")
        self.commit()
        self.check_rejected("local source differs")

    def test_staged_vendor_drift_is_rejected(self):
        (self.vendor / "src/lib.rs").write_text("// staged altered fixture\n")
        self.git("add", ".")
        self.check_rejected("local source differs")

    def test_unstaged_source_drift_is_rejected(self):
        (self.vendor / "src/lib.rs").write_text("// unstaged altered fixture\n")
        self.check_rejected("fully staged, unchanged")

    def test_untracked_source_is_rejected(self):
        (self.root / "unexpected.rs").write_text("// untracked\n")
        self.check_rejected("fully staged, unchanged")


if __name__ == "__main__":
    unittest.main()
