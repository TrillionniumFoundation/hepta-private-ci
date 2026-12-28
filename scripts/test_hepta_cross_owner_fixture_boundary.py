"""Check real test-only ledger fixtures with the unchanged caller verifier."""

import re
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from verify_hepta_callers import (
    VerificationFailure,
    _boundary_rows,
    _load_manifest,
    _strip_cfg_test_items,
    _strip_rust_non_code,
    _verify_boundary,
)


ROOT = Path(__file__).resolve().parents[1]
BOUNDARY_ID = "learning_original_ledger_dataset_freeze"
FIXTURE = "codex-rs/hepta-agentd/src/cross_owner_terminal_test_fixture.rs"
WITHDRAWAL_FIXTURE = "codex-rs/hepta-agentd/src/learning_withdrawal_test_support.rs"
FIXTURES = (FIXTURE, WITHDRAWAL_FIXTURE)
CONTROL = "codex-rs/hepta-agentd/src/terminal_learning.rs"
SINK = "codex-rs/hepta-agentd/src/intuition_policy.rs"
TEST_CFG = "#![cfg(test)]\n\n"


class CrossOwnerFixtureBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        boundary = next(
            boundary
            for boundary in _boundary_rows(_load_manifest(ROOT / "CALLERS.toml"))
            if boundary.identifier == BOUNDARY_ID
        )
        if CONTROL not in boundary.product_callers:
            raise AssertionError("the real positive control must remain declared")
        # This finite index contains one existing product caller, the real
        # definition and sink, and the real fixture. Project only the expected
        # set to that declared caller; the repository manifest is never edited.
        # The separate whole verifier still checks the complete product set.
        cls.boundary = replace(boundary, product_callers=(CONTROL,))
        cls.sources = {
            relative: (ROOT / relative).read_text(encoding="utf-8")
            for relative in (boundary.definition_path, SINK, CONTROL, *FIXTURES)
        }
        cls.parents = {
            relative: (ROOT / relative).read_text(encoding="utf-8")
            for relative in (
                "codex-rs/hepta-agentd/src/lib.rs",
                "codex-rs/hepta-agentd/src/cross_owner_terminal.rs",
                "codex-rs/hepta-agentd/src/cross_owner_terminal_tests.rs",
                "codex-rs/hepta-agentd/src/learning_withdrawal.rs",
                "codex-rs/hepta-agentd/src/learning_withdrawal_tests.rs",
            )
        }

    def verify_fixture(self, fixture, relative=FIXTURE):
        sources = {**self.sources, relative: fixture}
        with tempfile.TemporaryDirectory(
            prefix="cross-owner-caller-boundary-"
        ) as directory:
            root = Path(directory)
            for relative, code in sources.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(code, encoding="utf-8")
            index = {
                relative: _strip_cfg_test_items(_strip_rust_non_code(code))
                for relative, code in sources.items()
            }
            return _verify_boundary(
                root,
                self.boundary,
                index,
                (),
                raw_source_index=sources,
            )

    def test_real_fixture_preserves_the_existing_product_caller(self):
        self.assertIn(
            "mod cross_owner_terminal;",
            self.parents["codex-rs/hepta-agentd/src/lib.rs"],
        )
        self.assertIn(
            '#[cfg(test)]\n#[path = "cross_owner_terminal_tests.rs"]\nmod tests;',
            self.parents["codex-rs/hepta-agentd/src/cross_owner_terminal.rs"],
        )
        self.assertIn(
            '#[path = "cross_owner_terminal_test_fixture.rs"]\nmod fixture;',
            self.parents["codex-rs/hepta-agentd/src/cross_owner_terminal_tests.rs"],
        )
        self.assertIn(
            "mod learning_withdrawal;",
            self.parents["codex-rs/hepta-agentd/src/lib.rs"],
        )
        self.assertIn(
            '#[cfg(test)]\n#[path = "learning_withdrawal_tests.rs"]\nmod tests;',
            self.parents["codex-rs/hepta-agentd/src/learning_withdrawal.rs"],
        )
        self.assertIn(
            '#[path = "learning_withdrawal_test_support.rs"]\nmod support;',
            self.parents["codex-rs/hepta-agentd/src/learning_withdrawal_tests.rs"],
        )
        for relative in FIXTURES:
            with self.subTest(fixture=relative):
                fixture = self.sources[relative]
                self.assertTrue(fixture.startswith(TEST_CFG))
                result = self.verify_fixture(fixture, relative)
                self.assertEqual(result["productCallers"], [CONTROL])

    def test_removing_test_cfg_reproduces_the_original_boundary_failure(self):
        for relative in FIXTURES:
            with self.subTest(fixture=relative):
                fixture = self.sources[relative]
                self.assertTrue(fixture.startswith(TEST_CFG))
                error = (
                    f"{BOUNDARY_ID}: {relative}: "
                    "unresolved possible LedgerWriter::freeze_dataset receiver"
                )
                with self.assertRaisesRegex(VerificationFailure, re.escape(error)):
                    self.verify_fixture(fixture.removeprefix(TEST_CFG), relative)

    def test_a_possible_production_cfg_still_fails_closed(self):
        for relative in FIXTURES:
            with self.subTest(fixture=relative):
                fixture = self.sources[relative]
                self.assertTrue(fixture.startswith(TEST_CFG))
                possible_product = (
                    "#![cfg(any(test, unix))]\n\n" + fixture.removeprefix(TEST_CFG)
                )
                error = (
                    f"{BOUNDARY_ID}: {relative}: "
                    "unresolved possible LedgerWriter::freeze_dataset receiver"
                )
                with self.assertRaisesRegex(VerificationFailure, re.escape(error)):
                    self.verify_fixture(possible_product, relative)


if __name__ == "__main__":
    unittest.main()
