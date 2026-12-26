"""Exercise historical source and lock isolation without running Rust or native code."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import tomllib
import unittest

import cognitive_revision_original
import frozen_oracle_workspace as frozen
import objective_original


class FrozenOracleWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)

    def prepare(self, profile, name="source"):
        originals = ({"objective": objective_original.frozen_sources,
                      "cognitive": cognitive_revision_original.frozen_sources}[profile]()[0]
                     if profile != "ledger" else {})
        source, state = frozen.prepare(profile, originals, self.work / name)
        return source, state, originals

    def write_lock(self, source, packages):
        raw = "version = 4\n" + "".join(
            "\n[[package]]\n" + "".join(json.dumps(key) + " = " + frozen.toml_value(value) + "\n"
                                       for key, value in row.items()) for row in packages)
        (source / "codex-rs/Cargo.lock").write_text(raw)

    def test_complete_original_sources_have_separate_workspaces_and_locks(self):
        for profile in frozen.PROFILES:
            with self.subTest(profile=profile):
                source, state, originals = self.prepare(profile, profile)
                expected, _ = frozen.frozen_sources(profile)
                expected.update(originals)
                self.assertEqual(len(state["files"]), len(expected))
                for path, raw in expected.items():
                    if path != "codex-rs/Cargo.toml":
                        self.assertEqual((source / path).read_bytes(), raw)
                original = tomllib.loads(expected["codex-rs/Cargo.toml"].decode())
                projected = tomllib.loads((source / "codex-rs/Cargo.toml").read_text())
                self.assertEqual(projected["workspace"]["dependencies"], original["workspace"]["dependencies"])
                self.assertEqual(projected["profile"], original["profile"])
                self.write_lock(source, state["complete_dependency_packages"])
                frozen.seal_lock(state)
                frozen.recheck(state)
                self.assertNotEqual(state["resolved_lock_sha256"], state["original_lock_sha256"])

    def test_lock_rejects_current_version_edges_and_missing_or_duplicate_root(self):
        source, state, _ = self.prepare("ledger")
        original = state["complete_dependency_packages"]
        changed = deepcopy(original)
        next(row for row in changed if row.get("source"))["version"] = "999.0.0"
        forbidden_edge = deepcopy(original)
        root = next(row for row in forbidden_edge if row["name"] == state["root_package"])
        allowed_edges = {frozen.package_key(frozen.resolve_dependency(name, original))
                         for name in root.get("dependencies", [])}
        extra = next(row for row in original if frozen.package_key(row) not in allowed_edges
                     and row["name"] != root["name"])
        root["dependencies"].append(extra["name"] + " " + extra["version"])
        missing = [row for row in original if row["name"] != state["root_package"]]
        for packages in (changed, forbidden_edge, missing, [*original, original[0]], []):
            with self.subTest(package_count=len(packages)):
                self.write_lock(source, packages)
                with self.assertRaises((RuntimeError, KeyError)):
                    frozen.seal_lock(state)

    def test_corrupt_archive_and_manifest_are_rejected_before_materialization(self):
        fixtures = self.work / "fixtures"
        fixtures.mkdir()
        for ending in (".json", ".tar.gz"):
            shutil.copyfile(frozen.FIXTURES / ("ledger" + ending), fixtures / ("ledger" + ending))
        for ending in (".json", ".tar.gz"):
            path = fixtures / ("ledger" + ending)
            original = path.read_bytes()
            path.write_bytes(original + b"x")
            with self.assertRaisesRegex(RuntimeError, "authority differs"):
                frozen.frozen_sources("ledger", fixtures)
            path.write_bytes(original)

    def test_retained_types_and_intuition_lock_still_match_original_authorities(self):
        fixtures = Path(__file__).resolve().parent / "fixtures"
        sources, _ = frozen.frozen_sources("ledger")
        manifest = json.loads((fixtures / "learning_ledger/original-source-manifest.json").read_bytes())
        self.assertEqual(len(manifest["types_sources"]), 23)
        for path, expected in manifest["types_sources"].items():
            raw = sources[path]
            self.assertEqual((len(raw), frozen.sha(raw)), (expected["bytes"], expected["sha256"]))
            self.assertEqual(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
                             expected["git_blob"])
        authority = json.loads((fixtures / "intuition_admission/sha2-authority.json").read_bytes())
        raw = (fixtures / "intuition_admission/original.Cargo.lock").read_bytes()
        self.assertEqual((len(raw), frozen.sha(raw)),
                         (authority["original_lock"]["bytes"], authority["original_lock"]["sha256"]))
        self.assertEqual(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
                         authority["original_lock"]["git_blob"])

    def test_changed_materialized_bytes_are_rejected_and_new_workspace_is_independent(self):
        first, state, _ = self.prepare("ledger", "one")
        second, _, _ = self.prepare("ledger", "two")
        path = "codex-rs/hepta-types/src/lib.rs"
        self.assertNotEqual((first / path).stat().st_ino, (second / path).stat().st_ino)
        self.write_lock(first, state["complete_dependency_packages"])
        frozen.seal_lock(state)
        original = (second / path).read_bytes()
        (first / path).write_bytes(original + b"\n// changed\n")
        self.assertEqual((second / path).read_bytes(), original)
        with self.assertRaisesRegex(RuntimeError, "input changed"):
            frozen.recheck(state)
        with self.assertRaises(FileExistsError):
            self.prepare("ledger", "two")


if __name__ == "__main__":
    unittest.main()
