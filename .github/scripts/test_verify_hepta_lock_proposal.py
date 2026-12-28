"""Check exact reviewed lock transitions using the production verifier.

The required pinned fixtures are read only. No Cargo, Git or network operations
are performed. Both the historical v1 and the reviewed successor are exercised.
"""

import argparse
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tomllib
import unittest


def encode_lock(document):
    lines = []
    for key, value in document.items():
        if key not in ("package", "patch"):
            lines.append(json.dumps(key) + " = " + json.dumps(value))
    for package in document["package"]:
        lines.extend(("", "[[package]]"))
        for key, value in package.items():
            lines.append(json.dumps(key) + " = " + json.dumps(value))
    for name, entries in document.get("patch", {}).items():
        for entry in entries:
            lines.extend(("", "[[patch." + json.dumps(name) + "]]"))
            for key, value in entry.items():
                lines.append(json.dumps(key) + " = " + json.dumps(value))
    return ("\n".join(lines) + "\n").encode()


def make_suite(verifier, before, after, policy, legacy_after, legacy_policy):
    class ReviewedLockSuccessorTests(unittest.TestCase):
        def setUp(self):
            self.before_doc, self.old = verifier.lock_package_map(before)
            self.after_doc, self.new = verifier.lock_package_map(after)
            self.policy = copy.deepcopy(policy)

        def inspect(self, before_body=None, after_body=None):
            return verifier.inspect_reviewed_successor_delta(
                before if before_body is None else before_body,
                after if after_body is None else after_body,
                self.policy,
            )

        def unchanged_package(self):
            reviewed = {
                tuple(row["identity"])
                for row in self.policy["reviewedSuccessor"]["packages"]
            }
            for package in self.after_doc["package"]:
                identity = (
                    package["name"],
                    package["version"],
                    package.get("source"),
                )
                if (
                    identity not in reviewed
                    and identity in self.old
                    and self.old[identity] == package
                    and "checksum" in package
                ):
                    return package
            self.fail("fixture has no unchanged registry package")

        def test_actual_reviewed_successor_is_accepted(self):
            result = self.inspect()
            self.assertEqual(result["beforePackages"], len(self.old))
            self.assertEqual(result["afterPackages"], len(self.new))
            self.assertTrue(result["preservedUnreviewedPackagesAndEdges"])
            self.assertTrue(result["exactReviewedNonPackageDocument"])

        def test_original_v1_reviewed_transition_is_accepted(self):
            result = verifier.inspect_cargo_delta(before, legacy_after, legacy_policy)
            self.assertTrue(result["preservedOtherVersionsAndChecksums"])
            self.assertTrue(result["pathSyntectSelected"])
            self.assertTrue(result["pasteyPrecise023"])

        def test_fixture_encoding_preserves_complete_documents(self):
            for document in (self.before_doc, self.after_doc):
                self.assertEqual(
                    tomllib.loads(encode_lock(document).decode()), document
                )

        def test_unreviewed_package_addition_is_rejected(self):
            self.after_doc["package"].append(
                {"name": "unreviewed-lock-regression-probe", "version": "0.0.0"}
            )
            with self.assertRaises(AssertionError):
                self.inspect(after_body=encode_lock(self.after_doc))

        def test_unreviewed_package_removal_is_rejected(self):
            self.after_doc["package"].remove(self.unchanged_package())
            with self.assertRaises(AssertionError):
                self.inspect(after_body=encode_lock(self.after_doc))

        def test_unreviewed_checksum_change_is_rejected(self):
            package = self.unchanged_package()
            checksum = package["checksum"]
            package["checksum"] = ("0" if checksum[0] != "0" else "1") + checksum[1:]
            with self.assertRaises(AssertionError):
                self.inspect(after_body=encode_lock(self.after_doc))

        def test_unreviewed_dependency_edge_is_rejected(self):
            package = self.unchanged_package()
            dependencies = package.setdefault("dependencies", [])
            self.assertNotIn("codex-hepta-authbus", dependencies)
            dependencies.append("codex-hepta-authbus")
            with self.assertRaises(AssertionError):
                self.inspect(after_body=encode_lock(self.after_doc))

        def test_reviewed_after_package_mismatch_is_rejected(self):
            row = next(
                row
                for row in self.policy["reviewedSuccessor"]["packages"]
                if row["afterPackage"] is not None
            )
            row["afterPackage"]["unreviewed_field"] = "not-produced-by-cargo"
            with self.assertRaises(AssertionError):
                self.inspect()

        def test_reviewed_before_package_mismatch_is_rejected(self):
            row = next(
                row
                for row in self.policy["reviewedSuccessor"]["packages"]
                if row["beforePackage"] is not None
            )
            row["beforePackage"]["unreviewed_field"] = "not-in-the-reviewed-baseline"
            with self.assertRaises(AssertionError):
                self.inspect()

        def test_missing_reviewed_delta_is_rejected(self):
            self.policy["reviewedSuccessor"]["packages"].pop()
            with self.assertRaises(AssertionError):
                self.inspect()

        def test_duplicate_reviewed_delta_is_rejected(self):
            rows = self.policy["reviewedSuccessor"]["packages"]
            rows.append(copy.deepcopy(rows[0]))
            with self.assertRaises(AssertionError):
                self.inspect()

        def test_unchanged_package_cannot_be_allowlisted(self):
            package = copy.deepcopy(self.unchanged_package())
            self.policy["reviewedSuccessor"]["packages"].append(
                {
                    "identity": [
                        package["name"],
                        package["version"],
                        package.get("source"),
                    ],
                    "beforePackage": package,
                    "afterPackage": copy.deepcopy(package),
                }
            )
            with self.assertRaises(AssertionError):
                self.inspect()

        def test_unreviewed_after_document_change_is_rejected(self):
            self.after_doc["unreviewed_field"] = "unexpected-lock-document-change"
            with self.assertRaises(AssertionError):
                self.inspect(after_body=encode_lock(self.after_doc))

        def test_unreviewed_before_document_change_is_rejected(self):
            self.before_doc["unreviewed_field"] = "unexpected-baseline-change"
            with self.assertRaises(AssertionError):
                self.inspect(before_body=encode_lock(self.before_doc))

        def test_duplicate_lock_package_is_rejected(self):
            self.after_doc["package"].append(
                copy.deepcopy(self.after_doc["package"][0])
            )
            with self.assertRaises(AssertionError):
                self.inspect(after_body=encode_lock(self.after_doc))

        def test_incorrect_reviewed_local_target_is_rejected(self):
            row = next(
                row
                for row in self.policy["reviewedLocalPackages"]["packages"]
                if row["afterTargets"]
            )
            row["afterTargets"].pop()
            with self.assertRaises(AssertionError):
                self.inspect()

        def test_incorrect_reviewed_local_additions_are_rejected(self):
            row = next(
                row
                for row in self.policy["reviewedLocalPackages"]["packages"]
                if row["addedNames"]
            )
            row["addedNames"].pop()
            with self.assertRaises(AssertionError):
                self.inspect()

        def test_incorrect_reviewed_local_removal_is_rejected(self):
            self.policy["reviewedLocalPackages"]["packages"][0]["removedNames"].append(
                "unreviewed-lock-regression-probe"
            )
            with self.assertRaises(AssertionError):
                self.inspect()

    return unittest.defaultTestLoader.loadTestsFromTestCase(ReviewedLockSuccessorTests)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verifier", type=Path, required=True)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--legacy-after", type=Path, required=True)
    parser.add_argument("--legacy-policy", type=Path, required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("lock_verifier", args.verifier)
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    before = verifier.read_regular(args.before, 4 * 1024 * 1024)
    after = verifier.read_regular(args.after, 4 * 1024 * 1024)
    legacy_after = verifier.read_regular(args.legacy_after, 4 * 1024 * 1024)
    policy = json.loads(
        verifier.read_regular(args.policy, 1024 * 1024),
        object_pairs_hook=verifier.pairs,
    )
    legacy_policy = json.loads(
        verifier.read_regular(args.legacy_policy, 1024 * 1024),
        object_pairs_hook=verifier.pairs,
    )
    assert policy["schema"] == "hepta-reviewed-lock-policy-v2"
    assert legacy_policy["schema"] == "hepta-reviewed-lock-policy-v1"
    assert verifier.pin(before) == policy["reviewedLocalPackages"]["beforeLock"]
    assert verifier.pin(before) == legacy_policy["reviewedLocalPackages"]["beforeLock"]
    suite = make_suite(verifier, before, after, policy, legacy_after, legacy_policy)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
