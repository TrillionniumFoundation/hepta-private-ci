"""Check frozen oracle dependency identity independently of workspace upgrades."""
import copy
import json
from pathlib import Path
import tomllib
import unittest

from prompt_portfolio_selection_dependencies import frozen_closure

FIXTURE = Path(__file__).resolve().parent / "fixtures"


class PromptDependencyTests(unittest.TestCase):
    def setUp(self):
        self.original = tomllib.loads(
            (FIXTURE / "prompt_portfolio_selection/original_Cargo.lock").read_text())
        self.expected = json.loads((FIXTURE / "ndu_original_reference/dependency-authority/build-expectations.json")
                                   .read_text())["expected_lock"]

    def test_unrelated_workspace_upgrades_do_not_change_the_original_closure(self):
        bound = frozen_closure(self.original, self.expected)
        unrelated = copy.deepcopy(self.original)
        unrelated["package"].append({"name": "unrelated-workspace-test-package", "version": "9.9.9",
                                      "source": "registry+https://github.com/rust-lang/crates.io-index",
                                      "checksum": "0" * 64})
        self.assertEqual(frozen_closure(unrelated, self.expected), bound)
        self.assertEqual({row["name"]: row["version"] for row in bound["packages"]}["libc"], "0.2.186")

    def test_current_workspace_cannot_replace_the_frozen_dependency_lock(self):
        current = tomllib.loads((FIXTURE.parents[2] / "codex-rs/Cargo.lock").read_text())
        with self.assertRaises(ValueError):
            frozen_closure(current, self.expected)

    def test_changed_package_identity_is_rejected(self):
        for field, value in (("checksum", "0" * 64), ("version", "0.10.10"),
                             ("source", "registry+https://example.invalid")):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.original)
                row = next(row for row in changed["package"]
                           if row["name"] == "sha2" and row["version"] == "0.10.9")
                row[field] = value
                with self.assertRaises(ValueError):
                    frozen_closure(changed, self.expected)

    def test_missing_and_ambiguous_edges_are_rejected(self):
        for change in ("missing", "ambiguous", "wrong-version"):
            with self.subTest(change=change):
                changed = copy.deepcopy(self.original)
                row = next(row for row in changed["package"]
                           if row["name"] == "sha2" and row["version"] == "0.10.9")
                if change == "missing":
                    row["dependencies"] = [item for item in row["dependencies"] if not item.startswith("digest ")]
                elif change == "ambiguous":
                    row["dependencies"] = ["digest" if item.startswith("digest ") else item
                                           for item in row["dependencies"]]
                else:
                    row["dependencies"] = ["digest 0.11.3" if item.startswith("digest ") else item
                                           for item in row["dependencies"]]
                with self.assertRaises(ValueError):
                    frozen_closure(changed, self.expected)

    def test_duplicate_packages_and_expanded_shared_roots_are_rejected(self):
        duplicated = copy.deepcopy(self.original)
        duplicated["package"].append(copy.deepcopy(duplicated["package"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            frozen_closure(duplicated, self.expected)
        changed = copy.deepcopy(self.expected)
        changed["hepta-ndu-original-dependencies"]["dependencies"].append("libc")
        with self.assertRaisesRegex(ValueError, "only SHA2"):
            frozen_closure(self.original, changed)


if __name__ == "__main__":
    unittest.main()
