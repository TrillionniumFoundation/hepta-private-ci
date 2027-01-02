"""Exercise the actual dedicated-profile admission without constructing a seed."""
import ast
import copy
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
MODULE = "knowledge_support_normalize"
PROFILE = "knowledge-support-normalize-owned-slice-extents-v1"


def admission():
    path = ROOT / "hia/build.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    functions = [node for node in tree.body
                 if isinstance(node, ast.FunctionDef) and node.name == "admitted_memory_profiles"]
    if len(functions) != 1:
        raise AssertionError("the actual build driver must contain one admission function")
    namespace = {}
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), "exec"), namespace)
    return namespace["admitted_memory_profiles"]


class SupportNormalizationMemoryProfile(unittest.TestCase):
    def setUp(self):
        self.admit = admission()
        self.lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        self.isolated = {
            "modules": [MODULE], "memory_profiles": {MODULE: PROFILE}, "entry_profiles": {},
        }

    def test_actual_complete_profile_map_and_unchanged_generic_capacity(self):
        self.assertEqual(self.lock["borrowed_buffer_capacity"], 1_048_576)
        self.assertIn(MODULE, self.lock["modules"])
        self.assertEqual(self.admit(self.lock, seed_only=False), self.lock["memory_profiles"])
        self.assertEqual(self.admit(self.isolated, seed_only=False), {MODULE: PROFILE})

    def test_seed_cannot_supply_the_complete_twelve_megabyte_input(self):
        with self.assertRaisesRegex(ValueError, "knowledge-support-normalize-owned-slice-extents-v1"):
            self.admit(self.isolated, seed_only=True)

    def test_dedicated_profile_cannot_be_removed_relabelled_or_expanded(self):
        for profiles in ({}, {MODULE: "wrong"}, {MODULE: PROFILE, "unknown": "wrong"}):
            with self.subTest(profiles=profiles):
                lock = copy.deepcopy(self.isolated)
                lock["memory_profiles"] = profiles
                with self.assertRaises(ValueError):
                    self.admit(lock, seed_only=False)

    def test_scalar_or_unknown_entry_cannot_replace_the_three_buffer_abi(self):
        for value in ("u64-pair-to-u64-v1", "unknown", None):
            with self.subTest(entry=value):
                lock = copy.deepcopy(self.isolated)
                lock["entry_profiles"] = {MODULE: value}
                with self.assertRaises(ValueError):
                    self.admit(lock, seed_only=False)


if __name__ == "__main__":
    unittest.main()
