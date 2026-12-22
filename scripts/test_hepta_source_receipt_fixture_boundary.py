"""Check the real test-only source receipt with the unchanged nominal verifier."""

import re
import tempfile
import unittest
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
BOUNDARY_ID = "cell_q24_original_source_receipt_create"
CRATE_ROOT = "codex-rs/hepta-agentd/src/lib.rs"
PROFILE = "codex-rs/hepta-agentd/src/cell_q24_profile_dataset.rs"
CARGO = "codex-rs/hepta-agentd/Cargo.toml"
FIXTURE = "codex-rs/hepta-agentd/src/cell_q24_source_receipt_tests.rs"
TEST_CFG = "#![cfg(test)]\n\n"
PARENT_CHAIN = (
    (CRATE_ROOT, "mod runtime;"),
    (
        "codex-rs/hepta-agentd/src/runtime.rs",
        '#[cfg(test)]\n#[path = "runtime_tests.rs"]\nmod tests;',
    ),
    (
        "codex-rs/hepta-agentd/src/runtime_tests.rs",
        '#[path = "circuit_task_ingress_tests.rs"]\nmod circuit_task_ingress;',
    ),
    (
        "codex-rs/hepta-agentd/src/circuit_task_ingress_tests.rs",
        '#[path = "circuit_q24_task_ingress_tests.rs"]\nmod q24_tests;',
    ),
    (
        "codex-rs/hepta-agentd/src/circuit_q24_task_ingress_tests.rs",
        '#[path = "cell_q24_dataset_training_ingress_tests.rs"]\nmod dataset_training;',
    ),
    (
        "codex-rs/hepta-agentd/src/cell_q24_dataset_training_ingress_tests.rs",
        '#[path = "cell_q24_source_receipt_tests.rs"]\nmod source_receipts;',
    ),
)


class SourceReceiptFixtureBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boundary = next(
            boundary
            for boundary in _boundary_rows(_load_manifest(ROOT / "CALLERS.toml"))
            if boundary.identifier == BOUNDARY_ID
        )
        if not cls.boundary.receiver_nominal:
            raise AssertionError(
                "the real definition-backed boundary must remain enabled"
            )
        if cls.boundary.product_callers:
            raise AssertionError("the real boundary must retain its empty product set")
        cls.sources = {
            relative: (ROOT / relative).read_text(encoding="utf-8")
            for relative in (
                CRATE_ROOT,
                PROFILE,
                cls.boundary.definition_path,
                FIXTURE,
            )
        }
        cls.cargo = (ROOT / CARGO).read_text(encoding="utf-8")
        cls.parents = {
            relative: (ROOT / relative).read_text(encoding="utf-8")
            for relative, _ in PARENT_CHAIN
        }

    def verify_fixture(self, fixture):
        sources = {**self.sources, FIXTURE: fixture}
        with tempfile.TemporaryDirectory(
            prefix="source-receipt-caller-boundary-"
        ) as directory:
            root = Path(directory)
            for relative, code in {**sources, CARGO: self.cargo}.items():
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

    def test_real_test_fixture_has_no_product_callers(self):
        for relative, registration in PARENT_CHAIN:
            with self.subTest(parent=relative):
                self.assertIn(registration, self.parents[relative])
        self.assertIn(
            '#![cfg(target_os = "linux")]',
            self.parents["codex-rs/hepta-agentd/src/circuit_task_ingress_tests.rs"],
        )
        fixture = self.sources[FIXTURE]
        self.assertTrue(fixture.startswith(TEST_CFG))
        result = self.verify_fixture(fixture)
        self.assertEqual(result["productCallers"], [])

    def test_removing_test_cfg_reproduces_the_original_nominal_failure(self):
        fixture = self.sources[FIXTURE]
        self.assertTrue(fixture.startswith(TEST_CFG))
        error = f"{BOUNDARY_ID}: unsupported local authority type shadowing"
        with self.assertRaisesRegex(VerificationFailure, re.escape(error)):
            self.verify_fixture(fixture.removeprefix(TEST_CFG))

    def test_a_possible_production_cfg_still_fails_closed(self):
        fixture = self.sources[FIXTURE]
        self.assertTrue(fixture.startswith(TEST_CFG))
        possible_product = "#![cfg(any(test, unix))]\n\n" + fixture.removeprefix(
            TEST_CFG
        )
        error = f"{BOUNDARY_ID}: unsupported local authority type shadowing"
        with self.assertRaisesRegex(VerificationFailure, re.escape(error)):
            self.verify_fixture(possible_product)


if __name__ == "__main__":
    unittest.main()
