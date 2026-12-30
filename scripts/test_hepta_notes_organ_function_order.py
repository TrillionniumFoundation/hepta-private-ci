"""Exercise Notes startup order through the unchanged production verifier."""

import re
import tempfile
import unittest
from pathlib import Path

from verify_hepta_callers import (
    VerificationFailure,
    _load_manifest,
    _verify_protected_files,
)


ROOT = Path(__file__).resolve().parents[1]
NOTES = "codex-rs/hepta-agentd/src/notes_organ.rs"
ORDER_ERROR = f"{NOTES}:fn run_notes_organ_inner(: required code order missing"


class NotesOrganFunctionOrderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = [
            row
            for row in _load_manifest(ROOT / "CALLERS.toml")["protected_file"]
            if row["path"] == NOTES
        ]
        if len(rows) != 1:
            raise AssertionError("the actual Notes protected-file row must be unique")
        cls.manifest = {"protected_file": rows}
        cls.source = (ROOT / NOTES).read_text(encoding="utf-8")

    def verify_source(self, source):
        with tempfile.TemporaryDirectory(
            prefix="notes-organ-function-order-"
        ) as directory:
            root = Path(directory)
            path = root / NOTES
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")
            return _verify_protected_files(root, self.manifest)

    def test_actual_notes_startup_satisfies_the_original_order(self):
        self.assertEqual(self.verify_source(self.source), [NOTES])

    def test_evidence_owner_wrapper_cannot_supply_the_startup_body(self):
        self.assertEqual(self.source.count("run_notes_organ_with_evidence_owner"), 3)
        self.assertEqual(self.source.count("run_notes_organ_inner"), 2)
        historical_names = self.source.replace(
            "run_notes_organ_inner", "run_notes_organ_with_admitted_store"
        ).replace("run_notes_organ_with_evidence_owner", "run_notes_organ_inner")
        with self.assertRaisesRegex(VerificationFailure, re.escape(ORDER_ERROR)):
            self.verify_source(historical_names)

    def test_profile_admission_after_owner_attachment_is_rejected(self):
        profile = "    config.require_notes_organ_profile()?;\n"
        ready = "    state.mark_notes_organ_ready()?;\n"
        self.assertEqual(self.source.count(profile), 1)
        self.assertEqual(self.source.count(ready), 1)
        reordered = self.source.replace(profile, "", 1).replace(
            ready, profile + ready, 1
        )
        with self.assertRaisesRegex(VerificationFailure, re.escape(ORDER_ERROR)):
            self.verify_source(reordered)


if __name__ == "__main__":
    unittest.main()
