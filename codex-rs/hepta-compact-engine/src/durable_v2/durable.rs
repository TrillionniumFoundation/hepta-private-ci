//! Durable, crash-atomic ownership for qualified compaction artifacts.
//!
//! The pure kernel remains deterministic and authority-free. This module owns
//! publication metadata, immutable artifact images, the active checkpoint CAS,
//! a local outbox, trust-enrollment history and restart verification. It never
//! rewrites source memory facts.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use sha2::Digest;
use sha2::Sha256;
use sqlx::Row;
use sqlx::SqliteConnection;
use sqlx::SqlitePool;

use crate::durable_v2::CompactionTrustRoleV1;
use crate::durable_v2::QualifiedCompactionCandidateV2;
use crate::durable_v2::TrustEnrollmentV1;
use crate::durable_v2::TrustedCompactionProofV1;
use crate::durable_v2::mutation_journal;
use crate::durable_v2::mutation_journal::EffectStateV4;
use crate::durable_v2::mutation_journal::MutationAttemptV4;
use crate::durable_v2::mutation_journal::OperationIdentityV4;
use crate::durable_v2::mutation_journal::PublicationIdentityV4;
use crate::durable_v2::mutation_journal::transaction as mutation_transaction;

#[path = "claim_recovery.rs"]
mod claim_recovery;
pub(in crate::durable_v2) use claim_recovery::ClaimOperationClockV3;
pub use claim_recovery::CompactionClaimReconciliationSummaryV1;
pub use claim_recovery::CompactionOutboxClaimRequestV3;
pub use claim_recovery::DurableCompactionOutboxClaimV2;

#[path = "mutation_clock.rs"]
mod mutation_clock;
pub(super) use mutation_clock::verify_mutation_fence_with_clock;

pub const DURABLE_COMPACTION_SCHEMA_VERSION: u32 = 1;
pub const MEMORY_CHECKPOINT_COORDINATOR_CALLER: &str = "memory.checkpoint-coordinator.v1";
pub const MAX_DURABLE_COMPACTION_ARTIFACT_BYTES: usize = 64 * 1024 * 1024;
pub const MAX_DURABLE_COMPACTION_OUTBOX_PAYLOAD_BYTES: usize = 1024 * 1024;
const PUBLICATION_DOMAIN: &[u8] = b"hepta.compaction.durable-publication.v1\0";
const SOURCE_RETENTION_DOMAIN: &[u8] = b"hepta.compaction.source-retention-fence.v1\0";
const OUTBOX_DOMAIN: &[u8] = b"hepta.compaction.outbox.v1\0";
const REVOCATION_DOMAIN: &[u8] = b"hepta.compaction.checkpoint-revocation.v1\0";

#[derive(Debug, thiserror::Error)]
pub enum DurableCompactionError {
    #[error("invalid durable compaction input: {0}")]
    Invalid(String),
    #[error("durable compaction CAS conflict: {0}")]
    Conflict(String),
    #[error("durable compaction store is corrupt: {0}")]
    Corrupt(String),
    #[error("durable compaction capacity exceeded: {0}")]
    Capacity(String),
    #[error("the compaction authority clock is unavailable")]
    ClockUnavailable,
    #[error("the compaction authority clock moved backwards")]
    ClockRollback,
    #[error(transparent)]
    Sql(#[from] sqlx::Error),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactionArtifactImagesV1 {
    pub candidate_image: Vec<u8>,
    pub evaluation_image: Vec<u8>,
    pub proof_image: Vec<u8>,
    pub checkpoint_image: Vec<u8>,
}

impl CompactionArtifactImagesV1 {
    pub fn validate(&self) -> Result<(), DurableCompactionError> {
        for (name, bytes) in [
            ("candidate", self.candidate_image.as_slice()),
            ("evaluation", self.evaluation_image.as_slice()),
            ("proof", self.proof_image.as_slice()),
            ("checkpoint", self.checkpoint_image.as_slice()),
        ] {
            if bytes.is_empty() || bytes.len() > MAX_DURABLE_COMPACTION_ARTIFACT_BYTES {
                return Err(invalid(format!(
                    "{name} image must contain 1..={MAX_DURABLE_COMPACTION_ARTIFACT_BYTES} bytes"
                )));
            }
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableCompactionTrustSetV1 {
    pub selector: TrustEnrollmentV1,
    pub generator: TrustEnrollmentV1,
    pub tokenizer: TrustEnrollmentV1,
    pub evaluator: TrustEnrollmentV1,
    pub evaluator_subject_id: StableId,
}

impl DurableCompactionTrustSetV1 {
    pub fn validate_historical_at(&self, accepted_at: u64) -> Result<(), DurableCompactionError> {
        for (expected, enrollment) in [
            (CompactionTrustRoleV1::RetentionSelector, &self.selector),
            (CompactionTrustRoleV1::SemanticGenerator, &self.generator),
            (CompactionTrustRoleV1::Tokenizer, &self.tokenizer),
            (CompactionTrustRoleV1::Evaluator, &self.evaluator),
        ] {
            if enrollment.role != expected {
                return Err(invalid("trust set contains a role mismatch"));
            }
            enrollment
                .validate_historical_at(accepted_at)
                .map_err(|error| invalid(format!("trust enrollment rejected: {error}")))?;
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableCompactionBundleV1 {
    owner_id: String,
    idempotency_key: String,
    scope_id: String,
    purpose_id: String,
    generation: u64,
    predecessor_checkpoint_digest: Option<Digest32>,
    source_snapshot_digest: Digest32,
    source_memory_snapshot_digest: Digest32,
    source_retention_fence_digest: Digest32,
    retain_source_until_unix_seconds: u64,
    policy_digest: Digest32,
    candidate_digest: Digest32,
    payload_digest: Digest32,
    payload: Vec<u8>,
    payload_tokens: u64,
    evaluation_digest: Digest32,
    proof_digest: Digest32,
    checkpoint_digest: Digest32,
    selection_receipt_digest: Digest32,
    generation_receipt_digest: Digest32,
    trusted_proof: TrustedCompactionProofV1,
    trust: DurableCompactionTrustSetV1,
    images: CompactionArtifactImagesV1,
    publication_digest: Digest32,
    accepted_at_unix_seconds: u64,
}

impl DurableCompactionBundleV1 {
    pub(super) fn publication_digest(&self) -> Digest32 {
        self.publication_digest
    }

    #[allow(clippy::too_many_arguments)]
    pub fn from_verified(
        owner_id: impl Into<String>,
        idempotency_key: impl Into<String>,
        candidate: &QualifiedCompactionCandidateV2,
        trusted_proof: TrustedCompactionProofV1,
        selection_receipt_digest: Digest32,
        generation_receipt_digest: Digest32,
        trust: DurableCompactionTrustSetV1,
        images: CompactionArtifactImagesV1,
        retain_source_until_unix_seconds: u64,
    ) -> Result<Self, DurableCompactionError> {
        candidate
            .validate()
            .map_err(|error| invalid(format!("candidate rejected: {error}")))?;
        trusted_proof
            .proof
            .validate()
            .map_err(|error| invalid(format!("proof rejected: {error}")))?;
        trusted_proof
            .witness
            .verify_proof(&trusted_proof.proof)
            .map_err(|error| invalid(format!("proof witness rejected: {error}")))?;
        images.validate()?;

        let owner_id = owner_id.into();
        let idempotency_key = idempotency_key.into();
        validate_text_identity("owner id", &owner_id)?;
        validate_text_identity("idempotency key", &idempotency_key)?;
        ensure_digest(selection_receipt_digest, "selection receipt")?;
        ensure_digest(generation_receipt_digest, "generation receipt")?;
        if retain_source_until_unix_seconds < trusted_proof.accepted_at_unix_seconds {
            return Err(invalid(
                "source retention deadline precedes publication acceptance",
            ));
        }
        trust.validate_historical_at(trusted_proof.accepted_at_unix_seconds)?;
        if trusted_proof.evaluator_key_id != trust.evaluator.key_id
            || trusted_proof.evaluator_trust_epoch != trust.evaluator.trust_epoch
            || trusted_proof.proof.evaluator_id != trust.evaluator_subject_id
            || trusted_proof.witness.evaluator_verifying_key != trust.evaluator.verifying_key
            || trusted_proof.proof.evaluator_implementation_digest
                != trust.evaluator.implementation_digest
            || trusted_proof.proof.attestation_digest != trust.evaluator.attestation_digest
            || trusted_proof.proof.tokenizer_key_digest != trust.tokenizer.key_digest()
        {
            return Err(invalid("proof trust binding does not match the trust set"));
        }

        let checkpoint = candidate.checkpoint();
        if trusted_proof.proof.candidate_digest != candidate.candidate_digest()
            || trusted_proof.proof.checkpoint_digest != checkpoint.checkpoint_digest
        {
            return Err(invalid("proof does not bind the candidate checkpoint"));
        }
        let payload = candidate.semantic_payload().payload.clone();
        if payload.is_empty()
            || payload.len() > MAX_DURABLE_COMPACTION_ARTIFACT_BYTES
            || Digest32::of_bytes(&payload) != checkpoint.payload_digest
        {
            return Err(invalid(
                "semantic payload bytes fail digest or size validation",
            ));
        }

        let scope_id = checkpoint.source_snapshot.vector.scope_id.to_string();
        let purpose_id = checkpoint.source_snapshot.vector.purpose_id.to_string();
        let generation = checkpoint.generation.get();
        let source_snapshot_digest = checkpoint.source_snapshot.vector_digest;
        let source_memory_snapshot_digest = checkpoint.source_memory_snapshot_digest;
        let policy_digest = candidate.policy().digest();
        let candidate_digest = candidate.candidate_digest();
        let payload_digest = checkpoint.payload_digest;
        let evaluation_digest = trusted_proof.evaluation_receipt_digest;
        let proof_digest = trusted_proof.proof.proof_digest;
        let checkpoint_digest = checkpoint.checkpoint_digest;
        let predecessor_checkpoint_digest = checkpoint.predecessor_digest;
        let accepted_at_unix_seconds = trusted_proof.accepted_at_unix_seconds;
        let source_retention_fence_digest = source_retention_fence_digest(
            &owner_id,
            &scope_id,
            &purpose_id,
            source_snapshot_digest,
            source_memory_snapshot_digest,
            generation,
            retain_source_until_unix_seconds,
        );
        let publication_digest = publication_digest(
            &owner_id,
            &idempotency_key,
            &scope_id,
            &purpose_id,
            generation,
            predecessor_checkpoint_digest,
            source_snapshot_digest,
            source_memory_snapshot_digest,
            source_retention_fence_digest,
            policy_digest,
            candidate_digest,
            payload_digest,
            evaluation_digest,
            proof_digest,
            checkpoint_digest,
            selection_receipt_digest,
            generation_receipt_digest,
            &trust,
            &images,
            accepted_at_unix_seconds,
        );

        Ok(Self {
            owner_id,
            idempotency_key,
            scope_id,
            purpose_id,
            generation,
            predecessor_checkpoint_digest,
            source_snapshot_digest,
            source_memory_snapshot_digest,
            source_retention_fence_digest,
            retain_source_until_unix_seconds,
            policy_digest,
            candidate_digest,
            payload_digest,
            payload_tokens: candidate.semantic_payload().token_count,
            payload,
            evaluation_digest,
            proof_digest,
            checkpoint_digest,
            selection_receipt_digest,
            generation_receipt_digest,
            trusted_proof,
            trust,
            images,
            publication_digest,
            accepted_at_unix_seconds,
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DurableCompactionDisposition {
    Inserted,
    Unchanged,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableCompactionPublicationReceiptV1 {
    pub schema_version: u32,
    pub caller: String,
    pub owner_id: String,
    pub idempotency_key: String,
    pub scope_id: String,
    pub purpose_id: String,
    pub generation: u64,
    pub checkpoint_digest: Digest32,
    pub publication_digest: Digest32,
    pub outbox_event_id: Digest32,
    pub disposition: DurableCompactionDisposition,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableCompactionSelectionV1 {
    pub owner_id: String,
    pub scope_id: String,
    pub purpose_id: String,
    pub generation: u64,
    pub checkpoint_digest: Digest32,
    pub predecessor_checkpoint_digest: Option<Digest32>,
    pub source_snapshot_digest: Digest32,
    pub source_memory_snapshot_digest: Digest32,
    pub candidate_digest: Digest32,
    pub payload_digest: Digest32,
    pub proof_digest: Digest32,
    pub publication_digest: Digest32,
    pub payload: Vec<u8>,
    pub proof_image: Vec<u8>,
    pub checkpoint_image: Vec<u8>,
    pub fell_back_from_revoked_head: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableCompactionOutboxEventV1 {
    pub event_id: Digest32,
    pub publication_digest: Digest32,
    pub event_kind: String,
    pub payload: Vec<u8>,
    pub attempt_count: u32,
    pub claim_token: String,
}

#[derive(Clone)]
pub struct DurableCompactionStoreV1 {
    owner_id: String,
    pool: SqlitePool,
}

#[derive(Clone, Copy)]
pub(super) struct PublicationFenceV2 {
    pub root_key_digest: Digest32,
    pub manifest_digest: Digest32,
    pub lease_token_digest: Digest32,
    pub lease_epoch: u64,
    /// Minimum expiry accepted when this coordinator was opened.
    pub minimum_expiry_unix_seconds: u64,
    pub now_unix_seconds: u64,
}

pub(super) async fn verify_publication_fence(
    connection: &mut SqliteConnection,
    owner_id: &str,
    fence: &PublicationFenceV2,
) -> Result<(), DurableCompactionError> {
    let authorized: bool = sqlx::query_scalar(
        "SELECT EXISTS(
            SELECT 1 FROM compaction_owner_fence_v2 AS f
            JOIN active_compaction_manifest_v2 AS a ON a.owner_id = f.owner_id
            JOIN compaction_manifest_log_v2 AS m
              ON m.owner_id = a.owner_id AND m.manifest_digest = a.manifest_digest
             AND m.root_key_digest = f.root_key_digest
            WHERE f.owner_id = ? AND f.root_key_digest = ? AND a.manifest_digest = ?
              AND f.lease_token_digest = ? AND f.lease_epoch = ?
              AND f.lease_expires_at_unix_seconds >= ?
              AND f.lease_expires_at_unix_seconds > ?
         )",
    )
    .bind(owner_id)
    .bind(fence.root_key_digest.to_string())
    .bind(fence.manifest_digest.to_string())
    .bind(fence.lease_token_digest.to_string())
    .bind(to_i64(fence.lease_epoch, "lease epoch")?)
    .bind(to_i64(
        fence.minimum_expiry_unix_seconds,
        "minimum lease expiry",
    )?)
    .bind(to_i64(fence.now_unix_seconds, "publication time")?)
    .fetch_one(&mut *connection)
    .await?;
    if !authorized {
        return Err(conflict(
            "durable operation lost its owner lease or active manifest",
        ));
    }
    Ok(())
}

impl DurableCompactionStoreV1 {
    #[cfg(test)]
    pub(super) fn replace_mutation_test_pool(&mut self, pool: SqlitePool) {
        self.pool = pool;
    }

    pub async fn open(
        database_url: &str,
        owner_id: impl Into<String>,
    ) -> Result<Self, DurableCompactionError> {
        let owner_id = owner_id.into();
        validate_text_identity("owner id", &owner_id)?;
        let pool = codex_state::SqliteConfig::open_durable_evidence_url(database_url).await?;
        let mut schema = pool.begin_with("BEGIN IMMEDIATE").await?;
        sqlx::raw_sql(include_str!("compaction_schema.sql"))
            .execute(&mut *schema)
            .await?;
        claim_recovery::migrate(&mut schema).await?;
        schema.commit().await?;
        let store = Self { owner_id, pool };
        store.verify_integrity().await?;
        Ok(store)
    }

    #[must_use]
    pub fn owner_id(&self) -> &str {
        &self.owner_id
    }

    pub async fn publish(
        &self,
        bundle: &DurableCompactionBundleV1,
        fence: PublicationFenceV2,
        identity: &PublicationIdentityV4,
        mutation: &MutationAttemptV4,
    ) -> Result<DurableCompactionPublicationReceiptV1, DurableCompactionError> {
        if bundle.owner_id != self.owner_id {
            return Err(invalid("publication owner does not match the opened store"));
        }
        let mut transaction = self.pool.begin_with("BEGIN IMMEDIATE").await?;
        verify_publication_fence(&mut transaction, &self.owner_id, &fence).await?;
        let receipt = self
            .publish_tx(&mut transaction, bundle, identity, mutation, &fence)
            .await?;
        transaction.commit().await?;
        Ok(receipt)
    }

    /// Explicit-clock publication preserves the original durable bundle and
    /// typed upper-layer validation while sampling after the actual write lock.
    pub(super) async fn publish_with_clock<E, F>(
        &self,
        bundle: &DurableCompactionBundleV1,
        fence: PublicationFenceV2,
        identity: &PublicationIdentityV4,
        mutation: &MutationAttemptV4,
        clock: &mut ClaimOperationClockV3<'_>,
        mut validate_current: F,
    ) -> Result<DurableCompactionPublicationReceiptV1, E>
    where
        E: From<DurableCompactionError>,
        F: FnMut(u64) -> Result<(), E>,
    {
        if bundle.owner_id != self.owner_id {
            return Err(invalid("publication owner does not match the opened store").into());
        }
        let mut transaction = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(DurableCompactionError::from)?;
        let temporal =
            verify_mutation_fence_with_clock(&mut transaction, &self.owner_id, &fence, clock)
                .await?;
        let now = temporal.sample_seconds(clock)?;
        validate_current(now)?;
        let fence = PublicationFenceV2 {
            now_unix_seconds: now,
            ..fence
        };
        let receipt = self
            .publish_tx(&mut transaction, bundle, identity, mutation, &fence)
            .await?;
        validate_current(temporal.sample_seconds(clock)?)?;
        transaction
            .commit()
            .await
            .map_err(DurableCompactionError::from)?;
        // A failure here can follow a durable commit. The original-key query
        // resolves the result; this is not permission for blind replay.
        validate_current(temporal.sample_seconds(clock)?)?;
        Ok(receipt)
    }

    async fn publish_tx(
        &self,
        connection: &mut SqliteConnection,
        bundle: &DurableCompactionBundleV1,
        identity: &PublicationIdentityV4,
        mutation: &MutationAttemptV4,
        fence: &PublicationFenceV2,
    ) -> Result<DurableCompactionPublicationReceiptV1, DurableCompactionError> {
        identity.verify(connection, mutation, fence).await?;
        if let Some(row) = sqlx::query(
            "SELECT candidate_digest FROM compaction_candidates
             WHERE owner_id = ? AND idempotency_key = ?",
        )
        .bind(&self.owner_id)
        .bind(&bundle.idempotency_key)
        .fetch_optional(&mut *connection)
        .await?
        {
            let existing: String = row.try_get("candidate_digest")?;
            if existing != bundle.candidate_digest.to_string() {
                return Err(conflict(
                    "idempotency key was reused with different semantics",
                ));
            }
            let row = sqlx::query(
                "SELECT publication_digest FROM compaction_checkpoints
                 WHERE owner_id = ? AND checkpoint_digest = ?",
            )
            .bind(&self.owner_id)
            .bind(bundle.checkpoint_digest.to_string())
            .fetch_one(&mut *connection)
            .await?;
            let publication: String = row.try_get("publication_digest")?;
            if publication != bundle.publication_digest.to_string() {
                return Err(corrupt("idempotent checkpoint publication digest drift"));
            }
            return Ok(bundle.receipt(DurableCompactionDisposition::Unchanged));
        }

        if !mutation.permits_effect_write() {
            return Err(corrupt("terminal mutation has no existing exact artifact"));
        }
        let payload = outbox_payload(bundle);
        let authorization = mutation_transaction::issue(
            connection,
            mutation,
            fence,
            mutation_transaction::Phase::Artifact,
        )
        .await?;
        authorization
            .expect_outbox(
                connection,
                mutation_transaction::OutboxExpectation {
                    event_id: outbox_event_id(bundle.publication_digest, "checkpoint-published"),
                    event_kind: "checkpoint-published",
                    publication_digest: bundle.publication_digest,
                    effect_digest: bundle.publication_digest,
                    payload: &payload,
                    created_at: bundle.accepted_at_unix_seconds,
                },
            )
            .await?;
        for enrollment in [
            &bundle.trust.selector,
            &bundle.trust.generator,
            &bundle.trust.tokenizer,
            &bundle.trust.evaluator,
        ] {
            persist_trust_enrollment(
                connection,
                &self.owner_id,
                enrollment,
                bundle.accepted_at_unix_seconds,
            )
            .await?;
        }

        insert_payload(connection, bundle).await?;
        insert_candidate(connection, bundle).await?;
        insert_evaluation(connection, bundle).await?;
        insert_proof(connection, bundle).await?;
        insert_checkpoint(connection, bundle).await?;
        advance_active_checkpoint(connection, bundle).await?;
        insert_outbox(connection, bundle, "checkpoint-published", payload).await?;
        authorization.finish(connection, fence).await?;
        Ok(bundle.receipt(DurableCompactionDisposition::Inserted))
    }

    pub async fn select_current(
        &self,
        scope_id: &str,
        purpose_id: &str,
    ) -> Result<Option<DurableCompactionSelectionV1>, DurableCompactionError> {
        let mut connection = self.pool.acquire().await?;
        self.select_current_tx(&mut connection, scope_id, purpose_id)
            .await
    }

    pub(super) async fn select_current_tx(
        &self,
        connection: &mut SqliteConnection,
        scope_id: &str,
        purpose_id: &str,
    ) -> Result<Option<DurableCompactionSelectionV1>, DurableCompactionError> {
        validate_text_identity("scope id", scope_id)?;
        validate_text_identity("purpose id", purpose_id)?;
        let active = sqlx::query(
            "SELECT generation, checkpoint_digest FROM active_compaction_checkpoint
             WHERE owner_id = ? AND scope_id = ? AND purpose_id = ?",
        )
        .bind(&self.owner_id)
        .bind(scope_id)
        .bind(purpose_id)
        .fetch_optional(&mut *connection)
        .await?;
        let Some(active) = active else {
            return Ok(None);
        };
        let active_generation: i64 = active.try_get("generation")?;
        let active_digest: String = active.try_get("checkpoint_digest")?;
        let row = sqlx::query(
            "SELECT c.generation, c.checkpoint_digest, c.predecessor_checkpoint_digest,
                    c.source_snapshot_digest, c.source_memory_snapshot_digest,
                    c.candidate_digest, c.payload_digest, c.proof_digest,
                    c.publication_digest, c.checkpoint_image, c.checkpoint_image_digest,
                    p.payload_bytes, p.payload_bytes_digest,
                    r.proof_image, r.proof_image_digest
             FROM compaction_checkpoints c
             JOIN compaction_payloads p
               ON p.owner_id = c.owner_id AND p.payload_digest = c.payload_digest
             JOIN compaction_proofs r
               ON r.owner_id = c.owner_id AND r.proof_digest = c.proof_digest
             LEFT JOIN compaction_checkpoint_revocations v
               ON v.owner_id = c.owner_id AND v.checkpoint_digest = c.checkpoint_digest
             WHERE c.owner_id = ? AND c.scope_id = ? AND c.purpose_id = ?
               AND c.generation <= ? AND v.checkpoint_digest IS NULL
             ORDER BY c.generation DESC LIMIT 1",
        )
        .bind(&self.owner_id)
        .bind(scope_id)
        .bind(purpose_id)
        .bind(active_generation)
        .fetch_optional(&mut *connection)
        .await?;
        let Some(row) = row else {
            return Ok(None);
        };
        decode_selection(row, &self.owner_id, scope_id, purpose_id, &active_digest)
    }

    // Historical operation lookup: the exact immutable candidate/checkpoint
    // relation is selected in the caller's already-fenced transaction. This
    // does not select the current usable head or return authority to a caller.
    pub(super) async fn select_operation_artifact_tx(
        &self,
        connection: &mut SqliteConnection,
        idempotency_key: &str,
        checkpoint_digest: Digest32,
    ) -> Result<Option<DurableCompactionSelectionV1>, DurableCompactionError> {
        validate_text_identity("idempotency key", idempotency_key)?;
        ensure_digest(checkpoint_digest, "checkpoint")?;
        let checkpoint_text = checkpoint_digest.to_string();
        let row = sqlx::query(
            "SELECT c.scope_id, c.purpose_id, c.generation, c.checkpoint_digest,
                    c.predecessor_checkpoint_digest, c.source_snapshot_digest,
                    c.source_memory_snapshot_digest, c.candidate_digest,
                    c.payload_digest, c.proof_digest, c.publication_digest,
                    c.checkpoint_image, c.checkpoint_image_digest,
                    p.payload_bytes, p.payload_bytes_digest,
                    r.proof_image, r.proof_image_digest
             FROM compaction_candidates AS q
             JOIN compaction_checkpoints AS c
               ON c.owner_id = q.owner_id AND c.candidate_digest = q.candidate_digest
              AND c.scope_id = q.scope_id AND c.purpose_id = q.purpose_id
              AND c.generation = q.generation
             JOIN compaction_payloads AS p
               ON p.owner_id = c.owner_id AND p.payload_digest = c.payload_digest
             JOIN compaction_proofs AS r
               ON r.owner_id = c.owner_id AND r.proof_digest = c.proof_digest
              AND r.candidate_digest = q.candidate_digest
             WHERE q.owner_id = ? AND q.idempotency_key = ?
               AND c.checkpoint_digest = ?",
        )
        .bind(&self.owner_id)
        .bind(idempotency_key)
        .bind(&checkpoint_text)
        .fetch_optional(&mut *connection)
        .await?;
        let Some(row) = row else {
            return Ok(None);
        };
        let scope_id: String = row.try_get("scope_id")?;
        let purpose_id: String = row.try_get("purpose_id")?;
        decode_selection(
            row,
            &self.owner_id,
            &scope_id,
            &purpose_id,
            &checkpoint_text,
        )
    }

    pub async fn revoke_checkpoint(
        &self,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
        fence: &PublicationFenceV2,
    ) -> Result<Digest32, DurableCompactionError> {
        ensure_digest(checkpoint_digest, "checkpoint")?;
        ensure_digest(reason_digest, "revocation reason")?;
        let revocation_digest = digest_parts(
            REVOCATION_DOMAIN,
            &[
                self.owner_id.as_bytes(),
                checkpoint_digest.to_string().as_bytes(),
                reason_digest.to_string().as_bytes(),
                &revoked_at_unix_seconds.to_be_bytes(),
            ],
        );
        let mut connection = self.pool.begin_with("BEGIN IMMEDIATE").await?;
        verify_publication_fence(&mut connection, &self.owner_id, fence).await?;
        let value = self
            .revoke_checkpoint_tx(
                &mut connection,
                checkpoint_digest,
                reason_digest,
                revoked_at_unix_seconds,
                revocation_digest,
                fence,
            )
            .await?;
        connection.commit().await?;
        Ok(value)
    }

    pub(super) async fn revoke_checkpoint_with_clock<E, F>(
        &self,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
        fence: &PublicationFenceV2,
        clock: &mut ClaimOperationClockV3<'_>,
        mut validate_current: F,
    ) -> Result<Digest32, E>
    where
        E: From<DurableCompactionError>,
        F: FnMut(u64) -> Result<(), E>,
    {
        ensure_digest(checkpoint_digest, "checkpoint")?;
        ensure_digest(reason_digest, "revocation reason")?;
        let revocation_digest = digest_parts(
            REVOCATION_DOMAIN,
            &[
                self.owner_id.as_bytes(),
                checkpoint_digest.to_string().as_bytes(),
                reason_digest.to_string().as_bytes(),
                &revoked_at_unix_seconds.to_be_bytes(),
            ],
        );
        let mut connection = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(DurableCompactionError::from)?;
        let temporal =
            verify_mutation_fence_with_clock(&mut connection, &self.owner_id, fence, clock).await?;
        let now = temporal.sample_seconds(clock)?;
        validate_current(now)?;
        let current_fence = PublicationFenceV2 {
            now_unix_seconds: now,
            ..*fence
        };
        let fence = &current_fence;
        let value = self
            .revoke_checkpoint_tx(
                &mut connection,
                checkpoint_digest,
                reason_digest,
                revoked_at_unix_seconds,
                revocation_digest,
                fence,
            )
            .await?;
        validate_current(temporal.sample_seconds(clock)?)?;
        connection
            .commit()
            .await
            .map_err(DurableCompactionError::from)?;
        validate_current(temporal.sample_seconds(clock)?)?;
        Ok(value)
    }

    async fn revoke_checkpoint_tx(
        &self,
        connection: &mut SqliteConnection,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
        revocation_digest: Digest32,
        fence: &PublicationFenceV2,
    ) -> Result<Digest32, DurableCompactionError> {
        let result = async {
            let existing = sqlx::query(
                "SELECT revocation_digest, reason_digest, revoked_at_unix_seconds
                 FROM compaction_checkpoint_revocations
                 WHERE owner_id = ? AND checkpoint_digest = ?",
            )
            .bind(&self.owner_id)
            .bind(checkpoint_digest.to_string())
            .fetch_optional(&mut *connection)
            .await?;
            if let Some(row) = &existing {
                let stored_digest: String = row.try_get("revocation_digest")?;
                let stored_reason: String = row.try_get("reason_digest")?;
                let stored_at: i64 = row.try_get("revoked_at_unix_seconds")?;
                if stored_digest != revocation_digest.to_string()
                    || stored_reason != reason_digest.to_string()
                    || u64::try_from(stored_at).ok() != Some(revoked_at_unix_seconds)
                {
                    return Err(conflict("checkpoint was revoked with different semantics"));
                }
            }
            let publication: String = sqlx::query_scalar(
                "SELECT publication_digest FROM compaction_checkpoints
                 WHERE owner_id = ? AND checkpoint_digest = ?",
            )
            .bind(&self.owner_id)
            .bind(checkpoint_digest.to_string())
            .fetch_one(&mut *connection)
            .await?;
            let payload = format!("{checkpoint_digest}:{reason_digest}:{revoked_at_unix_seconds}")
                .into_bytes();
            let operation = OperationIdentityV4::revocation(&self.owner_id, checkpoint_digest, reason_digest, revoked_at_unix_seconds);
            let effect = if existing.is_some() { EffectStateV4::Committed(revoked_at_unix_seconds) } else { EffectStateV4::Absent };
            let mutation = mutation_journal::prepare(connection, &operation, fence, fence.manifest_digest, effect).await?;
            if existing.is_some() {
                if mutation.permits_effect_write() { return Err(corrupt("existing revocation has a nonterminal mutation")); }
                verify_outbox_identity(
                    connection,
                    &self.owner_id,
                    &publication,
                    "checkpoint-revoked",
                    &payload,
                    revoked_at_unix_seconds,
                )
                .await?;
                mutation_journal::complete_observed(connection, &mutation, fence, revoked_at_unix_seconds).await?;
                return Ok(revocation_digest);
            }
            let publication_digest = parse_digest(&publication, "revoked publication")?;
            let authorization = mutation_transaction::issue(connection, &mutation, fence,
                mutation_transaction::Phase::Revoke).await?;
            authorization.expect_outbox(connection, mutation_transaction::OutboxExpectation {
                event_id: outbox_event_id(publication_digest, "checkpoint-revoked"),
                event_kind: "checkpoint-revoked", publication_digest, effect_digest: revocation_digest,
                payload: &payload, created_at: revoked_at_unix_seconds,
            }).await?;
            sqlx::query(
                "INSERT INTO compaction_checkpoint_revocations
                 (owner_id, checkpoint_digest, revocation_digest, reason_digest, revoked_at_unix_seconds)
                 VALUES (?, ?, ?, ?, ?)",
            )
            .bind(&self.owner_id)
            .bind(checkpoint_digest.to_string())
            .bind(revocation_digest.to_string())
            .bind(reason_digest.to_string())
            .bind(to_i64(revoked_at_unix_seconds, "revocation time")?)
            .execute(&mut *connection)
            .await?;
            insert_outbox_raw(
                connection,
                &self.owner_id,
                &publication,
                "checkpoint-revoked",
                payload,
                revoked_at_unix_seconds,
            )
            .await?;
            mutation_journal::complete(connection, &mutation, fence, fence.now_unix_seconds).await?;
            authorization.finish(connection, fence).await?;
            Ok::<_, DurableCompactionError>(revocation_digest)
        }
        .await;
        let value = result?;
        Ok(value)
    }

    /// Compatibility claims use the original a6 300-second lease and explicit
    /// supplied timestamp. Only pre-upgrade, unleased claims retain reset-on-open.
    pub async fn claim_next_outbox(
        &self,
        now_unix_seconds: u64,
        claim_token: &str,
        fence: &PublicationFenceV2,
    ) -> Result<Option<DurableCompactionOutboxEventV1>, DurableCompactionError> {
        self.claim_compatibility_outbox(now_unix_seconds, claim_token, *fence)
            .await
    }

    pub async fn complete_outbox(
        &self,
        event: &DurableCompactionOutboxEventV1,
        delivered_at_unix_seconds: u64,
        fence: &PublicationFenceV2,
    ) -> Result<(), DurableCompactionError> {
        self.complete_compatibility_outbox(event, delivered_at_unix_seconds, *fence)
            .await
    }

    pub async fn reconcile_claims(
        &self,
        retry_at_unix_seconds: u64,
        fence: &PublicationFenceV2,
    ) -> Result<u64, DurableCompactionError> {
        self.reconcile_compatibility_claims(retry_at_unix_seconds, *fence)
            .await
    }

    #[cfg(test)]
    pub async fn revoke_trust(
        &self,
        role: CompactionTrustRoleV1,
        key_id: &StableId,
        trust_epoch: u64,
        revoked_at_unix_seconds: u64,
    ) -> Result<(), DurableCompactionError> {
        let updated = sqlx::query(
            "UPDATE compaction_trust_registry SET revoked_at_unix_seconds = ?
             WHERE owner_id = ? AND role = ? AND key_id = ? AND trust_epoch = ?
               AND revoked_at_unix_seconds IS NULL",
        )
        .bind(to_i64(revoked_at_unix_seconds, "trust revocation time")?)
        .bind(&self.owner_id)
        .bind(trust_role_name(role))
        .bind(key_id.as_str())
        .bind(to_i64(trust_epoch, "trust epoch")?)
        .execute(&self.pool)
        .await?;
        if updated.rows_affected() != 1 {
            return Err(conflict("trust enrollment was absent or already revoked"));
        }
        Ok(())
    }

    pub async fn verify_integrity(&self) -> Result<(), DurableCompactionError> {
        let integrity: String = sqlx::query_scalar("PRAGMA integrity_check")
            .fetch_one(&self.pool)
            .await?;
        if integrity != "ok" {
            return Err(corrupt(format!(
                "SQLite integrity_check returned {integrity}"
            )));
        }
        let foreign: Vec<sqlx::sqlite::SqliteRow> = sqlx::query("PRAGMA foreign_key_check")
            .fetch_all(&self.pool)
            .await?;
        if !foreign.is_empty() {
            return Err(corrupt("SQLite foreign_key_check reported violations"));
        }
        for object in [
            "compaction_candidates",
            "compaction_payloads",
            "compaction_evaluations",
            "compaction_proofs",
            "compaction_checkpoints",
            "active_compaction_checkpoint",
            "compaction_outbox",
            "compaction_trust_registry",
        ] {
            let found: i64 = sqlx::query_scalar(
                "SELECT COUNT(*) FROM sqlite_schema WHERE type = 'table' AND name = ?",
            )
            .bind(object)
            .fetch_one(&self.pool)
            .await?;
            if found != 1 {
                return Err(corrupt(format!(
                    "required schema object {object} is missing"
                )));
            }
        }
        verify_payload_rows(&self.pool, &self.owner_id).await?;
        verify_active_rows(&self.pool, &self.owner_id).await?;
        Ok(())
    }
}

impl DurableCompactionBundleV1 {
    fn receipt(
        &self,
        disposition: DurableCompactionDisposition,
    ) -> DurableCompactionPublicationReceiptV1 {
        DurableCompactionPublicationReceiptV1 {
            schema_version: DURABLE_COMPACTION_SCHEMA_VERSION,
            caller: MEMORY_CHECKPOINT_COORDINATOR_CALLER.to_string(),
            owner_id: self.owner_id.clone(),
            idempotency_key: self.idempotency_key.clone(),
            scope_id: self.scope_id.clone(),
            purpose_id: self.purpose_id.clone(),
            generation: self.generation,
            checkpoint_digest: self.checkpoint_digest,
            publication_digest: self.publication_digest,
            outbox_event_id: outbox_event_id(self.publication_digest, "checkpoint-published"),
            disposition,
        }
    }
}

async fn persist_trust_enrollment(
    connection: &mut SqliteConnection,
    owner_id: &str,
    enrollment: &TrustEnrollmentV1,
    accepted_at: u64,
) -> Result<(), DurableCompactionError> {
    enrollment
        .validate_historical_at(accepted_at)
        .map_err(|error| invalid(format!("trust enrollment rejected: {error}")))?;
    let enrollment_digest = enrollment.identity_digest();
    let result = sqlx::query(
        "INSERT OR IGNORE INTO compaction_trust_registry
         (owner_id, role, key_id, trust_epoch, valid_from_unix_seconds,
          valid_until_unix_seconds, predecessor_key_digest, implementation_digest,
          attestation_digest, key_digest, verifying_key, enrollment_digest,
          enrolled_at_unix_seconds, revoked_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(owner_id)
    .bind(trust_role_name(enrollment.role))
    .bind(enrollment.key_id.as_str())
    .bind(to_i64(enrollment.trust_epoch, "trust epoch")?)
    .bind(to_i64(
        enrollment.valid_from_unix_seconds,
        "trust valid from",
    )?)
    .bind(to_i64(
        enrollment.valid_until_unix_seconds,
        "trust valid until",
    )?)
    .bind(
        enrollment
            .predecessor_key_digest
            .map(|value| value.to_string()),
    )
    .bind(enrollment.implementation_digest.to_string())
    .bind(enrollment.attestation_digest.to_string())
    .bind(enrollment.key_digest().to_string())
    .bind(enrollment.verifying_key.to_vec())
    .bind(enrollment_digest.to_string())
    .bind(to_i64(accepted_at, "trust enrollment time")?)
    .bind(
        enrollment
            .revoked_at_unix_seconds
            .map(|value| to_i64(value, "trust revoked at"))
            .transpose()?,
    )
    .execute(&mut *connection)
    .await?;
    if result.rows_affected() == 0 {
        let existing: String = sqlx::query_scalar(
            "SELECT enrollment_digest FROM compaction_trust_registry
             WHERE owner_id = ? AND role = ? AND key_id = ? AND trust_epoch = ?",
        )
        .bind(owner_id)
        .bind(trust_role_name(enrollment.role))
        .bind(enrollment.key_id.as_str())
        .bind(to_i64(enrollment.trust_epoch, "trust epoch")?)
        .fetch_one(&mut *connection)
        .await?;
        if existing != enrollment_digest.to_string() {
            return Err(conflict("trust enrollment identity was reused with drift"));
        }
    }
    Ok(())
}

async fn insert_payload(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
) -> Result<(), DurableCompactionError> {
    let bytes_digest = Digest32::of_bytes(&bundle.payload);
    let result = sqlx::query(
        "INSERT OR IGNORE INTO compaction_payloads
         (owner_id, payload_digest, payload_bytes, payload_bytes_digest,
          encoded_bytes, token_count, generator_key_id, generator_trust_epoch,
          tokenizer_key_id, tokenizer_trust_epoch, created_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(&bundle.owner_id)
    .bind(bundle.payload_digest.to_string())
    .bind(&bundle.payload)
    .bind(bytes_digest.to_string())
    .bind(to_i64(bundle.payload.len() as u64, "payload bytes")?)
    .bind(to_i64(bundle.payload_tokens, "payload tokens")?)
    .bind(bundle.trust.generator.key_id.as_str())
    .bind(to_i64(
        bundle.trust.generator.trust_epoch,
        "generator epoch",
    )?)
    .bind(bundle.trust.tokenizer.key_id.as_str())
    .bind(to_i64(
        bundle.trust.tokenizer.trust_epoch,
        "tokenizer epoch",
    )?)
    .bind(to_i64(
        bundle.accepted_at_unix_seconds,
        "payload created at",
    )?)
    .execute(&mut *connection)
    .await?;
    if result.rows_affected() == 0 {
        let row = sqlx::query(
            "SELECT payload_bytes_digest, encoded_bytes, token_count
             FROM compaction_payloads WHERE owner_id = ? AND payload_digest = ?",
        )
        .bind(&bundle.owner_id)
        .bind(bundle.payload_digest.to_string())
        .fetch_one(&mut *connection)
        .await?;
        let existing: String = row.try_get("payload_bytes_digest")?;
        let encoded: i64 = row.try_get("encoded_bytes")?;
        let tokens: i64 = row.try_get("token_count")?;
        if existing != bytes_digest.to_string()
            || encoded != to_i64(bundle.payload.len() as u64, "payload bytes")?
            || tokens != to_i64(bundle.payload_tokens, "payload tokens")?
        {
            return Err(conflict(
                "payload digest was reused with different bytes or costs",
            ));
        }
    }
    Ok(())
}

async fn insert_candidate(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
) -> Result<(), DurableCompactionError> {
    sqlx::query(
        "INSERT INTO compaction_candidates
         (owner_id, idempotency_key, scope_id, purpose_id, generation,
          predecessor_checkpoint_digest, source_snapshot_digest,
          source_memory_snapshot_digest, source_retention_fence_digest,
          retain_source_until_unix_seconds, policy_digest, candidate_digest,
          candidate_image, candidate_image_digest, payload_digest,
          selector_key_id, selector_trust_epoch, generator_key_id,
          generator_trust_epoch, tokenizer_key_id, tokenizer_trust_epoch,
          accepted_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(&bundle.owner_id)
    .bind(&bundle.idempotency_key)
    .bind(&bundle.scope_id)
    .bind(&bundle.purpose_id)
    .bind(to_i64(bundle.generation, "generation")?)
    .bind(
        bundle
            .predecessor_checkpoint_digest
            .map(|value| value.to_string()),
    )
    .bind(bundle.source_snapshot_digest.to_string())
    .bind(bundle.source_memory_snapshot_digest.to_string())
    .bind(bundle.source_retention_fence_digest.to_string())
    .bind(to_i64(
        bundle.retain_source_until_unix_seconds,
        "retention deadline",
    )?)
    .bind(bundle.policy_digest.to_string())
    .bind(bundle.candidate_digest.to_string())
    .bind(&bundle.images.candidate_image)
    .bind(Digest32::of_bytes(&bundle.images.candidate_image).to_string())
    .bind(bundle.payload_digest.to_string())
    .bind(bundle.trust.selector.key_id.as_str())
    .bind(to_i64(bundle.trust.selector.trust_epoch, "selector epoch")?)
    .bind(bundle.trust.generator.key_id.as_str())
    .bind(to_i64(
        bundle.trust.generator.trust_epoch,
        "generator epoch",
    )?)
    .bind(bundle.trust.tokenizer.key_id.as_str())
    .bind(to_i64(
        bundle.trust.tokenizer.trust_epoch,
        "tokenizer epoch",
    )?)
    .bind(to_i64(
        bundle.accepted_at_unix_seconds,
        "candidate accepted at",
    )?)
    .execute(&mut *connection)
    .await?;
    Ok(())
}

async fn insert_evaluation(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
) -> Result<(), DurableCompactionError> {
    sqlx::query(
        "INSERT INTO compaction_evaluations
         (owner_id, evaluation_digest, candidate_digest, evaluator_key_id,
          evaluator_trust_epoch, evaluation_image, evaluation_image_digest,
          accepted_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(&bundle.owner_id)
    .bind(bundle.evaluation_digest.to_string())
    .bind(bundle.candidate_digest.to_string())
    .bind(bundle.trust.evaluator.key_id.as_str())
    .bind(to_i64(
        bundle.trust.evaluator.trust_epoch,
        "evaluator epoch",
    )?)
    .bind(&bundle.images.evaluation_image)
    .bind(Digest32::of_bytes(&bundle.images.evaluation_image).to_string())
    .bind(to_i64(
        bundle.accepted_at_unix_seconds,
        "evaluation accepted at",
    )?)
    .execute(&mut *connection)
    .await?;
    Ok(())
}

async fn insert_proof(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
) -> Result<(), DurableCompactionError> {
    let mut witness = Vec::with_capacity(96);
    witness.extend_from_slice(&bundle.trusted_proof.witness.evaluator_verifying_key);
    witness.extend_from_slice(&bundle.trusted_proof.witness.qualification_signature);
    sqlx::query(
        "INSERT INTO compaction_proofs
         (owner_id, proof_digest, candidate_digest, checkpoint_digest,
          evaluation_digest, proof_image, proof_image_digest, proof_witness,
          accepted_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(&bundle.owner_id)
    .bind(bundle.proof_digest.to_string())
    .bind(bundle.candidate_digest.to_string())
    .bind(bundle.checkpoint_digest.to_string())
    .bind(bundle.evaluation_digest.to_string())
    .bind(&bundle.images.proof_image)
    .bind(Digest32::of_bytes(&bundle.images.proof_image).to_string())
    .bind(witness)
    .bind(to_i64(
        bundle.accepted_at_unix_seconds,
        "proof accepted at",
    )?)
    .execute(&mut *connection)
    .await?;
    Ok(())
}

async fn insert_checkpoint(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
) -> Result<(), DurableCompactionError> {
    sqlx::query(
        "INSERT INTO compaction_checkpoints
         (owner_id, scope_id, purpose_id, generation, checkpoint_digest,
          predecessor_checkpoint_digest, source_snapshot_digest,
          source_memory_snapshot_digest, candidate_digest, payload_digest,
          proof_digest, checkpoint_image, checkpoint_image_digest,
          publication_digest, published_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(&bundle.owner_id)
    .bind(&bundle.scope_id)
    .bind(&bundle.purpose_id)
    .bind(to_i64(bundle.generation, "generation")?)
    .bind(bundle.checkpoint_digest.to_string())
    .bind(
        bundle
            .predecessor_checkpoint_digest
            .map(|value| value.to_string()),
    )
    .bind(bundle.source_snapshot_digest.to_string())
    .bind(bundle.source_memory_snapshot_digest.to_string())
    .bind(bundle.candidate_digest.to_string())
    .bind(bundle.payload_digest.to_string())
    .bind(bundle.proof_digest.to_string())
    .bind(&bundle.images.checkpoint_image)
    .bind(Digest32::of_bytes(&bundle.images.checkpoint_image).to_string())
    .bind(bundle.publication_digest.to_string())
    .bind(to_i64(bundle.accepted_at_unix_seconds, "published at")?)
    .execute(&mut *connection)
    .await?;
    Ok(())
}

async fn advance_active_checkpoint(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
) -> Result<(), DurableCompactionError> {
    let active = sqlx::query(
        "SELECT generation, checkpoint_digest FROM active_compaction_checkpoint
         WHERE owner_id = ? AND scope_id = ? AND purpose_id = ?",
    )
    .bind(&bundle.owner_id)
    .bind(&bundle.scope_id)
    .bind(&bundle.purpose_id)
    .fetch_optional(&mut *connection)
    .await?;
    match active {
        None => {
            if bundle.generation != 1 || bundle.predecessor_checkpoint_digest.is_some() {
                return Err(conflict(
                    "first durable checkpoint must be generation one with no predecessor",
                ));
            }
            sqlx::query(
                "INSERT INTO active_compaction_checkpoint
                 (owner_id, scope_id, purpose_id, generation, checkpoint_digest,
                  predecessor_checkpoint_digest, publication_digest, updated_at_unix_seconds)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            )
            .bind(&bundle.owner_id)
            .bind(&bundle.scope_id)
            .bind(&bundle.purpose_id)
            .bind(to_i64(bundle.generation, "generation")?)
            .bind(bundle.checkpoint_digest.to_string())
            .bind(Option::<String>::None)
            .bind(bundle.publication_digest.to_string())
            .bind(to_i64(
                bundle.accepted_at_unix_seconds,
                "active updated at",
            )?)
            .execute(&mut *connection)
            .await?;
        }
        Some(row) => {
            let previous_generation: i64 = row.try_get("generation")?;
            let previous_digest: String = row.try_get("checkpoint_digest")?;
            if previous_generation.checked_add(1) != Some(to_i64(bundle.generation, "generation")?)
                || bundle
                    .predecessor_checkpoint_digest
                    .map(|value| value.to_string())
                    != Some(previous_digest.clone())
            {
                return Err(conflict("checkpoint predecessor/generation CAS failed"));
            }
            let updated = sqlx::query(
                "UPDATE active_compaction_checkpoint
                 SET generation = ?, checkpoint_digest = ?, predecessor_checkpoint_digest = ?,
                     publication_digest = ?, updated_at_unix_seconds = ?
                 WHERE owner_id = ? AND scope_id = ? AND purpose_id = ?
                   AND generation = ? AND checkpoint_digest = ?",
            )
            .bind(to_i64(bundle.generation, "generation")?)
            .bind(bundle.checkpoint_digest.to_string())
            .bind(previous_digest.clone())
            .bind(bundle.publication_digest.to_string())
            .bind(to_i64(
                bundle.accepted_at_unix_seconds,
                "active updated at",
            )?)
            .bind(&bundle.owner_id)
            .bind(&bundle.scope_id)
            .bind(&bundle.purpose_id)
            .bind(previous_generation)
            .bind(previous_digest)
            .execute(&mut *connection)
            .await?;
            if updated.rows_affected() != 1 {
                return Err(conflict(
                    "active checkpoint CAS lost a concurrent writer race",
                ));
            }
        }
    }
    Ok(())
}

async fn insert_outbox(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
    event_kind: &str,
    payload: Vec<u8>,
) -> Result<(), DurableCompactionError> {
    insert_outbox_raw(
        connection,
        &bundle.owner_id,
        &bundle.publication_digest.to_string(),
        event_kind,
        payload,
        bundle.accepted_at_unix_seconds,
    )
    .await
}

async fn insert_outbox_raw(
    connection: &mut SqliteConnection,
    owner_id: &str,
    publication_digest: &str,
    event_kind: &str,
    payload: Vec<u8>,
    created_at: u64,
) -> Result<(), DurableCompactionError> {
    if payload.is_empty() || payload.len() > MAX_DURABLE_COMPACTION_OUTBOX_PAYLOAD_BYTES {
        return Err(invalid("outbox payload is outside the durable bound"));
    }
    let publication = parse_digest(publication_digest, "outbox publication")?;
    let event_id = outbox_event_id(publication, event_kind);
    let payload_digest = Digest32::of_bytes(&payload);
    sqlx::query(
        "INSERT OR IGNORE INTO compaction_outbox
         (owner_id, event_id, publication_digest, event_kind, payload, payload_digest,
          state, attempt_count, claim_token, next_attempt_at_unix_seconds,
          created_at_unix_seconds, delivered_at_unix_seconds, terminal_error_digest)
         VALUES (?, ?, ?, ?, ?, ?, 'pending', 0, NULL, ?, ?, NULL, NULL)",
    )
    .bind(owner_id)
    .bind(event_id.to_string())
    .bind(publication_digest)
    .bind(event_kind)
    .bind(&payload)
    .bind(payload_digest.to_string())
    .bind(to_i64(created_at, "outbox next attempt")?)
    .bind(to_i64(created_at, "outbox created at")?)
    .execute(&mut *connection)
    .await?;
    verify_outbox_identity(
        connection,
        owner_id,
        publication_digest,
        event_kind,
        &payload,
        created_at,
    )
    .await
}

async fn verify_outbox_identity(
    connection: &mut SqliteConnection,
    owner_id: &str,
    publication_digest: &str,
    event_kind: &str,
    payload: &[u8],
    created_at: u64,
) -> Result<(), DurableCompactionError> {
    if payload.is_empty() || payload.len() > MAX_DURABLE_COMPACTION_OUTBOX_PAYLOAD_BYTES {
        return Err(invalid("outbox payload is outside the durable bound"));
    }
    let publication = parse_digest(publication_digest, "outbox publication")?;
    let event_id = outbox_event_id(publication, event_kind);
    let row = sqlx::query(
        "SELECT publication_digest, event_kind, payload, payload_digest, created_at_unix_seconds
         FROM compaction_outbox WHERE owner_id = ? AND event_id = ?",
    )
    .bind(owner_id)
    .bind(event_id.to_string())
    .fetch_optional(&mut *connection)
    .await?
    .ok_or_else(|| corrupt("original mutation lacks its exact outbox event"))?;
    let stored_publication: String = row.try_get("publication_digest")?;
    let stored_kind: String = row.try_get("event_kind")?;
    let stored_payload: Vec<u8> = row.try_get("payload")?;
    let stored_digest: String = row.try_get("payload_digest")?;
    let stored_created_at: i64 = row.try_get("created_at_unix_seconds")?;
    if stored_publication != publication_digest
        || stored_kind != event_kind
        || stored_payload.as_slice() != payload
        || stored_digest != Digest32::of_bytes(payload).to_string()
        || u64::try_from(stored_created_at).ok() != Some(created_at)
    {
        return Err(corrupt("original mutation outbox identity differs"));
    }
    // Claimed, delivered and terminal delivery state is deliberately untouched.
    Ok(())
}

fn decode_selection(
    row: sqlx::sqlite::SqliteRow,
    owner_id: &str,
    scope_id: &str,
    purpose_id: &str,
    active_digest: &str,
) -> Result<Option<DurableCompactionSelectionV1>, DurableCompactionError> {
    let payload: Vec<u8> = row.try_get("payload_bytes")?;
    let payload_digest_text: String = row.try_get("payload_digest")?;
    let payload_bytes_digest: String = row.try_get("payload_bytes_digest")?;
    if Digest32::of_bytes(&payload).to_string() != payload_bytes_digest
        || Digest32::of_bytes(&payload).to_string() != payload_digest_text
    {
        return Err(corrupt(
            "persisted payload fails content-address verification",
        ));
    }
    let proof_image: Vec<u8> = row.try_get("proof_image")?;
    let proof_image_digest: String = row.try_get("proof_image_digest")?;
    let checkpoint_image: Vec<u8> = row.try_get("checkpoint_image")?;
    let checkpoint_image_digest: String = row.try_get("checkpoint_image_digest")?;
    if Digest32::of_bytes(&proof_image).to_string() != proof_image_digest
        || Digest32::of_bytes(&checkpoint_image).to_string() != checkpoint_image_digest
    {
        return Err(corrupt("persisted proof/checkpoint image digest mismatch"));
    }
    let checkpoint_digest_text: String = row.try_get("checkpoint_digest")?;
    Ok(Some(DurableCompactionSelectionV1 {
        owner_id: owner_id.to_string(),
        scope_id: scope_id.to_string(),
        purpose_id: purpose_id.to_string(),
        generation: from_i64(row.try_get("generation")?, "generation")?,
        checkpoint_digest: parse_digest(&checkpoint_digest_text, "checkpoint")?,
        predecessor_checkpoint_digest: row
            .try_get::<Option<String>, _>("predecessor_checkpoint_digest")?
            .as_deref()
            .map(|value| parse_digest(value, "predecessor"))
            .transpose()?,
        source_snapshot_digest: parse_digest(
            &row.try_get::<String, _>("source_snapshot_digest")?,
            "source snapshot",
        )?,
        source_memory_snapshot_digest: parse_digest(
            &row.try_get::<String, _>("source_memory_snapshot_digest")?,
            "source memory snapshot",
        )?,
        candidate_digest: parse_digest(
            &row.try_get::<String, _>("candidate_digest")?,
            "candidate",
        )?,
        payload_digest: parse_digest(&payload_digest_text, "payload")?,
        proof_digest: parse_digest(&row.try_get::<String, _>("proof_digest")?, "proof")?,
        publication_digest: parse_digest(
            &row.try_get::<String, _>("publication_digest")?,
            "publication",
        )?,
        payload,
        proof_image,
        checkpoint_image,
        fell_back_from_revoked_head: checkpoint_digest_text != active_digest,
    }))
}

async fn verify_payload_rows(
    pool: &SqlitePool,
    owner_id: &str,
) -> Result<(), DurableCompactionError> {
    // Keep one read snapshot while visiting immutable payloads in primary-key order.
    // Each query returns at most one BLOB, independent of retained history length.
    let mut transaction = pool.begin().await?;
    // Existing databases may have lost the declared primary-key constraint.
    // Reject duplicate keys before a strict cursor could skip an unverified row.
    if sqlx::query(
        "SELECT 1 FROM compaction_payloads WHERE owner_id = ?
         GROUP BY payload_digest HAVING COUNT(*) > 1 LIMIT 1",
    )
    .bind(owner_id)
    .fetch_optional(&mut *transaction)
    .await?
    .is_some()
    {
        return Err(corrupt("payload rows contain duplicate digests"));
    }
    let mut after: Option<String> = None;
    loop {
        let row = match after.as_ref() {
            Some(cursor) => {
                sqlx::query(
                    "SELECT payload_digest, payload_bytes, payload_bytes_digest, encoded_bytes
                     FROM compaction_payloads
                     WHERE owner_id = ? AND payload_digest > ?
                     ORDER BY payload_digest LIMIT 1",
                )
                .bind(owner_id)
                .bind(cursor)
                .fetch_optional(&mut *transaction)
                .await?
            }
            None => {
                sqlx::query(
                    "SELECT payload_digest, payload_bytes, payload_bytes_digest, encoded_bytes
                     FROM compaction_payloads WHERE owner_id = ?
                     ORDER BY payload_digest LIMIT 1",
                )
                .bind(owner_id)
                .fetch_optional(&mut *transaction)
                .await?
            }
        };
        let Some(row) = row else {
            break;
        };
        let payload: Vec<u8> = row.try_get("payload_bytes")?;
        let semantic_digest: String = row.try_get("payload_digest")?;
        let bytes_digest: String = row.try_get("payload_bytes_digest")?;
        let encoded: i64 = row.try_get("encoded_bytes")?;
        let actual = Digest32::of_bytes(&payload).to_string();
        if payload.is_empty()
            || payload.len() > MAX_DURABLE_COMPACTION_ARTIFACT_BYTES
            || actual != semantic_digest
            || actual != bytes_digest
            || encoded != i64::try_from(payload.len()).unwrap_or(i64::MAX)
        {
            return Err(corrupt("payload row fails digest/length verification"));
        }
        after = Some(semantic_digest);
    }
    transaction.commit().await?;
    Ok(())
}

async fn verify_active_rows(
    pool: &SqlitePool,
    owner_id: &str,
) -> Result<(), DurableCompactionError> {
    let rows = sqlx::query(
        "SELECT a.scope_id, a.purpose_id, a.generation, a.checkpoint_digest,
                c.checkpoint_digest AS stored_digest, c.predecessor_checkpoint_digest
         FROM active_compaction_checkpoint a
         LEFT JOIN compaction_checkpoints c
           ON c.owner_id = a.owner_id AND c.scope_id = a.scope_id
          AND c.purpose_id = a.purpose_id AND c.generation = a.generation
         WHERE a.owner_id = ?",
    )
    .bind(owner_id)
    .fetch_all(pool)
    .await?;
    for row in rows {
        let active: String = row.try_get("checkpoint_digest")?;
        let stored: Option<String> = row.try_get("stored_digest")?;
        if stored.as_deref() != Some(active.as_str()) {
            return Err(corrupt(
                "active checkpoint pointer has no exact immutable target",
            ));
        }
    }
    Ok(())
}

fn trust_role_name(role: CompactionTrustRoleV1) -> &'static str {
    match role {
        CompactionTrustRoleV1::RetentionSelector => "retention-selector",
        CompactionTrustRoleV1::SemanticGenerator => "semantic-generator",
        CompactionTrustRoleV1::Tokenizer => "tokenizer",
        CompactionTrustRoleV1::Evaluator => "evaluator",
    }
}

fn outbox_payload(bundle: &DurableCompactionBundleV1) -> Vec<u8> {
    format!(
        "{}:{}:{}:{}:{}",
        bundle.scope_id,
        bundle.purpose_id,
        bundle.generation,
        bundle.checkpoint_digest,
        bundle.publication_digest
    )
    .into_bytes()
}

fn outbox_event_id(publication_digest: Digest32, event_kind: &str) -> Digest32 {
    digest_parts(
        OUTBOX_DOMAIN,
        &[
            publication_digest.to_string().as_bytes(),
            event_kind.as_bytes(),
        ],
    )
}

fn source_retention_fence_digest(
    owner_id: &str,
    scope_id: &str,
    purpose_id: &str,
    snapshot_digest: Digest32,
    memory_digest: Digest32,
    generation: u64,
    retain_until: u64,
) -> Digest32 {
    digest_parts(
        SOURCE_RETENTION_DOMAIN,
        &[
            owner_id.as_bytes(),
            scope_id.as_bytes(),
            purpose_id.as_bytes(),
            snapshot_digest.to_string().as_bytes(),
            memory_digest.to_string().as_bytes(),
            &generation.to_be_bytes(),
            &retain_until.to_be_bytes(),
        ],
    )
}

#[allow(clippy::too_many_arguments)]
fn publication_digest(
    owner_id: &str,
    idempotency_key: &str,
    scope_id: &str,
    purpose_id: &str,
    generation: u64,
    predecessor: Option<Digest32>,
    source_snapshot: Digest32,
    source_memory: Digest32,
    source_retention: Digest32,
    policy: Digest32,
    candidate: Digest32,
    payload: Digest32,
    evaluation: Digest32,
    proof: Digest32,
    checkpoint: Digest32,
    selection_receipt: Digest32,
    generation_receipt: Digest32,
    trust: &DurableCompactionTrustSetV1,
    images: &CompactionArtifactImagesV1,
    accepted_at: u64,
) -> Digest32 {
    let predecessor_text = predecessor
        .map(|value| value.to_string())
        .unwrap_or_default();
    let generation_bytes = generation.to_be_bytes();
    let accepted_bytes = accepted_at.to_be_bytes();
    let image_digests = [
        Digest32::of_bytes(&images.candidate_image),
        Digest32::of_bytes(&images.evaluation_image),
        Digest32::of_bytes(&images.proof_image),
        Digest32::of_bytes(&images.checkpoint_image),
    ];
    let owned = [
        source_snapshot.to_string(),
        source_memory.to_string(),
        source_retention.to_string(),
        policy.to_string(),
        candidate.to_string(),
        payload.to_string(),
        evaluation.to_string(),
        proof.to_string(),
        checkpoint.to_string(),
        selection_receipt.to_string(),
        generation_receipt.to_string(),
        trust.selector.identity_digest().to_string(),
        trust.generator.identity_digest().to_string(),
        trust.tokenizer.identity_digest().to_string(),
        trust.evaluator.identity_digest().to_string(),
        image_digests[0].to_string(),
        image_digests[1].to_string(),
        image_digests[2].to_string(),
        image_digests[3].to_string(),
    ];
    let mut parts: Vec<&[u8]> = vec![
        owner_id.as_bytes(),
        idempotency_key.as_bytes(),
        scope_id.as_bytes(),
        purpose_id.as_bytes(),
        &generation_bytes,
        predecessor_text.as_bytes(),
    ];
    parts.extend(owned.iter().map(String::as_bytes));
    parts.push(&accepted_bytes);
    digest_parts(PUBLICATION_DOMAIN, &parts)
}

fn digest_parts(domain: &[u8], parts: &[&[u8]]) -> Digest32 {
    let mut hasher = Sha256::new();
    hasher.update(domain);
    for part in parts {
        hasher.update((part.len() as u64).to_be_bytes());
        hasher.update(part);
    }
    let output = hasher.finalize();
    let mut digest = [0_u8; 32];
    digest.copy_from_slice(&output);
    Digest32::from_array(digest)
}

pub(super) fn validate_text_identity(
    name: &str,
    value: &str,
) -> Result<(), DurableCompactionError> {
    if value.trim() != value
        || value.is_empty()
        || value.len() > 128
        || value.as_bytes().contains(&0)
    {
        return Err(invalid(format!(
            "{name} must contain 1..=128 canonical bytes"
        )));
    }
    Ok(())
}

fn ensure_digest(value: Digest32, name: &str) -> Result<(), DurableCompactionError> {
    if value.is_zero() {
        return Err(invalid(format!("{name} digest must be non-zero")));
    }
    Ok(())
}

fn parse_digest(value: &str, name: &str) -> Result<Digest32, DurableCompactionError> {
    value
        .parse()
        .map_err(|error| corrupt(format!("invalid {name} digest: {error}")))
}

fn to_i64(value: u64, name: &str) -> Result<i64, DurableCompactionError> {
    i64::try_from(value).map_err(|_| invalid(format!("{name} exceeds SQLite integer range")))
}

fn from_i64(value: i64, name: &str) -> Result<u64, DurableCompactionError> {
    u64::try_from(value).map_err(|_| corrupt(format!("persisted {name} is negative")))
}

fn invalid(message: impl Into<String>) -> DurableCompactionError {
    DurableCompactionError::Invalid(message.into())
}

fn conflict(message: impl Into<String>) -> DurableCompactionError {
    DurableCompactionError::Conflict(message.into())
}

fn corrupt(message: impl Into<String>) -> DurableCompactionError {
    DurableCompactionError::Corrupt(message.into())
}

#[cfg(test)]
#[path = "durable_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "durable_fence_tests.rs"]
mod fence_contract_tests;
