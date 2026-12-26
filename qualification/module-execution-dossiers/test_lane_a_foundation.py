"""Closed-world tests for Lane A current implementation truth."""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/verify_lane_a_foundation.py"
SPEC = importlib.util.spec_from_file_location("verify_lane_a_foundation", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
verify = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verify)


class LaneAFoundationTruthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.matrix = verify.read_json(verify.MATRIX_PATH)
        cls.capability_map = verify.read_json(verify.CAPABILITY_MAP_PATH)
        cls.operations_capability_map = verify.read_json(verify.OPS_CAPABILITY_MAP_PATH)

    def test_exact_repository_truth_is_valid(self) -> None:
        verify.validate_matrix(self.matrix)

    def test_closed_world_module_set(self) -> None:
        self.assertEqual(
            [row["module"] for row in self.matrix["modules"]],
            verify.EXPECTED_MODULES,
        )
        self.assertEqual(self.matrix["moduleCoverage"], 7)

    def test_every_current_capability_has_one_evidence_mapping(self) -> None:
        verify.validate_capability_map(self.matrix, self.capability_map)
        declared = [
            (row["module"], capability)
            for row in self.matrix["modules"]
            for capability in row["currentCapabilities"]
        ]
        mapped = [
            (entry["module"], entry["summary"])
            for entry in self.capability_map["entries"]
        ]
        standalone = verify.validate_operations_capability_map(
            self.operations_capability_map
        )
        flat_by_id = {
            entry["capabilityId"]: entry for entry in self.capability_map["entries"]
        }
        self.assertTrue(set(standalone).isdisjoint(flat_by_id))
        self.assertEqual(len(mapped), 43)
        self.assertEqual(
            self.operations_capability_map["productCapabilityCoverageContribution"], 0
        )
        self.assertEqual(len(declared), len(set(declared)))
        self.assertEqual(len(mapped), len(set(mapped)))
        self.assertCountEqual(mapped, declared)
        self.assertEqual(mapped, declared)
        self.assertEqual(
            self.operations_capability_map["entryCount"],
            len(self.operations_capability_map["entries"]),
        )
        self.assertEqual(
            self.capability_map["entryCount"],
            len(self.capability_map["entries"]),
        )

    def test_standalone_operations_declaration_cannot_drop_or_promote_capabilities(
        self,
    ) -> None:
        for mutation in (
            lambda value: value["entries"].pop(),
            lambda value: value["entries"][0].__setitem__(
                "productionCaller", "unproven"
            ),
            lambda value: value["entries"][0].__setitem__("activation", "activated"),
            lambda value: value["entries"][0].__setitem__("receiptStatus", "passed"),
        ):
            with self.subTest(mutation=mutation):
                value = deepcopy(self.operations_capability_map)
                mutation(value)
                with self.assertRaises(verify.VerificationError):
                    verify.validate_operations_capability_map(value)
        value = deepcopy(self.capability_map)
        product_index = next(
            index
            for index, row in enumerate(value["entries"])
            if row["capabilityId"] == "kernel.operations.durable-owner.v1"
        )
        original_product = value["entries"][product_index]
        standalone = {
            "module": "kernel.operations",
            **deepcopy(self.operations_capability_map["entries"][0]),
        }
        state = self.matrix["modules"][3]["states"]
        standalone["summary"] = original_product["summary"]
        standalone["durability"] = state["durability"]
        standalone["activation"] = state["activation"]
        value["entries"][product_index] = standalone
        with self.assertRaises(verify.VerificationError):
            verify.validate_capability_map(self.matrix, value)

        renamed = deepcopy(value)
        renamed["entries"][product_index]["capabilityId"] += ".unregistered"
        with self.assertRaises(verify.VerificationError):
            verify.validate_capability_map(self.matrix, renamed)

    def test_standalone_evidence_missing_extra_duplicate_or_reordered_is_rejected(
        self,
    ) -> None:
        entries = self.operations_capability_map["entries"]
        for invalid in (
            entries[:-1],
            [*entries, entries[0]],
            [entries[0], entries[0], *entries[2:]],
            [entries[1], entries[0], *entries[2:]],
        ):
            with self.subTest(ids=[row["capabilityId"] for row in invalid]):
                value = deepcopy(self.operations_capability_map)
                value["entries"] = invalid
                value["entryCount"] = len(invalid)
                with self.assertRaises(verify.VerificationError):
                    verify.validate_operations_source_evidence(value)

    def test_operations_owners_cannot_supply_each_others_evidence(self) -> None:
        product = deepcopy(self.capability_map)
        integrated = next(
            row
            for row in product["entries"]
            if row["capabilityId"] == "kernel.operations.durable-owner.v1"
        )
        standalone = deepcopy(self.operations_capability_map)
        original_product_anchors = integrated["sourceEvidence"]
        integrated["sourceEvidence"] = standalone["entries"][0]["sourceEvidence"]
        with self.assertRaisesRegex(verify.VerificationError, "product evidence owner"):
            verify.validate_capability_map(self.matrix, product)
        standalone["entries"][0]["sourceEvidence"] = original_product_anchors
        with self.assertRaisesRegex(
            verify.VerificationError, "standalone evidence owner"
        ):
            verify.validate_operations_source_evidence(standalone)

    def test_standalone_scope_state_or_missing_anchors_cannot_grant_product_coverage(
        self,
    ) -> None:
        for field, invalid in (
            ("owner", "codex-rs/hepta-memory"),
            ("role", "product_current_capabilities"),
            ("productCapabilityCoverageContribution", 5),
            ("productQualification", "passed"),
        ):
            with self.subTest(header=field):
                value = deepcopy(self.operations_capability_map)
                value[field] = invalid
                with self.assertRaises(verify.VerificationError):
                    verify.validate_operations_source_evidence(value)
        for field, invalid in (
            ("durability", "sqlite_wal_full_integrated_owner"),
            ("activation", "product_activated"),
            ("productionCaller", "agentd"),
            ("sourceEvidence", []),
            ("positiveTests", []),
            ("negativeTests", []),
        ):
            with self.subTest(entry=field):
                value = deepcopy(self.operations_capability_map)
                value["entries"][0][field] = invalid
                with self.assertRaises(verify.VerificationError):
                    verify.validate_operations_source_evidence(value)

    def test_protocol_missing_duplicate_reordered_or_cross_owner_is_rejected(
        self,
    ) -> None:
        registry = verify.read_json(verify.PROTOCOL_REGISTRY_PATH)
        rows = registry["protocols"]
        for invalid in (
            rows[:4] + rows[5:],
            rows[:4] + [rows[3]] + rows[5:],
            rows[:3] + [rows[4], rows[3]] + rows[5:],
        ):
            with self.subTest(ids=[row["protocolId"] for row in invalid]):
                value = deepcopy(registry)
                value["protocols"] = invalid
                with self.assertRaises(verify.VerificationError):
                    verify.validate_protocol_registry(value)
        for index in (3, 4):
            for field in ("owner", "scope", "source"):
                with self.subTest(index=index, field=field):
                    value = deepcopy(registry)
                    value["protocols"][index][field] = rows[7 - index][field]
                    with self.assertRaises(verify.VerificationError):
                        verify.validate_protocol_registry(value)

    def test_operations_cannot_claim_unimplemented_durability(self) -> None:
        value = deepcopy(self.matrix)
        value["modules"][3]["states"]["durability"] = "durable"
        with self.assertRaises(verify.VerificationError):
            verify.validate_matrix(value)

    def test_authbus_cannot_claim_policy_quota_or_key_hosting(self) -> None:
        for capability in (
            "authorization policy evaluation",
            "quota reservation and settlement",
            "host trust provisioning and key lifecycle management",
        ):
            with self.subTest(capability=capability):
                value = deepcopy(self.matrix)
                value["modules"][5]["currentCapabilities"].append(capability)
                with self.assertRaises(verify.VerificationError):
                    verify.validate_matrix(value)

    def test_authbus_cannot_claim_all_replay_paths_are_durable(self) -> None:
        value = deepcopy(self.matrix)
        value["modules"][5]["states"]["durability"] = "durable"
        with self.assertRaises(verify.VerificationError):
            verify.validate_matrix(value)

    def test_repository_cannot_self_grant_acceptance(self) -> None:
        value = deepcopy(self.matrix)
        value["closure"]["externalAcceptance"] = "closed"
        with self.assertRaises(verify.VerificationError):
            verify.validate_matrix(value)

    def test_current_and_target_capabilities_are_disjoint(self) -> None:
        for row in self.matrix["modules"]:
            self.assertFalse(
                set(row["currentCapabilities"]) & set(row["targetOnlyCapabilities"])
            )

    def test_missing_extra_or_duplicate_capability_mapping_is_rejected(self) -> None:
        entries = self.capability_map["entries"]
        extra = {
            **entries[0],
            "capabilityId": "test.undeclared.v1",
            "summary": "undeclared capability",
        }
        duplicate_mapping = {**entries[0], "capabilityId": "test.duplicate.v1"}
        for case, invalid_entries in (
            ("missing", entries[:-1]),
            ("extra", [*entries, extra]),
            ("duplicate_id", [*entries, entries[0]]),
            ("duplicate_mapping", [*entries, duplicate_mapping]),
        ):
            with self.subTest(case=case):
                value = deepcopy(self.capability_map)
                value["entries"] = invalid_entries
                value["entryCount"] = len(invalid_entries)
                with self.assertRaises(verify.VerificationError):
                    verify.validate_capability_map(self.matrix, value)

    def test_unproven_production_caller_is_rejected(self) -> None:
        value = deepcopy(self.capability_map)
        value["entries"][0]["productionCaller"] = "unproven-product"
        with self.assertRaises(verify.VerificationError):
            verify.validate_capability_map(self.matrix, value)

    def test_frozen_wire_vector_is_self_consistent(self) -> None:
        verify.validate_wire_vector()

    def test_source_receipt_preserves_scope_and_nonclaims(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "receipt.json"
            verify.write_source_receipt(output, verify.git_value("rev-parse", "HEAD"))
            receipt = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(receipt["moduleCoverage"], 7)
        self.assertEqual(
            receipt["capabilityCoverage"],
            self.capability_map["entryCount"],
        )
        standalone = receipt["standaloneOperationsSourceEvidence"]
        self.assertEqual(
            standalone["entryCount"], self.operations_capability_map["entryCount"]
        )
        self.assertEqual(standalone["productCapabilityCoverageContribution"], 0)
        self.assertEqual(standalone["productQualification"], "not_granted")
        self.assertEqual(standalone["owner"], "codex-rs/hepta-operations")
        self.assertEqual(receipt["productOperationsOwner"], "codex-rs/hepta-memory")
        self.assertEqual(
            standalone["sha256"],
            verify.hashlib.sha256(
                verify.canonical(self.operations_capability_map)
            ).hexdigest(),
        )
        self.assertEqual(
            receipt["currentImplementationTruth"], "source_and_test_anchored"
        )
        self.assertEqual(receipt["targetArchitectureImplementation"], "partial")
        self.assertEqual(receipt["externalAcceptance"], "not_claimed")
        current = verify.validate_native_bindings()["currentSourceBinding"]
        self.assertEqual(receipt["nativeSourceObservations"], current["observations"])
        self.assertEqual(receipt["sourceSha"], current["sourceSha"])
        self.assertEqual(receipt["sourceTree"], current["sourceTree"])

    def test_operations_semantic_replay_guards_are_source_pinned(self) -> None:
        model = (ROOT / "codex-rs/hepta-operations/src/model.rs").read_text(
            encoding="utf-8"
        )
        ledger = (ROOT / "codex-rs/hepta-operations/src/ledger.rs").read_text(
            encoding="utf-8"
        )
        outbox = (ROOT / "codex-rs/hepta-operations/src/outbox.rs").read_text(
            encoding="utf-8"
        )
        tests = (ROOT / "codex-rs/hepta-operations/src/ledger_tests.rs").read_text(
            encoding="utf-8"
        )
        outbox_tests = (
            ROOT / "codex-rs/hepta-operations/src/outbox_tests.rs"
        ).read_text(encoding="utf-8")
        self.assertIn("ReferenceAuthorityWitness::expected_digest", tests)
        self.assertIn("reference_witness_digest_binds_every_semantic_field", tests)
        self.assertIn(
            "authorized_replay_revalidates_payload_operation_and_expiry", tests
        )
        self.assertIn("pub fn expected_digest", model)
        self.assertIn("AuthorityWitnessDigestMismatch", model)
        self.assertIn("if !witness.validates(&record.key, now_unix_ms)", ledger)
        self.assertIn("owner_generation: Generation", outbox)
        self.assertIn("acknowledged_replay_retains_generation_fence", outbox_tests)

    def test_operations_durable_recovery_guards_are_source_pinned(self) -> None:
        store = (ROOT / "codex-rs/hepta-operations/src/durable_store.rs").read_text(
            encoding="utf-8"
        )
        dispatch = (
            ROOT / "codex-rs/hepta-operations/src/durable_dispatch.rs"
        ).read_text(encoding="utf-8")
        tests = (
            ROOT / "codex-rs/hepta-operations/src/durable_store_tests.rs"
        ).read_text(encoding="utf-8")
        self.assertIn('begin_with("BEGIN IMMEDIATE")', store)
        self.assertIn("recover_expired_leases_tx", store)
        self.assertIn("authority.claim(signed, &binding)?", store)
        self.assertIn(
            "self.execute_authorized_in_transaction(authorized, effect)", store
        )
        self.assertIn(
            "Arc::ptr_eq(&self.dispatch_owner, &authorized.dispatch_owner)", dispatch
        )
        ordered = (
            'begin_with("BEGIN IMMEDIATE")',
            "ensure_clock_not_behind(&mut tx, entry_now).await?",
            "require_current_lease(&mut tx, &claim, entry_now).await?",
            "operation.intent != claim.intent || operation.writer_fence != claim.fence",
            "operation.state != DurableOperationState::Dispatching",
            "let token = authorized",
            "let authority: &FinalUseAuthority = &authorized.authority;",
            ".with_dispatch_boundary(token, &authorized.binding, || {",
            "validate_claim_snapshot(&status, &claim, admitted_at)?",
            "Ok((admitted_at, effect(&operation.intent)))",
            "let (admitted_at, observation) = match entry",
            "tx.commit().await.map_err(sqlx_error)?",
        )
        cursor = 0
        for marker in ordered:
            found = dispatch.find(marker, cursor)
            self.assertGreaterEqual(found, 0, marker)
            cursor = found + len(marker)
        self.assertIn(
            "crash_after_dispatch_admission_recovers_as_indeterminate_not_retryable",
            tests,
        )
        self.assertIn("migration_checksum_tamper_fails_reopen", tests)

    def test_evidence_migration_contract_is_fail_closed(self) -> None:
        store = (ROOT / "docs/lane-a-foundation/kernel.evidence/STORE_V1.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("fail closed", store)
        self.assertNotIn("fail open", store.lower())

    def test_current_protocol_registry_is_closed_world_and_non_authorizing(
        self,
    ) -> None:
        registry = json.loads(
            (ROOT / "docs/lane-a-foundation/PROTOCOL_REGISTRY_V1.json").read_text(
                encoding="utf-8"
            )
        )
        verify.validate_protocol_registry(registry)
        self.assertEqual(registry["schemaVersion"], 1)
        self.assertEqual(registry["lane"], "LANE-A-FOUNDATION")
        self.assertEqual(registry["authority"], "none")
        self.assertEqual(
            [(row["module"], row["protocolId"]) for row in registry["protocols"]],
            [
                ("platform.types", "hepta.platform.types.primitives.v1"),
                ("platform.wire", "hepta.platform.wire.versioned-envelope.v2"),
                ("kernel.authority", "hepta.kernel.authority.final-use.v1"),
                (
                    "kernel.operations",
                    "hepta.kernel.operations.durable-ledger-outbox.v1",
                ),
                ("kernel.operations", "hepta.kernel.operations.durable-owner.v1"),
                ("kernel.evidence", "hepta.kernel.evidence.sqlite-lineage.v1"),
                ("auth.authbus", "hepta.authbus.signed-message.v1"),
                ("secrets.heptabao", "hepta.secrets.heptabao.kv-v2-read.v1"),
            ],
        )
        self.assertEqual(
            [(row["module"], row["protocolId"]) for row in registry["protocols"]],
            verify.PROTOCOL_IDENTITIES,
        )
        self.assertEqual(len(registry["protocols"]), 8)
        self.assertEqual(len({row["protocolId"] for row in registry["protocols"]}), 8)
        self.assertEqual(
            {row["module"] for row in registry["protocols"]},
            set(verify.EXPECTED_MODULES),
        )
        self.assertEqual(len({row["module"] for row in registry["protocols"]}), 7)
        for row in registry["protocols"]:
            self.assertTrue(row["protocolId"].startswith("hepta."))
            self.assertTrue(row["source"])
            self.assertTrue(row["invariants"])
        operations = registry["protocols"][3]
        self.assertEqual(
            operations["protocolId"],
            "hepta.kernel.operations.durable-ledger-outbox.v1",
        )
        self.assertEqual(
            operations["legacyProtocolId"],
            "hepta.kernel.operations.reference-model.v1",
        )

        self.assertEqual(
            operations["kind"],
            "sqlite_durable_operation_ledger_and_transactional_outbox",
        )
        self.assertEqual(
            operations["source"],
            [
                "codex-rs/hepta-operations/src/durable_model.rs",
                "codex-rs/hepta-operations/src/durable_store.rs",
                "codex-rs/hepta-operations/src/durable_dispatch.rs",
                "codex-rs/hepta-operations/src/dispatcher.rs",
                "codex-rs/hepta-operations/src/destination_dedupe.rs",
                "codex-rs/hepta-operations/migrations/0001_durable_operations.sql",
            ],
        )
        for invariant in (
            "operation intent and source outbox are co-committed in one BEGIN IMMEDIATE transaction",
            "a real non-serializable kernel.authority final-use token is consumed immediately around effect entry",
            "source implementation does not grant product activation operator acceptance promotion or release",
        ):
            self.assertIn(invariant, operations["invariants"])
        product_operations = registry["protocols"][4]
        self.assertEqual(
            product_operations["protocolId"],
            "hepta.kernel.operations.durable-owner.v1",
        )
        self.assertEqual(
            product_operations["kind"],
            "sqlite_durable_operation_outbox_and_reconciliation",
        )
        self.assertEqual(
            product_operations["source"],
            [
                "codex-rs/hepta-operations/src/model.rs",
                "codex-rs/hepta-memory/migrations/0011_kernel_operations.sql",
                "codex-rs/hepta-memory/migrations/0012_kernel_operation_dispatch_claims.sql",
                "codex-rs/hepta-memory/src/production_writer.rs",
                "codex-rs/hepta-memory/src/production_cognitive_source_target.rs",
            ],
        )
        for invariant in (
            "OperationIntentV1 semantic digest binds operation subject destination payload scope policy generation and optional predecessor",
            "dispatch request carries full semantic digest and predecessor expectation to the destination",
            "transport acknowledgement is not terminality and lost acknowledgement reconciles through an independent destination observer",
        ):
            self.assertIn(invariant, product_operations["invariants"])

        self.assertEqual(operations["owner"], "codex-rs/hepta-operations")
        self.assertEqual(operations["scope"], "standalone_source_evidence")
        self.assertEqual(product_operations["owner"], "codex-rs/hepta-memory")
        self.assertEqual(product_operations["scope"], "product_current_contract")

    def test_native_observation_manifest_binds_current_candidate_blobs(self) -> None:
        bindings = json.loads(
            (
                ROOT
                / "qualification/module-execution-dossiers/NATIVE_BINDINGS_LANE_A.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(
            bindings["sourceCodeCommitRole"], "provenance_only_non_authoritative"
        )
        self.assertEqual(
            bindings["candidateBinding"],
            "runtime_head_tree_and_source_blob_receipt",
        )
        observed_digest = verify.hashlib.sha256(
            verify.json.dumps(
                bindings["observations"],
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode()
        ).hexdigest()
        self.assertEqual(bindings["sourceObservationDigest"], observed_digest)
        current = verify.validate_native_bindings()["currentSourceBinding"]
        self.assertEqual(current["sourceSha"], verify.git_value("rev-parse", "HEAD"))
        self.assertEqual(
            current["sourceTree"], verify.git_value("rev-parse", "HEAD^{tree}")
        )
        for observed, historical in zip(
            current["observations"], bindings["observations"], strict=True
        ):
            data = (ROOT / observed["path"]).read_bytes()
            self.assertEqual(observed["blobSha"], verify.git_blob_sha(data))
            self.assertEqual(observed["historicalBlobSha"], historical["blobSha"])


if __name__ == "__main__":
    unittest.main()
