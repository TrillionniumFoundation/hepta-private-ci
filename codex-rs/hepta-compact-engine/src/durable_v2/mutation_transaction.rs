//! Private, non-durable authorization for one real SQLite write transaction.
//!
//! The deferred unsatisfiable FK rejects COMMIT until exact completion removes
//! this context. Ordinary precommit errors and cancellation rely on the owning
//! sqlx Transaction's rollback, never a statement-only RAISE(ABORT). Once COMMIT
//! starts, its outcome may be uncertain and the original operation must be read.

use super::*;
use crate::durable_v2::durable::verify_publication_fence;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(in crate::durable_v2) enum Phase {
    Reserve,
    Artifact,
    Finalize,
    FinalizeHistorical,
    Revoke,
    Release,
}

impl Phase {
    fn label(self) -> &'static str {
        match self {
            Self::Reserve => "reserve",
            Self::Artifact => "artifact",
            Self::Finalize => "finalize",
            Self::FinalizeHistorical => "finalize-historical",
            Self::Revoke => "revoke",
            Self::Release => "release",
        }
    }
    fn kind(self) -> Kind {
        match self {
            Self::Reserve | Self::Artifact | Self::Finalize | Self::FinalizeHistorical => {
                Kind::Publish
            }
            Self::Revoke => Kind::Revoke,
            Self::Release => Kind::Release,
        }
    }
}

pub(in crate::durable_v2) fn finalization_phase(
    mutation: &MutationAttemptV4,
    fence: &PublicationFenceV2,
) -> Result<Phase, DurableCompactionError> {
    let row = mutation
        .attempt
        .as_ref()
        .ok_or_else(|| corrupt("legacy terminal fact cannot authorize finalization"))?;
    Ok(if row.manifest == fence.manifest_digest {
        Phase::Finalize
    } else {
        Phase::FinalizeHistorical
    })
}

// No Clone and no public constructor. Holding this value does not authorize
// another connection: every business trigger consumes the exact SQLite row.
pub(in crate::durable_v2) struct TransactionAuthorizationV4 {
    attempt: Attempt,
    authority_manifest: Digest32,
    phase: Phase,
    sampled_at: u64,
}

pub(in crate::durable_v2) async fn check_connection(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    let foreign: i64 = sqlx::query_scalar("PRAGMA foreign_keys")
        .fetch_one(&mut *connection)
        .await?;
    let recursive: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
        .fetch_one(&mut *connection)
        .await?;
    let synchronous: i64 = sqlx::query_scalar("PRAGMA synchronous")
        .fetch_one(&mut *connection)
        .await?;
    if foreign != 1 || recursive != 1 || synchronous != 2 {
        return Err(corrupt(
            "mutation write requires FK, recursive triggers and FULL synchronization",
        ));
    }
    let version: Vec<(i64, i64)> =
        sqlx::query_as("SELECT singleton, schema_version FROM compaction_mutation_write_schema_v4")
            .fetch_all(&mut *connection)
            .await?;
    if version != vec![(1, 1)] {
        return Err(corrupt("mutation write protocol is absent or unknown"));
    }
    Ok(())
}

pub(in crate::durable_v2) async fn ensure_empty(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    check_connection(connection).await?;
    let occupied: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM compaction_mutation_commit_barrier_v4)
          OR EXISTS(SELECT 1 FROM compaction_mutation_transaction_v4)
          OR EXISTS(SELECT 1 FROM compaction_mutation_transaction_nonces_v4)
          OR EXISTS(SELECT 1 FROM compaction_mutation_transaction_outbox_v4)",
    )
    .fetch_one(&mut *connection)
    .await?;
    if occupied {
        return Err(corrupt(
            "mutation transaction authorization escaped its phase",
        ));
    }
    Ok(())
}

pub(in crate::durable_v2) async fn issue(
    connection: &mut SqliteConnection,
    mutation: &MutationAttemptV4,
    fence: &PublicationFenceV2,
    phase: Phase,
) -> Result<TransactionAuthorizationV4, DurableCompactionError> {
    ensure_empty(connection).await?;
    attempt::verify(connection, mutation, fence).await?;
    let row = mutation
        .attempt
        .as_ref()
        .ok_or_else(|| conflict("legacy history cannot authorize writes"))?;
    if !mutation.permits_effect_write()
        || row.identity.kind != phase.kind()
        || (phase != Phase::FinalizeHistorical && row.manifest != fence.manifest_digest)
    {
        return Err(conflict(
            "operation state, kind or original manifest cannot authorize this phase",
        ));
    }
    sqlx::query(
        "INSERT INTO compaction_mutation_transaction_v4
         (owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
          root_key_digest, operation_manifest_digest, authority_manifest_digest,
          lease_token_digest, lease_epoch, guard_revision, phase,
          sampled_at_unix_seconds, commit_barrier)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)",
    )
    .bind(&row.identity.owner)
    .bind(&row.identity.operation)
    .bind(row.identity.kind.label())
    .bind(row.identity.target.to_string())
    .bind(row.identity.auxiliary.to_string())
    .bind(row.root.to_string())
    .bind(row.manifest.to_string())
    .bind(fence.manifest_digest.to_string())
    .bind(row.token.to_string())
    .bind(integer(row.epoch)?)
    .bind(integer(row.revision)?)
    .bind(phase.label())
    .bind(integer(fence.now_unix_seconds)?)
    .execute(&mut *connection)
    .await?;
    Ok(TransactionAuthorizationV4 {
        attempt: row.clone(),
        authority_manifest: fence.manifest_digest,
        phase,
        sampled_at: fence.now_unix_seconds,
    })
}

pub(in crate::durable_v2) struct OutboxExpectation<'a> {
    pub(in crate::durable_v2) event_id: Digest32,
    pub(in crate::durable_v2) event_kind: &'static str,
    pub(in crate::durable_v2) publication_digest: Digest32,
    pub(in crate::durable_v2) effect_digest: Digest32,
    pub(in crate::durable_v2) payload: &'a [u8],
    pub(in crate::durable_v2) created_at: u64,
}

impl TransactionAuthorizationV4 {
    pub(in crate::durable_v2) async fn expect_nonce(
        &self,
        connection: &mut SqliteConnection,
        role: &str,
        key_id: &str,
        trust_epoch: u64,
        nonce: Digest32,
    ) -> Result<(), DurableCompactionError> {
        if self.phase != Phase::Reserve || trust_epoch == 0 || nonce.is_zero() {
            return Err(conflict(
                "signed nonce expectation belongs only to its reserve transaction",
            ));
        }
        validate_text_identity("nonce key", key_id)?;
        sqlx::query(
            "INSERT INTO compaction_mutation_transaction_nonces_v4
             (owner_id, role, key_id, trust_epoch, nonce_digest) VALUES (?, ?, ?, ?, ?)",
        )
        .bind(&self.attempt.identity.owner)
        .bind(role)
        .bind(key_id)
        .bind(integer(trust_epoch)?)
        .bind(nonce.to_string())
        .execute(&mut *connection)
        .await?;
        Ok(())
    }

    pub(in crate::durable_v2) async fn expect_outbox(
        &self,
        connection: &mut SqliteConnection,
        expected: OutboxExpectation<'_>,
    ) -> Result<(), DurableCompactionError> {
        let kind = match self.phase {
            Phase::Artifact => "checkpoint-published",
            Phase::Revoke => "checkpoint-revoked",
            _ => {
                return Err(conflict(
                    "this mutation phase cannot create an outbox event",
                ));
            }
        };
        if kind != expected.event_kind
            || expected.event_id.is_zero()
            || expected.publication_digest.is_zero()
            || expected.effect_digest.is_zero()
            || expected.payload.len()
                > super::super::durable::MAX_DURABLE_COMPACTION_OUTBOX_PAYLOAD_BYTES
        {
            return Err(conflict("invalid exact outbox expectation"));
        }
        sqlx::query(
            "INSERT INTO compaction_mutation_transaction_outbox_v4
             (owner_id, event_id, event_kind, publication_digest, effect_digest, payload, created_at_unix_seconds)
             VALUES (?, ?, ?, ?, ?, ?, ?)",
        ).bind(&self.attempt.identity.owner).bind(expected.event_id.to_string()).bind(expected.event_kind)
            .bind(expected.publication_digest.to_string()).bind(expected.effect_digest.to_string())
            .bind(expected.payload).bind(integer(expected.created_at)?)
            .execute(&mut *connection).await?;
        Ok(())
    }

    pub(in crate::durable_v2) async fn finish(
        self,
        connection: &mut SqliteConnection,
        fence: &PublicationFenceV2,
    ) -> Result<(), DurableCompactionError> {
        check_connection(connection).await?;
        let row = &self.attempt;
        if row.root != fence.root_key_digest
            || row.token != fence.lease_token_digest
            || row.epoch != fence.lease_epoch
            || self.authority_manifest != fence.manifest_digest
            || fence.now_unix_seconds < self.sampled_at
        {
            return Err(conflict(
                "transaction authorization lost its original live authority",
            ));
        }
        verify_publication_fence(connection, &row.identity.owner, fence).await?;
        let nonces: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM compaction_mutation_transaction_nonces_v4 WHERE owner_id = ?",
        )
        .bind(&row.identity.owner)
        .fetch_one(&mut *connection)
        .await?;
        let outbox: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM compaction_mutation_transaction_outbox_v4 WHERE owner_id = ?",
        )
        .bind(&row.identity.owner)
        .fetch_one(&mut *connection)
        .await?;
        let expected = match self.phase {
            Phase::Reserve => (4, 0),
            Phase::Artifact | Phase::Revoke => (0, 1),
            Phase::Finalize | Phase::FinalizeHistorical | Phase::Release => (0, 0),
        };
        if (nonces, outbox) != expected {
            return Err(corrupt(
                "transaction authorization lost an exact phase expectation",
            ));
        }
        let current = read_attempt(connection, &row.identity).await?;
        let mut expected_journal = row.clone();
        if matches!(
            self.phase,
            Phase::Finalize | Phase::FinalizeHistorical | Phase::Revoke | Phase::Release
        ) {
            expected_journal.state = State::Committed(fence.now_unix_seconds);
            expected_journal.revision = expected_journal
                .revision
                .checked_add(1)
                .ok_or_else(|| conflict("transaction completion revision exhausted"))?;
        }
        if current != expected_journal {
            return Err(conflict(
                "transaction completion lacks its exact journal transition",
            ));
        }
        let missing_nonce: bool = sqlx::query_scalar(
            "SELECT EXISTS(
               SELECT 1 FROM compaction_mutation_transaction_nonces_v4 AS expected
               JOIN compaction_mutation_transaction_v4 AS context ON context.owner_id = expected.owner_id
               WHERE expected.owner_id = ? AND NOT EXISTS(
                 SELECT 1 FROM compaction_nonce_reservations_v2 AS actual
                 WHERE actual.owner_id = expected.owner_id AND actual.role = expected.role
                   AND actual.key_id = expected.key_id AND actual.trust_epoch = expected.trust_epoch
                   AND actual.nonce_digest = expected.nonce_digest
                   AND actual.request_digest = context.auxiliary_digest
                   AND actual.idempotency_key = context.operation_id))",
        ).bind(&row.identity.owner).fetch_one(&mut *connection).await?;
        let missing_outbox: bool = sqlx::query_scalar(
            "SELECT EXISTS(
               SELECT 1 FROM compaction_mutation_transaction_outbox_v4 AS expected
               WHERE expected.owner_id = ? AND NOT EXISTS(
                 SELECT 1 FROM compaction_outbox AS actual
                 WHERE actual.owner_id = expected.owner_id AND actual.event_id = expected.event_id
                   AND actual.event_kind = expected.event_kind
                   AND actual.publication_digest = expected.publication_digest
                   AND actual.payload = expected.payload
                   AND actual.created_at_unix_seconds = expected.created_at_unix_seconds))",
        )
        .bind(&row.identity.owner)
        .fetch_one(&mut *connection)
        .await?;
        let phase_complete: bool = sqlx::query_scalar(
            "SELECT CASE context.phase
               WHEN 'reserve' THEN EXISTS(
                 SELECT 1 FROM compaction_publication_admissions_v2 AS admission
                 WHERE admission.owner_id = context.owner_id AND admission.idempotency_key = context.operation_id
                   AND admission.checkpoint_digest = context.target_digest
                   AND admission.request_digest = context.auxiliary_digest
                   AND admission.root_key_digest = context.root_key_digest
                   AND admission.manifest_digest = context.operation_manifest_digest
                   AND admission.state = 'reserved' AND admission.publication_digest IS NULL
                   AND admission.committed_at_unix_seconds IS NULL AND admission.released_at_unix_seconds IS NULL)
               WHEN 'artifact' THEN EXISTS(
                 SELECT 1 FROM compaction_checkpoints AS checkpoint
                 JOIN compaction_mutation_transaction_outbox_v4 AS expected
                   ON expected.owner_id = checkpoint.owner_id
                  AND expected.publication_digest = checkpoint.publication_digest
                  AND expected.effect_digest = checkpoint.publication_digest
                 WHERE checkpoint.owner_id = context.owner_id
                   AND checkpoint.checkpoint_digest = context.target_digest)
               WHEN 'revoke' THEN EXISTS(
                 SELECT 1 FROM compaction_checkpoint_revocations AS revocation
                 JOIN compaction_mutation_transaction_outbox_v4 AS expected
                   ON expected.owner_id = revocation.owner_id
                  AND expected.effect_digest = revocation.revocation_digest
                  AND expected.created_at_unix_seconds = revocation.revoked_at_unix_seconds
                 WHERE revocation.owner_id = context.owner_id
                   AND revocation.checkpoint_digest = context.target_digest
                   AND revocation.reason_digest = context.auxiliary_digest)
               WHEN 'release' THEN EXISTS(
                 SELECT 1 FROM compaction_publication_admissions_v2 AS admission
                 WHERE admission.owner_id = context.owner_id
                   AND admission.checkpoint_digest = context.target_digest
                   AND admission.state = 'committed'
                   AND admission.released_at_unix_seconds = ?)
               ELSE EXISTS(
                 SELECT 1 FROM compaction_publication_admissions_v2 AS admission
                 JOIN compaction_checkpoints AS checkpoint
                   ON checkpoint.owner_id = admission.owner_id
                  AND checkpoint.checkpoint_digest = admission.checkpoint_digest
                  AND checkpoint.publication_digest = admission.publication_digest
                 WHERE context.phase IN ('finalize', 'finalize-historical')
                   AND admission.owner_id = context.owner_id
                   AND admission.idempotency_key = context.operation_id
                   AND admission.checkpoint_digest = context.target_digest
                   AND admission.request_digest = context.auxiliary_digest
                   AND admission.root_key_digest = context.root_key_digest
                   AND admission.manifest_digest = context.operation_manifest_digest
                   AND admission.state = 'committed'
                   AND admission.committed_at_unix_seconds = ?)
             END FROM compaction_mutation_transaction_v4 AS context WHERE context.owner_id = ?",
        ).bind(integer(fence.now_unix_seconds)?).bind(integer(fence.now_unix_seconds)?)
            .bind(&row.identity.owner).fetch_one(&mut *connection).await?;
        if missing_nonce || missing_outbox || !phase_complete {
            return Err(corrupt(
                "transaction authorization cannot finish before its exact business effects",
            ));
        }
        let removed = sqlx::query(
            "DELETE FROM compaction_mutation_transaction_v4
             WHERE owner_id = ? AND operation_id = ? AND operation_kind = ?
               AND target_digest = ? AND auxiliary_digest = ? AND root_key_digest = ?
               AND operation_manifest_digest = ? AND authority_manifest_digest = ?
               AND lease_token_digest = ? AND lease_epoch = ? AND guard_revision = ?
               AND phase = ? AND sampled_at_unix_seconds = ? AND commit_barrier = 0",
        )
        .bind(&row.identity.owner)
        .bind(&row.identity.operation)
        .bind(row.identity.kind.label())
        .bind(row.identity.target.to_string())
        .bind(row.identity.auxiliary.to_string())
        .bind(row.root.to_string())
        .bind(row.manifest.to_string())
        .bind(self.authority_manifest.to_string())
        .bind(row.token.to_string())
        .bind(integer(row.epoch)?)
        .bind(integer(row.revision)?)
        .bind(self.phase.label())
        .bind(integer(self.sampled_at)?)
        .execute(&mut *connection)
        .await?
        .rows_affected();
        if removed != 1 {
            return Err(conflict(
                "transaction context completion lost its complete identity",
            ));
        }
        ensure_empty(connection).await
    }
}
