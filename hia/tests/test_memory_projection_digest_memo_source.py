#!/usr/bin/env python3
"""Source and rejection controls for the bounded, HIA-owned complete frame memo."""

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "hia/memory_projection_digest.buffer_contract.json"
AUTHOR_PATH = "hia/tests/fixtures/memory_projection_digest_stateless_author_v1.py"
REPORT_PATH = "hia/tests/fixtures/memory_projection_digest_memo_report_v1.json"


def module_at(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def parts(raw):
    if hashlib.sha256(raw).hexdigest() != "518a9fba052c4da847f62044b5419bd849ad42211b2bdee5a48bbb7b175b267a":
        inverse = module_at("memo_complete_row_source_inverse", ROOT / "hia/memory_projection_digest_fast_row.py")
        raw = inverse.recover(ROOT, raw)
    matches = list(re.finditer(rb"(?m)^fn ([a-zA-Z0-9_]+)\(", raw))
    return {m.group(1).decode(): raw[m.start():matches[i + 1].start() if i + 1 < len(matches) else len(raw)]
            for i, m in enumerate(matches)}


class MemoSourceControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert not sys.flags.optimize
        cls.contract = json.loads(CONTRACT.read_bytes())
        cls.scope = cls.contract["owned_memo"]
        cls.composition_module = module_at("memo_composition_control", ROOT / "hia/memory_projection_digest_composition.py")
        cls.composition = cls.composition_module.Composition(ROOT)
        cls.abi = module_at("memo_full_abi_admission", ROOT / "hia/tests/test_memory_projection_digest_abi.py")

    def test_all_eighteen_original_hia_functions_are_retained_exactly(self):
        frozen = (ROOT / AUTHOR_PATH).read_bytes()
        self.assertEqual(len(frozen), 33867)
        self.assertEqual(hashlib.sha256(frozen).hexdigest(), "f904021db08657da1d79b0207b15bd892c7337a32e7dd52c371df3155f7f7640")
        original = module_at("memo_frozen_original_author", ROOT / AUTHOR_PATH)
        before, _ = original.generate((ROOT / "hia/control_candidate_digest.hepta").read_bytes())
        self.assertEqual(len(before), 201511)
        self.assertEqual(hashlib.sha256(before).hexdigest(), "518a9fba052c4da847f62044b5419bd849ad42211b2bdee5a48bbb7b175b267a")
        old = parts(before)
        new = parts((ROOT / "hia/memory_projection_digest.hepta").read_bytes())
        self.assertEqual(len(old), 18)
        for name, body in old.items():
            actual = new["projection_stateless"].replace(b"fn projection_stateless(", b"fn f0(", 1) if name == "f0" else new[name]
            self.assertEqual(actual, body, name)

    def test_profile_removal_preserves_the_whole_original_registration(self):
        lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        roles = json.loads((ROOT / "hia/joint_module_roles.json").read_bytes())
        for value in (None, True, 0, "", "changed-profile"):
            changed = copy.deepcopy(lock)
            changed["memory_profiles"]["memory_projection_digest"] = value
            with self.subTest(value=value), self.assertRaises((AssertionError, KeyError)):
                self.composition.project_registrations(changed, roles)
        changed = copy.deepcopy(lock)
        del changed["memory_profiles"]["memory_projection_digest"]
        with self.assertRaises((AssertionError, KeyError)):
            self.composition.project_registrations(changed, roles)
        before, before_roles, composed = self.composition.project_registrations(lock, roles)
        self.assertIs(composed, True)
        self.assertNotIn("memory_projection_digest", before["memory_profiles"])
        self.assertEqual(len(before["modules"]), 189)
        self.assertEqual(len(before_roles["modules"]), 189)

    def test_complete_ffi_postimage_is_bound_before_the_unique_inverse(self):
        path = self.composition_module.MEMO_EXPORT_PATH
        raw = (ROOT / path).read_bytes()
        self.composition.project_production(path, raw)
        fragment = self.composition_module.MEMO_EXPORT.encode()
        self.assertEqual(raw.count(fragment), 1)
        for changed in (raw + b"\n", raw.replace(fragment, b"", 1), raw + fragment):
            with self.subTest(length=len(changed)), self.assertRaises(AssertionError):
                self.composition.project_production(path, changed)

    def test_full_workspace_and_original_protocol_have_separate_bounds(self):
        self.assertEqual(self.scope["workspace"], {
            "legacy_prefix_bytes": 608, "header_bytes": 128, "staging_bytes": 50331648,
            "maximum_entries": 8, "entry_bytes": 56, "retained_entry_and_key_budget_bytes": 50331648,
            "maximum_workspace_bytes": 100664480,
        })
        self.assertEqual(self.scope["actions"], {"initialize": 1, "destroy": 2, "statistics": 3, "release_active_session": 4})
        self.assertEqual(self.scope["selectors"], {"stateless": 1, "cached": "HPDCAC01", "control": "HPDMAN01"})
        self.assertEqual(self.contract["workspace_required_bytes"], 608)
        self.assertEqual(self.contract["maximum_source_bytes"], 1048576)
        self.assertIs(self.scope["original_qualification_transferred"], False)
        self.assertIs(self.scope["whole_consumer_qualified"], False)
        self.assertIs(self.scope["capacity_qualified"], False)

    def test_full_real_report_and_every_group_have_strict_count_admission(self):
        raw = (ROOT / REPORT_PATH).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), "ba0097d16e772a568bca2693f477d833a8e083a8ab608962f78f79b07927981a")
        original = json.loads(raw)
        self.assertEqual(self.abi.admit_memo_report(original, self.scope, "f0", original["inputs"]), 17557)
        variants = []
        for field in ("native_calls", "native_attempts_observed", "skipped", "retries", "rust_tests"):
            changed = copy.deepcopy(original); changed[field] = False; variants.append(changed)
        for group in original["verified"]:
            changed = copy.deepcopy(original)
            del changed["verified"][group]
            variants.append(changed)
            changed = copy.deepcopy(original)
            changed["verified"][group] = True
            variants.append(changed)
        for field in ("workspace_upper_bound_bytes", "maximum_actual_workspace_bytes", "allocated_contexts", "hia_destructions"):
            changed = copy.deepcopy(original); changed["resource_observations"][field] -= 1; variants.append(changed)
        changed = copy.deepcopy(original); changed["passed"] = 1; variants.append(changed)
        changed = copy.deepcopy(original); changed["inputs_unchanged"] = 1; variants.append(changed)
        changed = copy.deepcopy(original); changed["capacity_qualified"] = 0; variants.append(changed)
        for changed in variants:
            with self.assertRaises((AssertionError, KeyError)):
                self.abi.admit_memo_report(changed, self.scope, "f0", original["inputs"])


if __name__ == "__main__":
    unittest.main()
