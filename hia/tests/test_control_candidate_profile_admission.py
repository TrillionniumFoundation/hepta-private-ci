"""Regression and boundary tests for the complete candidate profile contract."""
import copy
import json
from pathlib import Path
import unittest
from control_candidate_digest_repo import MODULE, admit_memory_profile

ROOT = Path(__file__).resolve().parents[2]

class CandidateMemoryProfileAdmission(unittest.TestCase):
    def setUp(self):
        self.lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        self.contract = json.loads((ROOT / "hia/control_candidate_digest.buffer_contract.json").read_bytes())
        self.build = {
            "toolchain": copy.deepcopy(self.lock),
            "modules": {name: {"memory_profile": profile,
                               "entry_profile": "borrowed-buffers-u32-v1"}
                        for name, profile in self.lock["memory_profiles"].items()},
            "build_mode": "native-selfhost-source-bundle-v1",
        }

    def test_complete_current_map(self):
        self.assertIn("model_metadata_lookup", self.lock["memory_profiles"])
        admit_memory_profile(self.build, self.contract, self.lock)

    def test_corrupted_or_incomplete_maps(self):
        variants = [{}, {MODULE: "candidate-owned-slice-extents-v1"},
                    {**self.lock["memory_profiles"], "unregistered": "wrong"}]
        for name in self.lock["memory_profiles"]:
            variants.append({**self.lock["memory_profiles"], name: "wrong"})
        for profiles in variants:
            with self.subTest(profiles=profiles):
                build = copy.deepcopy(self.build)
                build["toolchain"]["memory_profiles"] = profiles
                with self.assertRaises(AssertionError):
                    admit_memory_profile(build, self.contract, self.lock)
        for name in self.lock["memory_profiles"]:
            with self.subTest(missing_module=name):
                build = copy.deepcopy(self.build)
                del build["modules"][name]
                with self.assertRaises(AssertionError):
                    admit_memory_profile(build, self.contract, self.lock)

    def test_canonical_map_cannot_erase_candidate_abi(self):
        self.lock["memory_profiles"][MODULE] = "wrong"
        self.build["toolchain"]["memory_profiles"][MODULE] = "wrong"
        with self.assertRaises(AssertionError):
            admit_memory_profile(self.build, self.contract, self.lock)
        del self.lock["memory_profiles"]
        with self.assertRaises(AssertionError):
            admit_memory_profile(self.build, self.contract, self.lock)

    def test_original_abi_and_contract_boundaries(self):
        cases = [
            ("build", ("toolchain", "borrowed_buffer_capacity"), 1_048_577),
            ("build", ("modules", MODULE, "memory_profile"), "wrong"),
            ("build", ("modules", MODULE, "entry_profile"), "wrong"),
            ("build", ("build_mode",), "seed-only"),
            ("contract", ("memory_profile", "name"), "wrong"),
            ("contract", ("memory_profile", "maximum_buffer_extent"), 1_048_576),
            ("contract", ("native_calling_convention",), "wrong"),
        ]
        for selected, keys, value in cases:
            with self.subTest(selected=selected, keys=keys):
                state = {"build": copy.deepcopy(self.build), "contract": copy.deepcopy(self.contract)}
                parent = state[selected]
                for key in keys[:-1]:
                    parent = parent[key]
                parent[keys[-1]] = value
                with self.assertRaises(AssertionError):
                    admit_memory_profile(state["build"], state["contract"], self.lock)

if __name__ == "__main__":
    unittest.main()
