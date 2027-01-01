#!/usr/bin/env python3
"""Exact predecessor-composition controls; no native or Rust execution."""

import copy
import importlib.util
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent.parent
PATH = ROOT / "hia/memory_projection_digest_composition.py"
SPEC = importlib.util.spec_from_file_location("digest_composition_controls", PATH)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class CompositionControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.composition = MODULE.Composition(ROOT)
        cls.lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        cls.roles = json.loads((ROOT / "hia/joint_module_roles.json").read_bytes())
        cls.lock, cls.roles = MODULE.project_gaussian_registration(
            ROOT, cls.lock, cls.roles
        )
        cls.lock, cls.roles = MODULE.project_phase_registration(
            ROOT, cls.lock, cls.roles
        )
        assert cls.composition.composed

    def test_exact_composition_returns_original_189_and_all_seven_preimages(self):
        lock, roles, composed = self.composition.project_registrations(
            self.lock, self.roles
        )
        self.assertIs(composed, True)
        self.assertEqual(len(lock["modules"]), 189)
        self.assertEqual(len(roles["modules"]), 189)
        self.assertEqual(lock["modules"][-1], "memory_projection_digest")
        for path, row in self.composition.production.items():
            content = self.composition.project_production(
                path, (ROOT / path).read_bytes()
            )
            MODULE.exact(row["predecessor_identity"], content)

    def test_original_189_registration_remains_exact_and_idempotent(self):
        lock, roles, _ = self.composition.project_registrations(
            self.lock, self.roles
        )
        again_lock, again_roles, composed = (
            self.composition.project_registrations(lock, roles)
        )
        self.assertIs(composed, False)
        self.assertEqual(again_lock, lock)
        self.assertEqual(again_roles, roles)
        self.assertEqual(len(again_lock["modules"]), 189)

    def test_unknown_modules_reordering_duplicates_and_profile_changes_reject(self):
        variants = []
        value = copy.deepcopy(self.lock)
        value["modules"][-1] = "unreviewed_module"
        variants.append(value)
        value = copy.deepcopy(self.lock)
        value["modules"][-2:] = value["modules"][-2:][::-1]
        variants.append(value)
        value = copy.deepcopy(self.lock)
        value["modules"].append(value["modules"][-1])
        variants.append(value)
        value = copy.deepcopy(self.lock)
        value["memory_profiles"]["memory_projection_canonicalize"] += "-changed"
        variants.append(value)
        value = copy.deepcopy(self.lock)
        value["modules"][-1] = True
        variants.append(value)
        for value in variants:
            with self.subTest(value=value["modules"][-2:]):
                with self.assertRaises((AssertionError, KeyError)):
                    self.composition.project_registrations(value, self.roles)

    def test_canonical_role_source_metadata_and_unrelated_roles_reject(self):
        variants = []
        for field in ("source_sha256", "source_git_blob", "production_entry"):
            value = copy.deepcopy(self.roles)
            value["modules"][-1][field] += "changed"
            variants.append(value)
        for field in (
            "historical_qualification_transferred",
            "production_protocol_superseded",
            "performance_qualified",
        ):
            for changed in (True, 0, 0.0, None):
                value = copy.deepcopy(self.roles)
                value["modules"][-1][field] = changed
                variants.append(value)
        value = copy.deepcopy(self.roles)
        value["modules"][-1]["unexpected"] = False
        variants.append(value)
        value = copy.deepcopy(self.roles)
        value["modules"][0]["source_sha256"] += "changed"
        variants.append(value)
        value = copy.deepcopy(self.roles)
        value["modules"][-2]["source_sha256"] = "0" * 64
        variants.append(value)
        for value in variants:
            with self.subTest(value=value["modules"][-1]):
                with self.assertRaises((AssertionError, KeyError)):
                    self.composition.project_registrations(self.lock, value)

    def test_unrelated_complete_toolchain_and_role_root_changes_reject(self):
        lock = copy.deepcopy(self.lock)
        lock["borrowed_buffer_capacity"] += 1
        with self.assertRaises(AssertionError):
            self.composition.project_registrations(lock, self.roles)
        lock = copy.deepcopy(self.lock)
        lock["unexpected"] = "not part of this layer"
        with self.assertRaises(AssertionError):
            self.composition.project_registrations(lock, self.roles)
        roles = copy.deepcopy(self.roles)
        roles["unexpected"] = "not part of this layer"
        with self.assertRaises(AssertionError):
            self.composition.project_registrations(self.lock, roles)

    def test_every_complete_production_image_is_bound_before_inverse(self):
        for path in sorted(self.composition.production):
            raw = (ROOT / path).read_bytes()
            for changed in (raw + b"\n", raw[:-1], b" " + raw[1:]):
                with self.subTest(path=path, length=len(changed)):
                    with self.assertRaises(AssertionError):
                        self.composition.project_production(path, changed)
        with self.assertRaises(AssertionError):
            self.composition.project_production("codex-rs/unreviewed.rs", b"")

    def test_manifest_bytes_and_historical_authority_cannot_be_rebound(self):
        raw = (ROOT / MODULE.MANIFEST).read_bytes()
        variants = [raw + b"\n", raw[:-1]]
        for key, value in (
            ("predecessor_commit", "0" * 40),
            ("predecessor_inventory_size", 190),
            ("original_189_qualification_transferred", True),
            ("canonical_190_independent_qualification_required", False),
        ):
            changed = json.loads(raw)
            changed[key] = value
            variants.append(MODULE.encoded(changed))
        changed = json.loads(raw)
        changed["production_sources"][0]["predecessor_identity"]["sha256"] = "0" * 64
        variants.append(MODULE.encoded(changed))
        for changed in variants:
            with self.subTest(length=len(changed)):
                with self.assertRaises(AssertionError):
                    MODULE.Composition(ROOT, manifest_bytes=changed)

    def test_projection_is_nonmutating_and_transfers_no_qualification(self):
        lock = copy.deepcopy(self.lock)
        roles = copy.deepcopy(self.roles)
        self.composition.project_registrations(lock, roles)
        self.assertEqual(lock, self.lock)
        self.assertEqual(roles, self.roles)
        self.assertIs(
            self.composition.manifest["original_189_qualification_transferred"],
            False,
        )
        self.assertIs(
            self.composition.manifest[
                "canonical_190_independent_qualification_required"
            ],
            True,
        )
        self.assertEqual(len(self.lock["modules"]), 190)
        self.assertEqual(len(self.roles["modules"]), 190)


if __name__ == "__main__":
    unittest.main()
