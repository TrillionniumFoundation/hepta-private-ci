"""Preserve frozen sources while removing their non-portable checkout paths."""

import copy
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import hepta_research_snapshots as snapshots


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hepta-snapshots-")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.root = self.directory / "repo"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Snapshot fixture")
        self.git("config", "user.email", "snapshot@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        source = self.root / "nested/science_repo/code"
        source.mkdir(parents=True)
        self.original = {
            "code/main.py": b"print('frozen')\n",
            "code/data.json": b'{"v":1}\n',
        }
        for name, data in self.original.items():
            (source.parent / name).write_bytes(data)
        self.git("add", "--all")
        self.git("commit", "-qm", "frozen source")
        self.commit = self.git("rev-parse", "HEAD")
        self.snapshot = {
            "id": "fixture",
            "source_prefix": "nested/science_repo",
            "source_tree": self.git("rev-parse", "HEAD:nested/science_repo"),
            "file_count": len(self.original),
            "total_bytes": sum(map(len, self.original.values())),
            "files": [
                {
                    "path": name,
                    "mode": "100644",
                    "blob": self.git("rev-parse", "HEAD:nested/science_repo/" + name),
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
                for name, data in self.original.items()
            ],
        }
        self.index = {
            "schema": "hepta.research-source-snapshots.v1",
            "source_commit": self.commit,
            "snapshots": [self.snapshot],
        }
        index_path = self.root / snapshots.INDEX
        index_path.parent.mkdir(parents=True)
        index_path.write_text(json.dumps(self.index))
        self.git("rm", "-qr", "nested")
        self.git("add", "--all")
        self.git("commit", "-qm", "replace expanded sources with exact snapshot index")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.root), *args], text=True, stderr=subprocess.PIPE
        ).strip()

    def commit_snapshot_path(self, name, prefix):
        """Commit a real indexed path without materializing a long checkout."""
        row = {**self.snapshot["files"][0], "path": name}
        self.git(
            "update-index",
            "--add",
            "--cacheinfo",
            f"100644,{row['blob']},{prefix}/{name}",
        )
        self.git("commit", "-qm", "frozen Unicode path")
        snapshot = {
            "id": "unicode",
            "source_commit": self.git("rev-parse", "HEAD"),
            "source_prefix": prefix,
            "source_tree": self.git("rev-parse", f"HEAD:{prefix}"),
            "file_count": 1,
            "total_bytes": row["bytes"],
            "files": [row],
        }
        return {"schema": snapshots.SCHEMA_V2, "snapshots": [snapshot]}, snapshot

    def test_retired_sources_roundtrip_without_touching_checkout(self):
        before = self.git("status", "--porcelain")
        index = snapshots.load_index(self.root)
        payloads = snapshots.source_payloads(self.root, index, index["snapshots"][0])
        destination = self.directory / "export"
        snapshots.export(self.root, destination, payloads)
        self.assertEqual(
            {
                str(p.relative_to(destination)): p.read_bytes()
                for p in destination.rglob("*")
                if p.is_file()
            },
            self.original,
        )
        self.assertEqual(self.git("status", "--porcelain"), before)
        self.assertFalse((self.root / "nested").exists())

    def test_incomplete_or_changed_inventory_is_rejected(self):
        changes = [
            lambda s: s["files"].pop(),
            lambda s: s["files"][0].update(sha256="0" * 64),
            lambda s: s["files"][0].update(blob="0" * 40),
            lambda s: s["files"][0].update(mode="100755"),
            lambda s: s.update(source_tree="0" * 40),
            lambda s: s.update(total_bytes=0),
        ]
        for change in changes:
            with self.subTest(change=change):
                candidate = copy.deepcopy(self.snapshot)
                change(candidate)
                with self.assertRaises(ValueError):
                    snapshots.source_payloads(self.root, self.index, candidate)

    def test_export_cannot_replace_or_write_inside_source_checkout(self):
        payloads = snapshots.source_payloads(self.root, self.index, self.snapshot)
        for destination in (self.root / "restored", self.directory):
            with self.subTest(destination=destination), self.assertRaises(ValueError):
                snapshots.export(self.root, destination, payloads)
        self.assertFalse((self.root / "restored").exists())

    def test_failed_export_does_not_leave_partial_sources(self):
        payloads = snapshots.source_payloads(self.root, self.index, self.snapshot)
        destination = self.directory / "export"
        with patch.object(Path, "chmod", side_effect=OSError("fixture write failure")):
            with self.assertRaises(OSError):
                snapshots.export(self.root, destination, payloads)
        self.assertFalse(destination.exists())

    def test_nonportable_or_escaping_paths_are_rejected(self):
        for name in (
            "../escape",
            "/absolute",
            "a/../b",
            "a\\b",
            "a//b",
            ".GIT/config",
            "nul.txt",
            "C:drive",
            "a./b",
            "a /b",
            "x?y",
            "x\x00y",
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                snapshots.relative_path(name)

    def test_shallow_clone_requires_exact_history_then_fetch_restores_it(self):
        checkout = self.directory / "shallow"
        subprocess.run(
            ["git", "clone", "-q", "--depth=1", self.root.as_uri(), str(checkout)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertTrue((checkout / ".git/shallow").is_file())
        with self.assertRaisesRegex(ValueError, "rerun with --fetch"):
            snapshots.source_payloads(checkout, self.index, self.snapshot)
        # The production helper fetches exactly the indexed commit. Local test
        # origins need no GitHub token and never access a network host.
        with patch.dict("os.environ", {"GH_TOKEN": ""}):
            snapshots.prepare(checkout, [self.commit], with_blobs=True)
        payloads = snapshots.source_payloads(checkout, self.index, self.snapshot)
        self.assertEqual({name: data for name, _, data in payloads}, self.original)
        self.assertFalse((checkout / "nested").exists())

    def test_checkout_path_guard_rejects_new_nested_source_tree(self):
        path = "nested/" * 26 + "source.py"
        # Exercise the indexed path without asking Windows to create an
        # over-budget file before the guard has a chance to inspect it.
        blob = self.snapshot["files"][0]["blob"]
        self.git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
        with self.assertRaisesRegex(ValueError, "checkout budget"):
            snapshots.check_paths(self.root)

    def test_indexed_non_bmp_paths_use_windows_utf16_budget(self):
        for prefix, suffix, units in (("u", 16, 180), ("v", 17, 181)):
            with self.subTest(units=units):
                name = "/".join(("\U0001f680" * 40, "\U0001f9ea" * 40, "x" * suffix))
                for component in name.split("/"):
                    self.assertLessEqual(len(component.encode("utf-8")), 255)
                self.commit_snapshot_path(name, prefix)
                indexed = f"{prefix}/{name}"
                self.assertIn(indexed, self.git("ls-files", "-z").split("\0"))
                self.assertLess(len(indexed), 180)
                if units == 180:
                    self.assertEqual(snapshots.check_paths(self.root), 180)
                else:
                    with self.assertRaisesRegex(ValueError, "checkout budget"):
                        snapshots.check_paths(self.root)

    def test_non_bmp_snapshot_paths_preserve_the_utf16_boundary(self):
        for prefix, suffix, units in (("u", 18, 180), ("v", 19, 181)):
            with self.subTest(units=units):
                name = "/".join(("\U0001f680" * 40, "\U0001f9ea" * 40, "x" * suffix))
                for component in name.split("/"):
                    self.assertLessEqual(len(component.encode("utf-8")), 255)
                index, snapshot = self.commit_snapshot_path(name, prefix)
                self.assertLess(len(name), 180)
                if units == 180:
                    self.assertEqual(
                        snapshots.source_payloads(self.root, index, snapshot),
                        [(name, "100644", self.original["code/main.py"])],
                    )
                else:
                    with self.assertRaisesRegex(
                        ValueError, "path or mode is not portable"
                    ):
                        snapshots.source_payloads(self.root, index, snapshot)

    def test_export_budget_includes_non_bmp_destination_components(self):
        name = "/".join(("\U0001f680" * 10, "\U0001f9ea" * 10, "source.py"))
        index, snapshot = self.commit_snapshot_path(name, "u")
        payloads = snapshots.source_payloads(self.root, index, snapshot)
        parent = self.directory / "\U0001f680" / "\U0001f9ea"
        parent.mkdir(parents=True)
        longest = max((name for name, _, _ in payloads), key=len)
        initial_units = len(str(parent / "x" / longest).encode("utf-16-le")) // 2
        padding = 240 - initial_units
        self.assertGreater(padding, 0)
        destination = parent / ("x" * (padding + 1))
        self.assertLessEqual(len(destination.name.encode("utf-8")), 255)
        snapshots.export(self.root, destination, payloads)
        self.assertEqual(
            {
                path.relative_to(destination).as_posix(): path.read_bytes()
                for path in destination.rglob("*")
                if path.is_file()
            },
            {name: self.original["code/main.py"]},
        )
        overflow = parent / (destination.name + "x")
        self.assertEqual(len(str(overflow / longest).encode("utf-16-le")) // 2, 241)
        self.assertLessEqual(len(str(overflow / longest)), 240)
        with self.assertRaisesRegex(ValueError, "destination is too long"):
            snapshots.export(self.root, overflow, payloads)
        self.assertFalse(overflow.exists())

    def test_new_snapshot_after_retirement_restores_both_exact_commits(self):
        source = self.root / "later/code"
        source.mkdir(parents=True)
        content = b"print('later source')\n"
        (source / "later.py").write_bytes(content)
        self.git("add", "later")
        self.git("commit", "-qm", "publish after prior source retirement")
        later_commit = self.git("rev-parse", "HEAD")
        first = {**copy.deepcopy(self.snapshot), "source_commit": self.commit}
        second = {
            "id": "later",
            "source_commit": later_commit,
            "source_prefix": "later",
            "source_tree": self.git("rev-parse", "HEAD:later"),
            "file_count": 1,
            "total_bytes": len(content),
            "files": [
                {
                    "path": "code/later.py",
                    "mode": "100644",
                    "blob": self.git("rev-parse", "HEAD:later/code/later.py"),
                    "bytes": len(content),
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
            ],
        }
        index = {"schema": snapshots.SCHEMA_V2, "snapshots": [first, second]}
        (self.root / snapshots.INDEX).write_text(json.dumps(index))
        self.git("rm", "-qr", "later")
        self.git("add", "--all")
        self.git("commit", "-qm", "retire second source without rebinding first")
        checkout = self.directory / "shallow-mixed"
        subprocess.run(
            ["git", "clone", "-q", "--depth=1", self.root.as_uri(), str(checkout)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        loaded = snapshots.load_index(checkout)
        for row in loaded["snapshots"]:
            with self.assertRaisesRegex(ValueError, "rerun with --fetch"):
                snapshots.source_payloads(checkout, loaded, row)
        output = io.StringIO()
        with (
            patch.object(snapshots, "ROOT", checkout),
            patch.object(snapshots.sys, "argv", ["snapshots", "verify", "--fetch"]),
            patch.dict("os.environ", {"GH_TOKEN": ""}),
            patch.object(snapshots, "prepare", wraps=snapshots.prepare) as prepare,
            redirect_stdout(output),
        ):
            self.assertEqual(snapshots.main(), 0)
        prepare.assert_called_once_with(
            checkout, sorted([self.commit, later_commit]), with_blobs=True
        )
        receipts = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(
            {row["snapshot"]: row["source_commit"] for row in receipts},
            {"fixture": self.commit, "later": later_commit},
        )
        for row, expected in zip(
            loaded["snapshots"], [self.original, {"code/later.py": content}]
        ):
            payloads = snapshots.source_payloads(checkout, loaded, row)
            destination = self.directory / ("export-" + row["id"])
            snapshots.export(checkout, destination, payloads)
            self.assertEqual(
                {
                    str(p.relative_to(destination)): p.read_bytes()
                    for p in destination.rglob("*")
                    if p.is_file()
                },
                expected,
            )
        self.assertFalse((checkout / "nested").exists())
        self.assertFalse((checkout / "later").exists())
        self.assertEqual(
            subprocess.check_output(
                ["git", "-C", str(checkout), "status", "--porcelain"]
            ),
            b"",
        )

    def test_per_snapshot_source_identity_is_exact_and_schema_bound(self):
        valid = {
            "schema": snapshots.SCHEMA_V2,
            "snapshots": [
                {**copy.deepcopy(self.snapshot), "source_commit": self.commit}
            ],
        }
        for value in (None, "main", "--all", 1, "0" * 39):
            with self.subTest(value=value):
                candidate = copy.deepcopy(valid)
                candidate["snapshots"][0]["source_commit"] = value
                (self.root / snapshots.INDEX).write_text(json.dumps(candidate))
                with self.assertRaisesRegex(ValueError, "exact Git commit"):
                    snapshots.load_index(self.root)
        ambiguous = copy.deepcopy(valid)
        ambiguous["source_commit"] = self.commit
        (self.root / snapshots.INDEX).write_text(json.dumps(ambiguous))
        with self.assertRaisesRegex(ValueError, "individual snapshots"):
            snapshots.load_index(self.root)
        ambiguous["schema"] = snapshots.SCHEMA_V1
        (self.root / snapshots.INDEX).write_text(json.dumps(ambiguous))
        with self.assertRaisesRegex(ValueError, "require the v2 schema"):
            snapshots.load_index(self.root)

    def test_tree_and_tag_objects_cannot_stand_in_for_source_commits(self):
        self.git(
            "-c",
            "tag.gpgSign=false",
            "tag",
            "-a",
            "frozen-source",
            self.commit,
            "-m",
            "annotated source fixture",
        )
        objects = {
            "tree": self.git("rev-parse", self.commit + "^{tree}"),
            "tag": self.git("rev-parse", "refs/tags/frozen-source"),
        }
        for schema in (snapshots.SCHEMA_V1, snapshots.SCHEMA_V2):
            for kind, oid in objects.items():
                with self.subTest(schema=schema, kind=kind):
                    index = copy.deepcopy(self.index)
                    index["schema"] = schema
                    row = index["snapshots"][0]
                    if schema == snapshots.SCHEMA_V1:
                        index["source_commit"] = oid
                    else:
                        del index["source_commit"]
                        row["source_commit"] = oid
                    with self.assertRaisesRegex(
                        ValueError, "source must name a commit object"
                    ):
                        snapshots.source_payloads(self.root, index, row)


if __name__ == "__main__":
    unittest.main()
