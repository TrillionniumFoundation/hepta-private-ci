"""Closed-world tests for Lane A current implementation truth."""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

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
        self.assertEqual(
            self.capability_map["entryCount"], len(self.capability_map["entries"])
        )
        mapped.extend(
            ("kernel.operations", entry["summary"])
            for entry in self.operations_capability_map["entries"]
        )
        self.assertEqual(len(declared), len(set(declared)))
        self.assertEqual(len(mapped), len(set(mapped)))
        self.assertCountEqual(mapped, declared)
        self.assertEqual(
            self.operations_capability_map["entryCount"],
            len(self.operations_capability_map["entries"]),
        )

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

    def test_operations_extension_cannot_duplicate_or_promote_primary_evidence(
        self,
    ) -> None:
        for case in (
            "duplicate_id",
            "missing",
            "promoted_activation",
            "wrong_module",
            "unproven_caller",
        ):
            with self.subTest(case=case):
                value = deepcopy(self.operations_capability_map)
                if case == "duplicate_id":
                    value["entries"][0]["capabilityId"] = self.capability_map[
                        "entries"
                    ][0]["capabilityId"]
                elif case == "missing":
                    value["entries"].pop()
                    value["entryCount"] = len(value["entries"])
                elif case == "promoted_activation":
                    value["entries"][0]["activation"] = "production_activated"
                elif case == "wrong_module":
                    value["entries"][0]["module"] = "kernel.authority"
                else:
                    value["entries"][0]["productionCaller"] = "unproven-product"
                with patch("lane_a_foundation_core.read_json", return_value=value):
                    with self.assertRaises(verify.VerificationError) as rejected:
                        verify.validate_capability_map(self.matrix, self.capability_map)
                    if case == "unproven_caller":
                        self.assertIn(
                            "has no production caller", str(rejected.exception)
                        )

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
            self.capability_map["entryCount"]
            + self.operations_capability_map["entryCount"],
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
        tests = (
            ROOT / "codex-rs/hepta-operations/src/durable_store_tests.rs"
        ).read_text(encoding="utf-8")
        self.assertIn('begin_with("BEGIN IMMEDIATE")', store)
        self.assertIn("recover_expired_leases_tx", store)
        self.assertIn("authority.claim(signed, &binding)?", store)
        dispatch = (
            ROOT / "codex-rs/hepta-operations/src/durable_dispatch.rs"
        ).read_text(encoding="utf-8")
        self.assertIn('#[path = "durable_dispatch.rs"]', store)
        self.assertIn(
            "self.execute_authorized_in_transaction(authorized, effect)", store
        )
        for guard in (
            "Arc::ptr_eq(&self.dispatch_owner, &authorized.dispatch_owner)",
            'begin_with("BEGIN IMMEDIATE")',
            "require_current_lease(&mut tx, &claim, now_millis()?)",
            "operation.intent != claim.intent || operation.writer_fence != claim.fence",
            "operation.state != DurableOperationState::Dispatching",
            "authority.with_dispatch_boundary(token, &authorized.binding, || {",
            "validate_claim_snapshot(&status, &claim, admitted_at)?",
            "effect(&operation.intent)",
            "DurableOperationError::DispatchCleanup",
            "tx.commit().await.map_err(sqlx_error)?",
        ):
            with self.subTest(guard=guard):
                self.assertIn(guard, dispatch)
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
        self.assertEqual(len(registry["protocols"]), 8)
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


class LaneASourceBoundaryRegressionTests(unittest.TestCase):
    """Exercise the original source gate against current owner/type boundaries."""

    SOURCE_FILES = (
        "codex-rs/hepta-types/src/lib.rs",
        "codex-rs/hepta-wire/src/envelope.rs",
        "codex-rs/hepta-operations/src/lib.rs",
        "codex-rs/hepta-operations/src/model.rs",
        "codex-rs/hepta-operations/src/ledger.rs",
        "codex-rs/hepta-operations/src/outbox.rs",
        "codex-rs/hepta-authbus/src/lib.rs",
        "codex-rs/hepta-authbus/src/signed.rs",
        "codex-rs/hepta-authbus/src/crypto.rs",
        "codex-rs/hepta-evidence/src/authbus_store.rs",
        "codex-rs/hepta-bao-adapter/src/https_consumer.rs",
    )

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for relative in self.SOURCE_FILES:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / relative).read_bytes())
        self.migrations = self.root / "codex-rs/hepta-evidence/migrations"
        self.migrations.mkdir(parents=True)
        for name in verify.MIGRATIONS:
            source = ROOT / "codex-rs/hepta-evidence/migrations" / name
            (self.migrations / name).write_bytes(source.read_bytes())

    def reject_replacement(
        self, relative: str, original: str, replacement: str, diagnostic: str
    ) -> None:
        path = self.root / relative
        before = path.read_text(encoding="utf-8")
        self.assertIn(original, before)
        try:
            path.write_text(before.replace(original, replacement, 1), encoding="utf-8")
            with self.assertRaisesRegex(verify.VerificationError, diagnostic):
                verify.validate_source_specific(self.root)
        finally:
            path.write_text(before, encoding="utf-8")

    def test_current_source_owner_and_typed_authentication_contract_pass(self) -> None:
        verify.validate_source_specific(self.root)

    def test_standalone_namespace_and_actual_product_owner_remain_required(
        self,
    ) -> None:
        for marker in (
            "pub mod standalone_sqlite_qualification {",
            "pub use crate::durable_store::StandaloneSqliteOperationStore;",
            "pub use crate::dispatcher::StandaloneSqliteDispatcher;",
            "pub use crate::durable_model::StandaloneSqliteOperationIntentV1;",
            "The Agentd product owner is CognitiveStore",
            "must never dual-write one logical operation",
        ):
            with self.subTest(marker=marker):
                self.reject_replacement(
                    "codex-rs/hepta-operations/src/lib.rs",
                    marker,
                    "removed_owner_boundary",
                    "source-specific check missing",
                )

    def test_typed_authentication_preserves_both_verifiers_and_mismatch_rejection(
        self,
    ) -> None:
        for marker in (
            "match (self, signature)",
            "(Self::Ed25519(key), AuthBusSignature::Ed25519(bytes))",
            ".verify_strict(message, &ed25519_dalek::Signature::from_bytes(bytes))",
            "(Self::MlDsa65(spki), AuthBusSignature::MlDsa65(bytes))",
            "PqNativeVerifier::from_pinned_spki(spki.as_slice(), key_id)",
            ".verify_exact_message(message, bytes.as_slice())",
            "                Ok(())\n            }\n            _ => Err(Error::InvalidSignature),",
        ):
            with self.subTest(marker=marker):
                self.reject_replacement(
                    "codex-rs/hepta-authbus/src/crypto.rs",
                    marker,
                    "removed_authentication_guard",
                    "source-specific check missing",
                )

    def test_signed_admission_keeps_issuer_profile_scope_and_payload_checks(
        self,
    ) -> None:
        for marker in (
            "self.claims.issuer_id != issuer.issuer_id || self.claims.key_epoch != issuer.key_epoch",
            ".signing_bytes_for(issuer.verifying_key.algorithm())",
            "revoked: issuer.revoked,",
            "expected_scope,",
            "expected_payload,",
        ):
            with self.subTest(marker=marker):
                self.reject_replacement(
                    "codex-rs/hepta-authbus/src/signed.rs",
                    marker,
                    "removed_signed_admission_guard",
                    "source-specific check missing",
                )

    def test_missing_legacy_or_new_migration_is_rejected(self) -> None:
        for name in (
            "0001_governance.sql",
            "0013_authbus_pq_profile.sql",
            "0014_authbus_issuer_floor.sql",
            "0015_authbus_owner_policy.sql",
            "0016_provider_effect_observation_history.sql",
        ):
            with self.subTest(name=name):
                path = self.migrations / name
                original = path.read_bytes()
                path.unlink()
                try:
                    with self.assertRaisesRegex(
                        verify.VerificationError, "evidence migration lineage drift"
                    ):
                        verify.validate_source_specific(self.root)
                finally:
                    path.write_bytes(original)

    def test_extra_or_renamed_migration_is_rejected(self) -> None:
        extra = self.migrations / "0099_unregistered.sql"
        extra.write_text("SELECT 1;\n", encoding="utf-8")
        with self.assertRaisesRegex(
            verify.VerificationError, "evidence migration lineage drift"
        ):
            verify.validate_source_specific(self.root)
        extra.unlink()
        source = self.migrations / "0016_provider_effect_observation_history.sql"
        renamed = self.migrations / "0017_provider_effect_observation_history.sql"
        source.rename(renamed)
        with self.assertRaisesRegex(
            verify.VerificationError, "evidence migration lineage drift"
        ):
            verify.validate_source_specific(self.root)

    def test_reference_models_cannot_restore_production_looking_types(self) -> None:
        for relative, added in (
            (
                "codex-rs/hepta-operations/src/model.rs",
                "\npub struct AuthorityWitness;\n",
            ),
            ("codex-rs/hepta-authbus/src/lib.rs", "\npub struct AuthEnvelope;\n"),
        ):
            with self.subTest(path=relative):
                path = self.root / relative
                before = path.read_bytes()
                path.write_bytes(before + added.encode())
                try:
                    with self.assertRaisesRegex(
                        verify.VerificationError,
                        "production-looking reference boundary was reintroduced",
                    ):
                        verify.validate_source_specific(self.root)
                finally:
                    path.write_bytes(before)

    def test_untrusted_replay_envelope_cannot_supply_revocation(self) -> None:
        self.reject_replacement(
            "codex-rs/hepta-authbus/src/lib.rs",
            "pub struct PreverifiedAuthEnvelope {",
            "pub struct PreverifiedAuthEnvelope {\n    pub revoked: bool,",
            "AuthBus promoted an untrusted or target-only capability",
        )

    def test_bao_current_read_only_slice_rejects_mutation_apis(self) -> None:
        relative = "codex-rs/hepta-bao-adapter/src/https_consumer.rs"
        path = self.root / relative
        original = path.read_bytes()
        for marker in (
            "pub async fn put_",
            "pub async fn renew",
            "pub async fn revoke",
        ):
            with self.subTest(marker=marker):
                path.write_bytes(
                    original + ("\n" + marker + "injected() {}\n").encode()
                )
                try:
                    with self.assertRaisesRegex(
                        verify.VerificationError,
                        "Bao mutation API promoted into current read-only slice",
                    ):
                        verify.validate_source_specific(self.root)
                finally:
                    path.write_bytes(original)

    def test_authbus_root_cannot_expose_quota_mutators(self) -> None:
        path = self.root / "codex-rs/hepta-authbus/src/lib.rs"
        original = path.read_bytes()
        for marker in ("pub fn reserve(", "pub fn settle("):
            with self.subTest(marker=marker):
                path.write_bytes(original + ("\n" + marker + ") {}\n").encode())
                try:
                    with self.assertRaisesRegex(
                        verify.VerificationError,
                        "AuthBus promoted an untrusted or target-only capability",
                    ):
                        verify.validate_source_specific(self.root)
                finally:
                    path.write_bytes(original)

    def test_missing_typed_verifier_cannot_pass(self) -> None:
        (self.root / "codex-rs/hepta-authbus/src/crypto.rs").unlink()
        with self.assertRaises(verify.VerificationError):
            verify.validate_source_specific(self.root)


if __name__ == "__main__":
    unittest.main()
