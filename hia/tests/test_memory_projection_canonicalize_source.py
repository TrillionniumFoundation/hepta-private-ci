#!/usr/bin/env python3
"""Source and complete corpus controls, distinct from native and Rust execution."""

import ast
from collections import Counter
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
MODULE = "memory_projection_canonicalize"
PROFILE = "memory-projection-canonicalize-owned-slice-extents-v1"
ORIGINAL_FUNCTION_SHA = "1074852e9eb1ec78cc7ed8283e370c2cacb8d565d971646c0cc20366f8e3ea99"
ORIGINAL_PREFIX_SHA = "eeaeb88d489c6aeb66d76a66a755f570d54d4e35946c5987fb1c1c9ab4f32686"
ORIGINAL_SUFFIX_SHA = "48704e0a662cea5a8327740d07339076f5a92cada63f4189068b916d7cece96e"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def function(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 1
    position = opening + 1
    while depth:
        depth += (source[position] == "{") - (source[position] == "}")
        position += 1
    return source[start:position] + "\n\n"


class CanonicalSourceTests(unittest.TestCase):
    def test_author_and_all_retained_sha_helpers(self):
        result = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "hia/author_memory_projection_canonicalize.py"),
                                 "--repo", str(ROOT), "--check"], capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        receipt = json.loads(result.stdout)
        self.assertFalse(receipt["assembler_executed"])
        self.assertEqual((receipt["vm_cases"], receipt["native_calls"], receipt["rust_tests"]), (0, 0, 0))
        author = load("canonical_source_author", ROOT / "hia/author_memory_projection_canonicalize.py")
        api = author.author_api(ROOT / "hia/tests/fixtures/memory_projection_digest_stateless_author_v1.py")
        helpers = api.imported_helpers((ROOT / api.SHA_SOURCE).read_bytes())
        current = (ROOT / "hia/memory_projection_canonicalize.hepta").read_text()
        self.assertEqual(len(helpers), 9)
        for name, body in helpers.items():
            self.assertEqual(current.count(body), 1, name)
            self.assertEqual(receipt["sha_helpers"][name], {"bytes": len(body.encode()), "sha256": sha(body)})

    def test_complete_source_and_frozen_reference_identity(self):
        gate = load("canonical_source_gate", ROOT / "hia/tests/test_memory_projection_canonicalize_abi.py")
        contract = json.loads((ROOT / "hia/memory_projection_canonicalize.buffer_contract.json").read_bytes())
        gate.source_rows({"inputs": {}}, contract["qualification_inputs"])
        for expected in contract["frozen_originals"]:
            actual = gate.identity(ROOT / expected["path"])
            self.assertEqual({key: actual[key] for key in ("bytes", "sha256", "git_blob")},
                             {key: expected[key] for key in ("bytes", "sha256", "git_blob")})
        self.assertEqual(contract["source_base"], "d5c767efe11f76e024f3e34d2f54ee8a1cb03a00")
        self.assertIsNone(contract["artificial_occurrence_limit"])
        self.assertEqual(contract["maximum_source_bytes"], (1 << 61) - 4096)
        self.assertEqual(contract["workspace_base_bytes"], 640)
        self.assertEqual(contract["workspace_bytes_per_occurrence"], 184)
        self.assertFalse(contract["historical_qualification_transferred"])

    def test_registration_and_full_extent_build_profile(self):
        lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        roles = json.loads((ROOT / "hia/joint_module_roles.json").read_bytes())
        self.assertEqual(lock["modules"].count(MODULE), 1)
        self.assertEqual(lock["memory_profiles"][MODULE], PROFILE)
        row, = [row for row in roles["modules"] if row["module"] == MODULE]
        self.assertEqual(row["memory_profile"], PROFILE)
        self.assertEqual(row["raw_abi_gate"], "test_memory_projection_canonicalize_abi.py")
        tree = ast.parse((ROOT / "hia/build.py").read_text())
        target, = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "admitted_memory_profiles"]
        namespace = {}
        exec(compile(ast.Module(body=[target], type_ignores=[]), "<original-build-profile>", "exec"), namespace)
        admit = namespace["admitted_memory_profiles"]
        self.assertEqual(admit(lock, seed_only=False)[MODULE], PROFILE)
        with self.assertRaises(ValueError):
            admit(lock, seed_only=True)
        for value in (None, True, "wrong"):
            broken = copy.deepcopy(lock)
            broken["memory_profiles"][MODULE] = value
            with self.assertRaises(ValueError):
                admit(broken, seed_only=False)
        broken = copy.deepcopy(lock)
        broken.setdefault("entry_profiles", {})[MODULE] = "u64-pair-to-u64-v1"
        with self.assertRaises(ValueError):
            admit(broken, seed_only=False)
        cargo = (ROOT / "codex-rs/hepta-memory/Cargo.toml").read_text()
        self.assertIn('"codex-utils-hia-native/memory-projection-canonicalize"', cargo)
        self.assertIn('link_native("memory_projection_canonicalize")', (ROOT / "codex-rs/utils/hia-native/build.rs").read_text())

    def test_full_corpus_population_without_native_execution(self):
        raw = load("canonical_source_raw", ROOT / "hia/tests/memory_projection_canonicalize_raw.py")
        actual = Counter()
        named = {}
        for group, name, nodes, edges in raw.positive_cases():
            actual[group] += 1
            named[name] = (len(nodes), len(edges))
        self.assertEqual(dict(actual), {key: raw.EXPECTED[key] for key in actual})
        self.assertEqual(named["complete_10000_nodes_50000_edges"], (10_000, 50_000))
        self.assertEqual(named["pure_function_65537_occurrences"], (65_537, 0))

        class Recorder:
            def __init__(self):
                self.counts = Counter()

            def invoke(self, group, _name, *_args, **_kwargs):
                self.counts[group] += 1

        recorder = Recorder()
        raw.rejections(recorder)
        self.assertEqual(dict(recorder.counts), {key: raw.EXPECTED[key] for key in recorder.counts})
        self.assertEqual(raw.census()["planned_native_call_total"], 367)
        self.assertFalse(raw.census()["native_executed"])

    def test_ordered_sort_sources_recover_complete_fixed_predecessors(self):
        ordered = load("canonical_ordered_sort_source", ROOT / "hia/ordered_stable_sort.py")
        for kind, name in ordered.MODULES.items():
            with self.subTest(module=name):
                current = (ROOT / "hia" / (name + ".hepta")).read_bytes()
                before = ordered.recover(current, kind)
                blob = hashlib.sha1(b"blob " + str(len(before)).encode() + b"\0" + before).hexdigest()
                self.assertEqual(blob, ordered.BLOBS[kind])
                regenerated, metadata = ordered.generate(before, kind)
                self.assertEqual(regenerated, current)
                self.assertTrue(metadata["no_population_reduction"])
                self.assertFalse(metadata["new_occurrence_cap"])
                self.assertFalse(metadata["capacity_qualified"])

    def test_ordered_sort_rejects_changed_complete_images_and_predicates(self):
        ordered = load("canonical_ordered_sort_refusals", ROOT / "hia/ordered_stable_sort.py")
        for kind, name in ordered.MODULES.items():
            current = (ROOT / "hia" / (name + ".hepta")).read_bytes()
            before = ordered.recover(current, kind)
            variants = [current + b"\n", current[:-1], before]
            marker = b"fn complete_ordered_indices("
            self.assertEqual(current.count(marker), 1)
            at = current.index(marker)
            suffix = current[at:]
            self.assertIn(b"compare.eq", suffix)
            variants.append(current[:at] + suffix.replace(b"compare.eq", b"compare.ne", 1))
            variants.append(current.replace(b"sort_indices_full_stable", b"sort_indices_other_stable", 1))
            for changed in variants:
                with self.subTest(module=name, length=len(changed)):
                    with self.assertRaises(ValueError):
                        ordered.recover(changed, kind)

    def test_ordered_sort_author_checks_both_complete_current_sources(self):
        result = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "hia/ordered_stable_sort.py"),
                                 "--repo", str(ROOT), "--check"], capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        receipt = json.loads(result.stdout)
        self.assertEqual({row["kind"] for row in receipt["modules"]}, {"support", "canonical"})
        self.assertEqual((receipt["native_calls"], receipt["rust_tests"]), (0, 0))
        self.assertFalse(receipt["capacity_qualified"])

    def test_ordered_role_identity_cannot_cross_the_current_and_projected_views(self):
        module = load("canonical_ordered_registration", ROOT / "hia/memory_projection_digest_composition.py")
        composition = module.Composition(ROOT)
        lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        roles = json.loads((ROOT / "hia/joint_module_roles.json").read_bytes())
        old_lock, old_roles, composed = composition.project_registrations(lock, roles)
        self.assertIs(composed, True)
        current_role, = [row for row in roles["modules"] if row["module"] == "knowledge_support_normalize"]
        old_role, = [row for row in old_roles["modules"] if row["module"] == "knowledge_support_normalize"]
        self.assertNotEqual(current_role["source_git_blob"], old_role["source_git_blob"])
        self.assertEqual(composition.project_registrations(old_lock, old_roles),
                         (old_lock, old_roles, False))
        for selected_lock, selected_roles, substituted in (
            (lock, roles, old_role), (old_lock, old_roles, current_role),
        ):
            changed = copy.deepcopy(selected_roles)
            row, = [row for row in changed["modules"] if row["module"] == "knowledge_support_normalize"]
            for key in module.SOURCE_FIELDS:
                row[key] = substituted[key]
            with self.assertRaises(AssertionError):
                composition.project_registrations(selected_lock, changed)

    def test_original_function_and_outer_error_order_preserved(self):
        source = (ROOT / "codex-rs/hepta-memory/src/cognitive_kg_store.rs").read_text()
        reference = function(source, "pub(crate) fn canonical_generation_from_projection_reference(")
        original = reference.replace("fn canonical_generation_from_projection_reference(", "fn canonical_generation_from_projection(", 1)
        self.assertEqual(sha(original), ORIGINAL_FUNCTION_SHA)
        native = function(source, "pub(crate) fn canonical_generation_from_projection(")
        middle = "    let (canonical_nodes, canonical_edges) = canonical_native::construct(nodes, edges)?;\n\n"
        self.assertEqual(native.count(middle), 1)
        prefix, suffix = native.split(middle)
        self.assertEqual(sha(prefix), ORIGINAL_PREFIX_SHA)
        self.assertEqual(sha(suffix), ORIGINAL_SUFFIX_SHA)
        self.assertRegex(source, r'#\[cfg\(not\(feature = "hia-native"\)\)\]\s+pub\(crate\) use canonical_generation_from_projection_reference\s+as canonical_generation_from_projection;')
        adapter = (ROOT / "codex-rs/hepta-memory/src/cognitive_kg_canonical_native.rs").read_text()
        self.assertNotIn("canonical_generation_from_projection_reference", adapter)
        self.assertNotIn(".unwrap_or(", adapter)
        self.assertNotIn(".unwrap_or_else(", adapter)
        self.assertIn("decode::admit", adapter)


if __name__ == "__main__":
    unittest.main()
