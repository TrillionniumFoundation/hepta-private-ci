"""Exercise discovery and fail-closed admission of the retained Bellman owner."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from joint_action_table_inputs import historical_inputs


OWNER = {
    "revision": "2a7da342bbae88232cc798973aa039947ced5567",
    "tree": "418846b95438c85cd8d2f64d462aec1c42855798",
    "path": "codex-rs/hepta-bellman-operator/src/joint_action_table.rs",
    "bytes": 5404,
    "sha256": "d4fb5c7e78c1680adb80bbde307210c19cb9878a4d0025a222d6d4ed53327c16",
    "git_blob": "17acd6a685cb78b9a304fcee34b5c446b8e9de1c",
    "body_retained_exactly_for_tests": True,
}


class HistoricalInputTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / "hia").mkdir()
        self.source = self.root / "hia/joint_action_table_owner.hepta"
        self.contract = self.root / "hia/joint_action_table_owner.buffer_contract.json"
        self.manifest = self.root / "hia/toolchain.json"
        self.source.write_bytes(b"joint-owner-fixture\n")
        self.document = {
            "schema": "codex.hia.joint-action-table-owner-buffer-contract.v1",
            "source_bytes": self.source.stat().st_size,
            "source_sha256": hashlib.sha256(self.source.read_bytes()).hexdigest(),
            "original_owner": dict(OWNER),
        }
        self.contract.write_text(json.dumps(self.document))
        self.manifest.write_text(json.dumps({"modules": ["joint_action_table_owner"]}))

    def test_complete_owner_is_declared_without_mutating_inputs(self):
        paths = (self.source, self.contract, self.manifest)
        before = {path: path.read_bytes() for path in paths}
        expected = {key: value for key, value in OWNER.items()
                    if key != "body_retained_exactly_for_tests"}
        self.assertEqual(historical_inputs(self.root), [{**expected, "ancestor": True}])
        self.assertEqual({path: path.read_bytes() for path in paths}, before)

    def test_missing_and_symlinked_components_are_rejected(self):
        for path in (self.source, self.contract, self.manifest):
            with self.subTest(path=path.name):
                raw = path.read_bytes()
                path.unlink()
                with self.assertRaises(ValueError):
                    historical_inputs(self.root)
                target = self.root / "retained"
                target.write_bytes(raw)
                path.symlink_to(target)
                with self.assertRaises(ValueError):
                    historical_inputs(self.root)
                path.unlink()
                path.write_bytes(raw)
                target.unlink()

    def test_changed_authority_and_current_source_are_rejected(self):
        for key, value in OWNER.items():
            with self.subTest(key=key):
                changed = copy.deepcopy(self.document)
                changed["original_owner"][key] = False if value is True else "changed"
                self.contract.write_text(json.dumps(changed))
                with self.assertRaises(ValueError):
                    historical_inputs(self.root)
        self.contract.write_text(json.dumps(self.document))
        self.source.write_bytes(b"changed\n")
        with self.assertRaises(ValueError):
            historical_inputs(self.root)

    def test_partial_duplicate_and_malformed_selection_are_rejected(self):
        for modules in ([], ["joint_action_table_owner"] * 2, None, "joint_action_table_owner", [1]):
            with self.subTest(modules=modules):
                self.manifest.write_text(json.dumps({"modules": modules}))
                with self.assertRaises(ValueError):
                    historical_inputs(self.root)
        self.manifest.write_text(json.dumps({"modules": []}))
        self.source.unlink()
        self.contract.unlink()
        self.assertEqual(historical_inputs(self.root), [])
        self.manifest.unlink()
        self.assertEqual(historical_inputs(self.root), [])


if __name__ == "__main__":
    unittest.main()
