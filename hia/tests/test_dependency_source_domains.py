#!/usr/bin/env python3
"""Exercise dependency-domain admission with real temporary Git source trees.

The tiny source repositories are admission fixtures, not product behavior
qualification. Original/native Cargo and public matrices remain separate gates.
"""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from file_update_oracle import dependency_domain as domain


class DependencyDomainTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hia-dependency-domains-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.support = self.root / "support"
        self.support.mkdir()
        original = Path(domain.__file__).with_name("dependency_sources_20261205.json")
        self.legacy_bytes = original.read_bytes()
        self.legacy = json.loads(self.legacy_bytes)
        (self.support / original.name).write_bytes(self.legacy_bytes)
        self.producer = self.root / "producer"
        self.producer.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Dependency admission fixture")
        self.git("config", "user.email", "dependency-admission@example.invalid")
        for relative in self.legacy["current_package_trees"]:
            path = self.producer / relative / "fixture.txt"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(relative + "\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Initial admission fixture")
        self.initial = self.git("rev-parse", "HEAD").decode().strip()
        self.trees = {
            relative: self.git("rev-parse", "HEAD:" + relative).decode().strip()
            for relative in self.legacy["current_package_trees"]
        }
        self.table = {
            "schema": "codex.hia.exact-dependency-source-domains.v2",
            "domain": domain.CURRENT_44,
            "baseline_catalog_sha256": domain.SOURCE_CATALOG_SHA,
            "current_package_trees": self.trees,
            "original_package_trees": copy.deepcopy(self.legacy["original_package_trees"]),
            "type_sources": copy.deepcopy(self.legacy["type_sources"]),
            "declarations": copy.deepcopy(domain.DECLARATIONS),
        }
        self.selected = self.support / "dependency_sources_20261207_b313_44.json"
        location = mock.patch.object(domain, "__file__", str(self.support / "dependency_domain.py"))
        location.start()
        self.addCleanup(location.stop)
        catalogs = mock.patch.dict(domain.CATALOGS, {})
        catalogs.start()
        self.addCleanup(catalogs.stop)
        self.bind_fixture(self.table)

    def git(self, *arguments):
        return subprocess.check_output(["git", "-C", str(self.producer), *arguments],
                                       stderr=subprocess.PIPE)

    def bind_fixture(self, table):
        raw = (json.dumps(table, indent=2, sort_keys=True) + "\n").encode()
        self.selected.write_bytes(raw)
        domain.CATALOGS[domain.CURRENT_44] = (
            self.selected.name, hashlib.sha256(raw).hexdigest())

    def test_explicit_new_domain_binds_all_actual_git_trees_without_qualifying_behavior(self):
        for original, trees in self.legacy["original_package_trees"].items():
            with self.subTest(original=original):
                expected = {
                    "catalog": {
                        "path": str(self.selected),
                        "bytes": self.selected.stat().st_size,
                        "sha256": hashlib.sha256(self.selected.read_bytes()).hexdigest(),
                        "git_blob": hashlib.sha1(
                            b"blob " + str(self.selected.stat().st_size).encode() +
                            bytes([0]) + self.selected.read_bytes()).hexdigest(),
                    },
                    "original_commit": original,
                    "path_packages": {
                        relative: {"original_tree": trees[relative],
                                   "current_tree": current,
                                   "equal": current == trees[relative]}
                        for relative, current in sorted(self.trees.items())
                    },
                    "historical_complete_source_execution_required": True,
                    "behavior_qualified_by_source_admission": False,
                }
                self.assertEqual(
                    domain.source_inputs(self.producer, original, domain.CURRENT_44),
                    expected)

    def test_legacy_selection_keeps_exact_old_catalog_and_rejects_new_source_trees(self):
        path, table = domain.catalog()
        self.assertEqual((path, table),
                         (self.support / "dependency_sources_20261205.json", self.legacy))
        self.assertEqual(path.read_bytes(), self.legacy_bytes)
        for original in self.legacy["original_package_trees"]:
            with self.subTest(original=original), self.assertRaisesRegex(
                    RuntimeError, "unreviewed complete current path-source tree"):
                domain.source_inputs(self.producer, original, domain.CURRENT)

    def test_unknown_or_original_catalog_selector_does_not_fall_back(self):
        for selected in (domain.ORIGINAL, "", "current-lock-20261207", "../dependency_sources_20261205"):
            with self.subTest(selected=selected), self.assertRaisesRegex(
                    RuntimeError, "unknown current dependency source domain"):
                domain.catalog(selected)

    def test_unfrozen_new_domain_refuses_before_reading_a_catalog(self):
        domain.CATALOGS[domain.CURRENT_44] = (self.selected.name, None)
        self.selected.unlink()
        with self.assertRaisesRegex(RuntimeError, "not frozen"):
            domain.catalog(domain.CURRENT_44)

    def test_changed_catalog_bytes_fail_even_when_json_is_still_valid(self):
        with self.selected.open("ab") as stream:
            stream.write(b" ")
        with self.assertRaisesRegex(RuntimeError, "exact dependency source catalog changed"):
            domain.catalog(domain.CURRENT_44)

    def test_rebound_new_catalog_cannot_change_either_original_tree_domain(self):
        for original in self.table["original_package_trees"]:
            changed = copy.deepcopy(self.table)
            changed["original_package_trees"][original]["codex-rs/codex-api"] = "0" * 40
            self.bind_fixture(changed)
            with self.subTest(original=original), self.assertRaisesRegex(
                    RuntimeError, "retained historical contract"):
                domain.catalog(domain.CURRENT_44)

    def test_rebound_new_catalog_cannot_change_type_sources_or_path_inventory(self):
        mutations = []
        for field in ("original", "current"):
            changed = copy.deepcopy(self.table)
            changed["type_sources"]["codex-rs/exec-server/src/lib.rs"][field] = "0" * 64
            mutations.append(changed)
        changed = copy.deepcopy(self.table)
        del changed["current_package_trees"]["codex-rs/codex-client"]
        mutations.append(changed)
        changed = copy.deepcopy(self.table)
        changed["current_package_trees"]["codex-rs/core"] = "0" * 40
        mutations.append(changed)
        for index, changed in enumerate(mutations):
            self.bind_fixture(changed)
            with self.subTest(index=index), self.assertRaisesRegex(
                    RuntimeError, "retained historical contract"):
                domain.catalog(domain.CURRENT_44)

    def test_rebound_new_catalog_cannot_relabel_its_schema_domain_or_baseline(self):
        for key, value in (
            ("schema", "codex.hia.exact-dependency-source-domains.v1"),
            ("domain", domain.CURRENT),
            ("baseline_catalog_sha256", "0" * 64),
        ):
            changed = copy.deepcopy(self.table)
            changed[key] = value
            self.bind_fixture(changed)
            with self.subTest(key=key), self.assertRaisesRegex(
                    RuntimeError, "retained historical contract"):
                domain.catalog(domain.CURRENT_44)

    def test_actual_product_package_drift_is_rejected_for_each_changed_owner(self):
        original = next(iter(self.table["original_package_trees"]))
        for relative in ("codex-rs/codex-api", "codex-rs/codex-client", "codex-rs/apply-patch"):
            self.git("reset", "--hard", self.initial)
            path = self.producer / relative / "fixture.txt"
            path.write_text("Changed fixture source\n")
            self.git("add", str(path.relative_to(self.producer)))
            self.git("commit", "-qm", "Change admission fixture")
            with self.subTest(relative=relative), self.assertRaisesRegex(
                    RuntimeError, "unreviewed complete current path-source tree: " + relative):
                domain.source_inputs(self.producer, original, domain.CURRENT_44)

    def test_rebound_catalog_cannot_change_original_declarations_or_their_inventory(self):
        mutations = []
        for relative in domain.DECLARATIONS:
            changed = copy.deepcopy(self.table)
            changed["declarations"][relative]["original"] = "0" * 64
            mutations.append(changed)
        changed = copy.deepcopy(self.table)
        del changed["declarations"]["codex-rs/Cargo.lock"]
        mutations.append(changed)
        changed = copy.deepcopy(self.table)
        changed["declarations"]["codex-rs/apply-patch/Cargo.toml"] = copy.deepcopy(
            changed["declarations"]["codex-rs/Cargo.toml"])
        mutations.append(changed)
        for value in (None, [], {}, {"current": "0" * 64},
                      {"original": domain.DECLARATIONS["codex-rs/Cargo.lock"]["original"],
                       "current": "0" * 64, "extra": "ignored"}):
            changed = copy.deepcopy(self.table)
            changed["declarations"]["codex-rs/Cargo.lock"] = value
            mutations.append(changed)
        for value in (None, 0, "", "0" * 63, "0" * 65, "A" * 64, "g" * 64):
            changed = copy.deepcopy(self.table)
            changed["declarations"]["codex-rs/Cargo.lock"]["current"] = value
            mutations.append(changed)
        for value in (None, [], {}):
            changed = copy.deepcopy(self.table)
            changed["declarations"] = value
            mutations.append(changed)
        for index, changed in enumerate(mutations):
            self.bind_fixture(changed)
            with self.subTest(index=index), self.assertRaisesRegex(
                    RuntimeError, "retained historical contract"):
                domain.catalog(domain.CURRENT_44)

    def declaration_fixture(self):
        # Small real byte fixtures exercise selection and drift. They do not
        # replace the immutable product declarations in any qualification run.
        originals = {relative: ("original " + relative + "\n").encode()
                     for relative in domain.FILES}
        legacy = {relative: ("current " + relative + "\n").encode()
                  for relative in domain.DECLARATIONS}
        current = {**legacy, "codex-rs/Cargo.lock": b"current44 lock fixture\n"}
        pairs = {
            relative: {
                "original": hashlib.sha256(originals[relative]).hexdigest(),
                "current": hashlib.sha256(raw).hexdigest(),
            }
            for relative, raw in legacy.items()
        }
        patch = mock.patch.object(domain, "DECLARATIONS", pairs)
        patch.start()
        self.addCleanup(patch.stop)
        self.table["declarations"] = {
            relative: {
                "original": hashlib.sha256(originals[relative]).hexdigest(),
                "current": hashlib.sha256(raw).hexdigest(),
            }
            for relative, raw in current.items()
        }
        self.bind_fixture(self.table)
        current["codex-rs/apply-patch/Cargo.toml"] = originals["codex-rs/apply-patch/Cargo.toml"]
        for relative, raw in current.items():
            (self.producer / relative).write_bytes(raw)
        return originals, legacy, current

    def test_actual_declaration_bytes_select_only_the_explicit_domain(self):
        originals, legacy, current = self.declaration_fixture()
        result = domain.admit(self.producer, originals, domain.CURRENT_44)
        self.assertEqual(result["domain"], domain.CURRENT_44)
        self.assertTrue(result["historical_owner_execution_required"])
        self.assertFalse(result["behavior_qualified_by_declaration_admission"])
        self.assertEqual(result["declarations"], {
            relative: {
                "original": domain.fingerprint(originals[relative]),
                "current": domain.fingerprint(current[relative]),
                "equal": originals[relative] == current[relative],
            }
            for relative in domain.FILES
        })
        with self.assertRaisesRegex(
                RuntimeError, "unreviewed complete dependency declaration pair: codex-rs/Cargo.lock"):
            domain.admit(self.producer, originals, domain.CURRENT)
        (self.producer / "codex-rs/Cargo.lock").write_bytes(legacy["codex-rs/Cargo.lock"])
        old_result = domain.admit(self.producer, originals, domain.CURRENT)
        self.assertEqual(old_result["domain"], domain.CURRENT)
        self.assertTrue(old_result["historical_owner_execution_required"])
        self.assertFalse(old_result["behavior_qualified_by_declaration_admission"])
        with self.assertRaisesRegex(
                RuntimeError, "unreviewed complete dependency declaration pair: codex-rs/Cargo.lock"):
            domain.admit(self.producer, originals, domain.CURRENT_44)

    def test_declaration_drift_and_owner_manifest_drift_remain_rejected(self):
        originals, _, current = self.declaration_fixture()
        for relative in domain.FILES:
            path = self.producer / relative
            path.write_bytes(current[relative] + b" ")
            with self.subTest(side="current", relative=relative), self.assertRaises(RuntimeError):
                domain.admit(self.producer, originals, domain.CURRENT_44)
            path.write_bytes(current[relative])
            changed_originals = {**originals, relative: originals[relative] + b" "}
            with self.subTest(side="original", relative=relative), self.assertRaises(RuntimeError):
                domain.admit(self.producer, changed_originals, domain.CURRENT_44)
        incomplete = dict(originals)
        incomplete.pop("codex-rs/apply-patch/Cargo.toml")
        with self.assertRaisesRegex(RuntimeError, "incomplete original dependency domain"):
            domain.admit(self.producer, incomplete, domain.CURRENT_44)

    def test_original_domain_retains_strict_byte_equality(self):
        originals, _, _ = self.declaration_fixture()
        with self.assertRaisesRegex(RuntimeError, "original dependency declaration changed"):
            domain.admit(self.producer, originals, domain.ORIGINAL)
        for relative, raw in originals.items():
            (self.producer / relative).write_bytes(raw)
        result = domain.admit(self.producer, originals, domain.ORIGINAL)
        self.assertTrue(result["whole_declarations_equal"])
        self.assertFalse(result["historical_owner_execution_required"])
        self.assertFalse(result["behavior_qualified_by_declaration_admission"])
        with self.assertRaisesRegex(RuntimeError, "unreviewed complete dependency declaration pair"):
            domain.admit(self.producer, originals, domain.CURRENT_44)

    def test_unknown_historical_authority_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, "unknown complete historical path-source domain"):
            domain.source_inputs(self.producer, "0" * 40, domain.CURRENT_44)


if __name__ == "__main__":
    unittest.main()
