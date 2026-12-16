"""Reject ambiguous units while accepting real duplicate crate names from Cargo."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

from cognitive_revision_original import cargo_dependency_libraries, fingerprint_libraries


class OriginalDependencySelectionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        base = Path(self.temporary.name)
        self.root, self.target = base / "source", base / "target"
        self.deps = self.target / "debug/deps"
        self.deps.mkdir(parents=True)
        self.names = ("ed25519_dalek", "rustix", "serde", "serde_json", "sha2", "zeroize")
        self.rows, self.expected, edges = [], {}, []
        for index, name in enumerate(self.names):
            suffix = f"{index + 1:016x}"
            self.expected[name] = self.unit(name, suffix, index + 100)
            edges.append([index, name, False, index + 100])
        self.other_sha2 = self.unit("sha2", "0000000000000100", 999, version="0.11.0")
        suffix = "1234567890abcdef"
        self.parent = self.deps / ("libcodex_hepta_contracts-" + suffix + ".rlib")
        self.parent.write_bytes(b"contracts compilation unit")
        metadata = self.parent.with_suffix(".rmeta")
        metadata.write_bytes(b"contracts metadata")
        self.alias = self.target / "debug/libcodex_hepta_contracts.rlib"
        self.alias.write_bytes(self.parent.read_bytes())
        self.parent_fingerprint = self.fingerprint("codex_hepta_contracts", suffix, 987, edges)
        self.parent_row = self.record("codex_hepta_contracts", [self.alias, metadata])
        self.parent_row["manifest_path"] = str(self.root / "codex-rs/hepta-contracts/Cargo.toml")
        self.parent_row["target"]["src_path"] = str(self.root / "codex-rs/hepta-contracts/src/lib.rs")
        self.rows.append(self.parent_row)
        self.stdout = base / "dependencies.stdout"

    def record(self, name, filenames, version="0.10.9"):
        return {"reason": "compiler-artifact", "package_id": name + "@" + version,
                "manifest_path": str(self.root / "registry" / (name + "-" + version) / "Cargo.toml"),
                "target": {"name": name, "kind": ["lib"], "crate_types": ["lib"],
                           "src_path": str(self.root / "registry" / (name + "-" + version) / "src/lib.rs")},
                "profile": {"test": False, "debuginfo": 1}, "features": [],
                "filenames": list(map(str, filenames)), "fresh": False}

    def fingerprint(self, name, suffix, value, edges=()):
        folder = self.target / "debug/.fingerprint" / (name.replace("_", "-") + "-" + suffix)
        folder.mkdir(parents=True)
        path = folder / ("lib-" + name + ".json")
        path.write_text(json.dumps({"rustc": 123, "compile_kind": 0, "features": "[]", "deps": list(edges)}))
        path.with_suffix("").write_text(value.to_bytes(8, "little").hex())
        return path

    def unit(self, name, suffix, value, version="0.10.9"):
        library = self.deps / f"lib{name}-{suffix}.rlib"
        library.write_bytes((name + "@" + version + ":" + suffix).encode())
        metadata = library.with_suffix(".rmeta")
        metadata.write_bytes(b"metadata")
        self.fingerprint(name, suffix, value)
        self.rows.append(self.record(name, [library, metadata], version))
        return library

    def select(self, rows=None):
        self.stdout.write_text("".join(json.dumps(row) + "\n" for row in (self.rows if rows is None else rows)))
        return cargo_dependency_libraries(self.stdout, self.target, self.root, self.names)

    def test_duplicate_versions_select_exact_parent_edges_in_either_output_order(self):
        for rows in (self.rows, list(reversed(self.rows))):
            with self.subTest(reverse=rows[0] is self.parent_row):
                libraries, selection, units = self.select(rows)
                self.assertEqual(libraries, self.expected)
                self.assertEqual(len(units["candidates"]["sha2"]), 2)
                self.assertEqual(units["selected"]["sha2"]["package_id"], "sha2@0.10.9")
                self.assertIn(str(self.stdout), selection)
                self.assertIn(str(self.parent_fingerprint), selection)
                self.assertNotIn(str(self.other_sha2), selection)

    def test_duplicate_contracts_compilation_units_are_rejected(self):
        with self.assertRaisesRegex(AssertionError, "contracts compilation unit is ambiguous"):
            self.select([*self.rows, copy.deepcopy(self.parent_row)])

    def test_duplicate_matching_dependency_fingerprints_are_rejected(self):
        self.unit("sha2", "0000000000000200", 104)
        with self.assertRaisesRegex(AssertionError, "dependency fingerprint is ambiguous: sha2"):
            self.select()

    def test_stale_dependency_not_in_cargo_output_is_rejected(self):
        rows = [row for row in self.rows if str(self.expected["sha2"]) not in row["filenames"]]
        with self.assertRaisesRegex(AssertionError, "fingerprint was not emitted by Cargo: sha2"):
            self.select(rows)

    def test_compiler_target_and_feature_mismatches_are_rejected(self):
        path = self.target / "debug/.fingerprint/sha2-0000000000000005/lib-sha2.json"
        original = json.loads(path.read_bytes())
        for key, value, message in (("rustc", 999, "compiler/target"),
                                    ("compile_kind", 999, "compiler/target"),
                                    ("features", '["different"]', "features differ")):
            with self.subTest(key=key):
                path.write_text(json.dumps(dict(original, **{key: value})))
                with self.assertRaisesRegex(AssertionError, message):
                    self.select()
        path.write_text(json.dumps(original))

    def test_duplicate_parent_dependency_edges_are_rejected(self):
        data = json.loads(self.parent_fingerprint.read_bytes())
        data["deps"].append(data["deps"][0])
        self.parent_fingerprint.write_text(json.dumps(data))
        with self.assertRaisesRegex(AssertionError, "dependency edge is missing or ambiguous"):
            self.select()

    def test_parent_fingerprint_features_match_the_cargo_unit(self):
        data = json.loads(self.parent_fingerprint.read_bytes())
        data["features"] = '["stale-feature"]'
        self.parent_fingerprint.write_text(json.dumps(data))
        with self.assertRaisesRegex(AssertionError, "parent fingerprint features differ from Cargo"):
            self.select()

    def test_contracts_alias_and_source_identity_are_bound(self):
        self.alias.write_bytes(b"stale contracts")
        with self.assertRaisesRegex(AssertionError, "contracts alias differs"):
            self.select()
        self.alias.write_bytes(self.parent.read_bytes())
        self.parent_row["manifest_path"] = str(self.root / "another/Cargo.toml")
        with self.assertRaisesRegex(AssertionError, "contracts source identity differs"):
            self.select()

    def test_explicit_cache_keeps_exact_fingerprint_ambiguity_checks(self):
        libraries, _ = fingerprint_libraries(self.target, self.parent, self.names)
        self.assertEqual(libraries, self.expected)
        self.unit("sha2", "0000000000000200", 104)
        with self.assertRaisesRegex(AssertionError, "dependency fingerprint is ambiguous: sha2"):
            fingerprint_libraries(self.target, self.parent, self.names)


if __name__ == "__main__":
    unittest.main()
