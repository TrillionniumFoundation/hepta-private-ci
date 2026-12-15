from dataclasses import asdict, replace
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from control_engineering_v2 import (
    EngineeringError,
    EngineeringStore,
    HmacTrustStore,
    WorkEnvelope,
    semantic_digest,
)
from control_engineering_v2.control_plane import DENIED_AUTHORITIES, ZERO_DIGEST
from control_engineering_v2.external_controls import store_snapshot_digest
from control_engineering_v2 import owner_state_checkpoint as state
from control_engineering_v2.signed_audit_checkpoint import (
    AUDIT_CHECKPOINT_ISSUER,
    OWNER_STATE_ANCHOR_ISSUER,
    AuditCheckpointReceipt,
    OwnerStateAnchorReceipt,
    verify_audit_suffix,
    verify_owner_state_anchor,
)


class AuditCheckpointCompositionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "owner.sqlite3"
        self.store = EngineeringStore(self.path)
        self.addCleanup(self.store.close)
        self.now = 1_000_000_000
        self.commit = "a" * 40
        self.tree = "b" * 40
        self.trust = HmacTrustStore(
            {
                (AUDIT_CHECKPOINT_ISSUER, "checkpoint-key"): b"checkpoint-key",
                (OWNER_STATE_ANCHOR_ISSUER, "owner-key"): b"owner-key",
            }
        )

    def envelope(self, name):
        return WorkEnvelope(
            name,
            self.commit,
            self.tree,
            "c" * 64,
            "d" * 64,
            "developer-productivity",
            (f"src/{name}",),
            tuple(sorted(DENIED_AUTHORITIES)),
            1,
            self.now + 10_000,
        )

    def sign(self, value):
        return replace(
            value,
            signature=self.trust.sign(value, value.issuer, value.signing_identity),
        )

    def checkpoint(self):
        head = self.store.audit_anchor()
        return self.sign(
            AuditCheckpointReceipt(
                self.commit,
                self.tree,
                head["sequence"],
                head["eventDigest"],
                AUDIT_CHECKPOINT_ISSUER,
                "checkpoint-key",
                self.now,
                self.now + 10_000,
            )
        )

    def owner_anchor(self, checkpoint, previous=None):
        head = self.store.audit_anchor()
        return self.sign(
            OwnerStateAnchorReceipt(
                self.commit,
                self.tree,
                1 if previous is None else previous.anchor_sequence + 1,
                ZERO_DIGEST if previous is None else semantic_digest(asdict(previous)),
                semantic_digest(asdict(checkpoint)),
                head["sequence"],
                head["eventDigest"],
                store_snapshot_digest(self.store),
                OWNER_STATE_ANCHOR_ISSUER,
                "owner-key",
                self.now + 1,
                self.now + 10_000,
            )
        )

    def verify_owner(self, anchor, checkpoint, trust=None, previous=None):
        return verify_owner_state_anchor(
            self.store,
            anchor,
            checkpoint,
            trust or self.trust,
            expected_source_commit=self.commit,
            expected_source_tree=self.tree,
            previous_anchor=previous,
            now_ns=self.now + 1,
        )

    def test_signed_owner_anchor_keeps_one_snapshot_across_peer_append(self):
        self.store.issue_work_envelope(self.envelope("env-a"), now_ns=self.now)
        checkpoint = self.checkpoint()
        self.store.issue_work_envelope(self.envelope("env-b"), now_ns=self.now + 1)
        anchor = self.owner_anchor(checkpoint)
        with EngineeringStore(self.path) as peer:
            entered = []

            class AppendDuringSignatureVerification:
                def verify(inner, value, issuer, identity, signature):
                    if not entered:
                        entered.append(True)
                        peer.issue_work_envelope(
                            self.envelope("env-c"), now_ns=self.now + 2
                        )
                    return self.trust.verify(value, issuer, identity, signature)

            observed = self.verify_owner(
                anchor, checkpoint, AppendDuringSignatureVerification()
            )
        self.assertEqual(observed, semantic_digest(asdict(anchor)))
        self.assertEqual(self.store.audit_anchor()["sequence"], 3)
        self.assertEqual(entered, [True])

    def test_signed_anchor_chain_preserves_outer_read_transaction(self):
        self.store.issue_work_envelope(self.envelope("env-a"), now_ns=self.now)
        checkpoint = self.checkpoint()
        first = self.owner_anchor(checkpoint)
        self.store.issue_work_envelope(self.envelope("env-b"), now_ns=self.now + 1)
        second = self.owner_anchor(checkpoint, first)
        self.store.connection.execute("BEGIN")
        try:
            observed = self.verify_owner(second, checkpoint, previous=first)
            self.assertEqual(observed, semantic_digest(asdict(second)))
            self.assertTrue(self.store.connection.in_transaction)
        finally:
            self.store.connection.rollback()

    def test_signed_suffix_admission_limits_valid_local_work(self):
        checkpoint = self.checkpoint()
        for name in ("env-a", "env-b"):
            self.store.issue_work_envelope(self.envelope(name), now_ns=self.now)
        args = dict(
            expected_source_commit=self.commit,
            expected_source_tree=self.tree,
            now_ns=self.now,
        )
        with self.assertRaisesRegex(EngineeringError, "audit_checkpoint_suffix_limit"):
            verify_audit_suffix(
                self.store, checkpoint, self.trust, maximum_suffix_rows=1, **args
            )
        observed = verify_audit_suffix(
            self.store, checkpoint, self.trust, maximum_suffix_rows=2, **args
        )
        self.assertEqual(
            (observed.verified_suffix_rows, observed.current_sequence), (2, 2)
        )
        with self.assertRaisesRegex(
            EngineeringError, "audit_suffix_payload_budget_exceeded"
        ):
            verify_audit_suffix(
                self.store, checkpoint, self.trust, maximum_payload_bytes=1, **args
            )

    def test_previous_signed_anchor_must_belong_to_current_owner_history(self):
        self.store.issue_work_envelope(self.envelope("env-a"), now_ns=self.now)
        checkpoint = self.checkpoint()
        with EngineeringStore(
            Path(self.directory.name) / "other-owner.sqlite3"
        ) as other:
            other.issue_work_envelope(self.envelope("other-env"), now_ns=self.now)
            other_head = other.audit_anchor()
            previous = self.sign(
                OwnerStateAnchorReceipt(
                    self.commit,
                    self.tree,
                    1,
                    ZERO_DIGEST,
                    semantic_digest(asdict(checkpoint)),
                    other_head["sequence"],
                    other_head["eventDigest"],
                    store_snapshot_digest(other),
                    OWNER_STATE_ANCHOR_ISSUER,
                    "owner-key",
                    self.now,
                    self.now + 10_000,
                )
            )
        current = self.owner_anchor(checkpoint, previous)
        with self.assertRaisesRegex(
            EngineeringError, "audit_checkpoint_not_in_history"
        ):
            self.verify_owner(current, checkpoint, previous=previous)

    def test_owner_table_checkpoint_stays_consistent_during_peer_append(self):
        self.store.issue_work_envelope(self.envelope("env-a"), now_ns=self.now)
        first = state.create_audit_checkpoint(
            self.store,
            source_commit=self.commit,
            source_tree=self.tree,
            observed_unix_ns=self.now,
        )
        self.store.issue_work_envelope(self.envelope("env-b"), now_ns=self.now + 1)
        expected = state.create_audit_checkpoint(
            self.store,
            source_commit=self.commit,
            source_tree=self.tree,
            observed_unix_ns=self.now + 1,
        )
        read_table = state._table_digest
        entered = []
        with EngineeringStore(self.path) as peer:

            def append_after_tail(store, table):
                if not entered:
                    entered.append(True)
                    peer.issue_work_envelope(
                        self.envelope("env-c"), now_ns=self.now + 2
                    )
                return read_table(store, table)

            with mock.patch.object(
                state, "_table_digest", side_effect=append_after_tail
            ):
                advanced = state.advance_audit_checkpoint(
                    self.store,
                    first,
                    source_commit=self.commit,
                    source_tree=self.tree,
                    observed_unix_ns=self.now + 1,
                )
        self.assertEqual(
            (
                advanced.sequence,
                advanced.event_digest,
                advanced.table_digests,
                advanced.owner_state_digest,
            ),
            (
                expected.sequence,
                expected.event_digest,
                expected.table_digests,
                expected.owner_state_digest,
            ),
        )
        self.assertEqual(advanced.previous_checkpoint_digest, first.checkpoint_digest)
        self.assertEqual(self.store.audit_anchor()["sequence"], 3)

    def test_owner_checkpoint_verification_preserves_caller_transaction(self):
        self.store.issue_work_envelope(self.envelope("env-a"), now_ns=self.now)
        checkpoint = state.create_audit_checkpoint(
            self.store,
            source_commit=self.commit,
            source_tree=self.tree,
            observed_unix_ns=self.now,
        )
        self.store.connection.execute("BEGIN")
        try:
            state.verify_audit_checkpoint(self.store, checkpoint)
            self.assertTrue(self.store.connection.in_transaction)
        finally:
            self.store.connection.rollback()


if __name__ == "__main__":
    unittest.main()
