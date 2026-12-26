#!/usr/bin/env python3
"""Regression cases for the enumerated AuthBus capability-definition check."""

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("check-authbus-closed-world.py")
SPEC = importlib.util.spec_from_file_location("authbus_capability_inventory", SCRIPT)
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


class CapabilityBoundaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sources = CHECKER.read_sources()

    def test_current_capabilities_and_legacy_data_are_distinguished(self) -> None:
        self.assertEqual(CHECKER.verify_boundaries(self.sources), [])
        legacy = self.sources["lib.rs"]
        self.assertIn("pub use signed::IssuerRegistration;", legacy)
        self.assertIn("pub use trust::IssuerRecord;", legacy)

    def test_a_raw_owner_module_cannot_be_made_public(self) -> None:
        self.sources["lib.rs"] = self.sources["lib.rs"].replace(
            "mod authority_store;", "pub mod authority_store;", 1
        )
        self.assertIn(
            "raw owner module is not private: authority_store",
            CHECKER.verify_boundaries(self.sources),
        )

    def test_a_raw_host_cannot_be_publicly_reexported(self) -> None:
        self.sources["lib.rs"] = self.sources["lib.rs"].replace(
            "pub(crate) use host::AuthBusAuthorityHost;",
            "pub use host::AuthBusAuthorityHost;",
            1,
        )
        self.assertIn(
            "public raw owner re-export: host",
            CHECKER.verify_boundaries(self.sources),
        )

    def test_capability_fields_cannot_be_externally_writable(self) -> None:
        self.sources["owner.rs"] = self.sources["owner.rs"].replace(
            "    state: Arc<AuthorityState>,", "    pub state: Arc<AuthorityState>,", 1
        )
        self.assertIn(
            "externally writable capability field: AuthBusAuthorityOwner",
            CHECKER.verify_boundaries(self.sources),
        )

    def test_verified_issuer_constructor_cannot_become_public(self) -> None:
        self.sources["verified_issuer.rs"] = self.sources["verified_issuer.rs"].replace(
            "pub(crate) fn from_record(", "pub fn from_record(", 1
        )
        self.assertIn(
            "verified issuer constructor is not crate-private: from_record",
            CHECKER.verify_boundaries(self.sources),
        )

    def test_unregistered_public_operation_is_reported(self) -> None:
        self.sources["owner.rs"] += (
            "\nimpl AuthBusAuthorityOwner {\n    pub fn unchecked_writer(&self) {}\n}\n"
        )
        self.assertIn(
            "AuthBusAuthorityOwner unexpected public operations: unchecked_writer",
            CHECKER.verify_boundaries(self.sources),
        )

    def test_missing_required_definition_is_an_error(self) -> None:
        del self.sources["owner_queue.rs"]
        self.assertEqual(
            CHECKER.verify_boundaries(self.sources),
            ["missing definition files: owner_queue.rs"],
        )


if __name__ == "__main__":
    unittest.main()
