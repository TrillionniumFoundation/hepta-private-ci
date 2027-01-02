//! Durable process fencing, anti-replay admission and source-retention fencing
//! for the canonical compaction checkpoint coordinator.

#[path = "admission_query.rs"]
mod admission_query;
pub use admission_query::CompactionOperationStatusV1;
#[path = "admission_recovery.rs"]
mod admission_recovery;
pub use admission_recovery::CompactionAdmissionReconciliationSummaryV1;
pub use admission_recovery::CompactionRecoveryStartupSummaryV1;

use crate::durable_v2::source_use::CurrentCheckpointHeadV1;
use crate::durable_v2::source_use::CurrentSourceUsePreparationV1;
use crate::durable_v2::source_use::CurrentSourceValidatedRecoveryErrorV1;
use crate::durable_v2::source_use::CurrentSourceValidatedSelectionV1;
use crate::durable_v2::source_use::RecoveryClockV1;
use crate::durable_v2::source_use::current_source_binding;
use crate::durable_v2::source_use::same_fence_identity;
use crate::durable_v2::source_use::same_selection;
use crate::operational_contract::CurrentSourceUseErrorV1;
use crate::operational_contract::CurrentSourceUseReceiptV1;
use crate::operational_contract::CurrentSourceUseValidatorV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_types::Digest32;
use sqlx::Executor;
use sqlx::Row;
use sqlx::SqliteConnection;
use sqlx::SqlitePool;

use crate::durable_v2::CompactionTrustRoleV1;
use crate::durable_v2::VerifiedCompactionPublicationV1;
use crate::durable_v2::VerifiedCompactionTrustRegistryV1;
use crate::durable_v2::coordinator::CompactionCoordinatorErrorV2;
use crate::durable_v2::coordinator::CompactionPublicationReceiptV2;
use crate::durable_v2::coordinator::MemoryCheckpointCoordinatorV2 as CoreCoordinator;
use crate::durable_v2::coordinator::VerifiedCompactionSelectionV2;
use crate::durable_v2::durable::ClaimOperationClockV3;
use crate::durable_v2::durable::CompactionClaimReconciliationSummaryV1;
use crate::durable_v2::durable::CompactionOutboxClaimRequestV3;
use crate::durable_v2::durable::DurableCompactionError;
use crate::durable_v2::durable::DurableCompactionOutboxClaimV2;
use crate::durable_v2::durable::DurableCompactionOutboxEventV1;
use crate::durable_v2::durable::PublicationFenceV2;
use crate::durable_v2::durable::validate_text_identity;
use crate::durable_v2::durable::verify_mutation_fence_with_clock;
use crate::durable_v2::durable::verify_publication_fence;
use crate::durable_v2::mutation_journal;
use crate::durable_v2::mutation_journal::EffectStateV4;
use crate::durable_v2::mutation_journal::MutationAttemptV4;
use crate::durable_v2::mutation_journal::OperationIdentityV4;
use crate::durable_v2::mutation_journal::PublicationIdentityV4;
use crate::durable_v2::mutation_journal::transaction as mutation_transaction;
use crate::operational_contract::MutationFenceContextV1;

pub const MEMORY_CHECKPOINT_COORDINATOR_CALLER_V2: &str = "memory.checkpoint-coordinator.v2";

const FENCE_SCHEMA: &str = r#"
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS compaction_owner_fence_v2 (
    owner_id TEXT PRIMARY KEY NOT NULL,
    root_key_digest TEXT NOT NULL CHECK (length(root_key_digest) = 64),
    lease_token_digest TEXT NOT NULL CHECK (length(lease_token_digest) = 64),
    lease_epoch INTEGER NOT NULL CHECK (lease_epoch > 0),
    lease_expires_at_unix_seconds INTEGER NOT NULL CHECK (lease_expires_at_unix_seconds > 0),
    updated_at_unix_seconds INTEGER NOT NULL CHECK (updated_at_unix_seconds >= 0)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS compaction_manifest_log_v2 (
    owner_id TEXT NOT NULL,
    manifest_digest TEXT NOT NULL CHECK (length(manifest_digest) = 64),
    sequence INTEGER NOT NULL CHECK (sequence > 0),
    predecessor_manifest_digest TEXT CHECK (
        predecessor_manifest_digest IS NULL OR length(predecessor_manifest_digest) = 64
    ),
    root_key_digest TEXT NOT NULL CHECK (length(root_key_digest) = 64),
    manifest_bytes BLOB NOT NULL CHECK (length(manifest_bytes) BETWEEN 1 AND 1048576),
    activated_at_unix_seconds INTEGER NOT NULL CHECK (activated_at_unix_seconds >= 0),
    PRIMARY KEY (owner_id, manifest_digest),
    UNIQUE (owner_id, sequence)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS active_compaction_manifest_v2 (
    owner_id TEXT PRIMARY KEY NOT NULL,
    manifest_digest TEXT NOT NULL CHECK (length(manifest_digest) = 64),
    sequence INTEGER NOT NULL CHECK (sequence > 0),
    updated_at_unix_seconds INTEGER NOT NULL CHECK (updated_at_unix_seconds >= 0),
    FOREIGN KEY (owner_id, manifest_digest)
      REFERENCES compaction_manifest_log_v2(owner_id, manifest_digest) ON DELETE RESTRICT
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS compaction_nonce_reservations_v2 (
    owner_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (
        role IN ('retention-selector', 'semantic-generator', 'tokenizer', 'evaluator')
    ),
    key_id TEXT NOT NULL,
    trust_epoch INTEGER NOT NULL CHECK (trust_epoch > 0),
    nonce_digest TEXT NOT NULL CHECK (length(nonce_digest) = 64),
    request_digest TEXT NOT NULL CHECK (length(request_digest) = 64),
    idempotency_key TEXT NOT NULL,
    reserved_at_unix_seconds INTEGER NOT NULL CHECK (reserved_at_unix_seconds >= 0),
    PRIMARY KEY (owner_id, role, key_id, trust_epoch, nonce_digest)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS compaction_publication_admissions_v2 (
    owner_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL CHECK (length(request_digest) = 64),
    archive_digest TEXT NOT NULL CHECK (length(archive_digest) = 64),
    checkpoint_digest TEXT NOT NULL CHECK (length(checkpoint_digest) = 64),
    root_key_digest TEXT NOT NULL CHECK (length(root_key_digest) = 64),
    manifest_digest TEXT NOT NULL CHECK (length(manifest_digest) = 64),
    publication_digest TEXT CHECK (
        publication_digest IS NULL OR length(publication_digest) = 64
    ),
    state TEXT NOT NULL CHECK (state IN ('reserved', 'committed')),
    retain_source_until_unix_seconds INTEGER NOT NULL CHECK (
        retain_source_until_unix_seconds >= 0
    ),
    reserved_at_unix_seconds INTEGER NOT NULL CHECK (reserved_at_unix_seconds >= 0),
    committed_at_unix_seconds INTEGER,
    released_at_unix_seconds INTEGER,
    PRIMARY KEY (owner_id, idempotency_key),
    UNIQUE (owner_id, checkpoint_digest)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS compaction_admission_checkpoint_v2
  ON compaction_publication_admissions_v2(owner_id, checkpoint_digest, state);
CREATE TRIGGER IF NOT EXISTS compaction_manifest_log_v2_no_update
BEFORE UPDATE ON compaction_manifest_log_v2 BEGIN
  SELECT RAISE(ABORT, 'signed compaction manifests are immutable');
END;
CREATE TRIGGER IF NOT EXISTS compaction_manifest_log_v2_no_delete
BEFORE DELETE ON compaction_manifest_log_v2 BEGIN
  SELECT RAISE(ABORT, 'signed compaction manifests are append-only');
END;
CREATE TRIGGER IF NOT EXISTS compaction_nonce_reservations_v2_no_update
BEFORE UPDATE ON compaction_nonce_reservations_v2 BEGIN
  SELECT RAISE(ABORT, 'compaction nonce reservations are immutable');
END;
CREATE TRIGGER IF NOT EXISTS compaction_nonce_reservations_v2_no_delete
BEFORE DELETE ON compaction_nonce_reservations_v2 BEGIN
  SELECT RAISE(ABORT, 'compaction nonce reservations are append-only');
END;
CREATE TRIGGER IF NOT EXISTS compaction_admission_identity_v2
BEFORE UPDATE ON compaction_publication_admissions_v2
WHEN NEW.owner_id != OLD.owner_id
 OR NEW.idempotency_key != OLD.idempotency_key
 OR NEW.request_digest != OLD.request_digest
 OR NEW.archive_digest != OLD.archive_digest
 OR NEW.checkpoint_digest != OLD.checkpoint_digest
 OR NEW.root_key_digest != OLD.root_key_digest
 OR NEW.manifest_digest != OLD.manifest_digest
 OR NEW.retain_source_until_unix_seconds != OLD.retain_source_until_unix_seconds
 OR NEW.reserved_at_unix_seconds != OLD.reserved_at_unix_seconds
 OR (OLD.state = 'committed' AND NEW.state != 'committed')
BEGIN
  SELECT RAISE(ABORT, 'compaction admission identity is immutable');
END;
CREATE TRIGGER IF NOT EXISTS compaction_admission_v2_no_delete
BEFORE DELETE ON compaction_publication_admissions_v2 BEGIN
  SELECT RAISE(ABORT, 'compaction admissions are append-only');
END;
"#;

/// Product-facing durable checkpoint owner.
///
/// A live instance owns one expiring, monotonic lease. Every signed nonce is
/// durably reserved before the inner atomic publication transaction starts.
#[derive(Clone)]
pub struct MemoryCheckpointCoordinatorV2 {
    inner: CoreCoordinator,
    metadata: SqlitePool,
    pinned_root_key: [u8; 32],
    root_key_digest: Digest32,
    lease_token_digest: Digest32,
    lease_epoch: u64,
    minimum_lease_expiry_unix_seconds: u64,
}

impl MemoryCheckpointCoordinatorV2 {
    #[allow(clippy::too_many_arguments)]
    pub async fn open_with_manifest_chain(
        database_url: &str,
        owner_id: &str,
        pinned_root_key: [u8; 32],
        manifest_chain: &[Vec<u8>],
        lease_token: &str,
        lease_epoch: u64,
        lease_expires_at_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<Self, CompactionCoordinatorErrorV2> {
        validate_lease(
            lease_token,
            lease_epoch,
            lease_expires_at_unix_seconds,
            now_unix_seconds,
        )?;
        let root_key_digest = Digest32::of_bytes(&pinned_root_key);
        let lease_token_digest = Digest32::of_bytes(lease_token.as_bytes());
        let metadata = open_pool(database_url).await?;
        let mut schema = metadata
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sql_error)?;
        mutation_journal::preflight(&mut schema).await?;
        sqlx::raw_sql(FENCE_SCHEMA)
            .execute(&mut *schema)
            .await
            .map_err(sql_error)?;
        admission_recovery::migrate(&mut schema).await?;
        schema.commit().await.map_err(sql_error)?;
        // Verify the whole signed chain before changing the durable owner or manifest.
        let inner = CoreCoordinator::open_with_manifest_chain(
            database_url,
            owner_id,
            pinned_root_key,
            manifest_chain,
            now_unix_seconds,
        )
        .await?;
        let mut transaction = metadata
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sql_error)?;
        mutation_journal::migrate(&mut transaction).await?;
        let owner_enrollment = mutation_journal::observe_owner(&mut transaction, owner_id).await?;
        acquire_fence_tx(
            &mut transaction,
            owner_id,
            root_key_digest,
            lease_token_digest,
            lease_epoch,
            lease_expires_at_unix_seconds,
            now_unix_seconds,
        )
        .await?;
        mutation_journal::enroll_new_owner(&mut transaction, owner_enrollment).await?;
        persist_manifest_chain_tx(
            &mut transaction,
            owner_id,
            pinned_root_key,
            manifest_chain,
            now_unix_seconds,
        )
        .await?;
        verify_publication_fence(
            &mut transaction,
            owner_id,
            &PublicationFenceV2 {
                root_key_digest,
                manifest_digest: inner.active_registry_digest(),
                lease_token_digest,
                lease_epoch,
                minimum_expiry_unix_seconds: lease_expires_at_unix_seconds,
                now_unix_seconds,
            },
        )
        .await?;
        transaction.commit().await.map_err(sql_error)?;
        let value = Self {
            inner,
            metadata,
            pinned_root_key,
            root_key_digest,
            lease_token_digest,
            lease_epoch,
            minimum_lease_expiry_unix_seconds: lease_expires_at_unix_seconds,
        };
        value.verify_fence(now_unix_seconds).await?;
        Ok(value)
    }

    #[must_use]
    pub fn owner_id(&self) -> &str {
        self.inner.owner_id()
    }

    #[must_use]
    pub fn active_registry_digest(&self) -> Digest32 {
        self.inner.active_registry_digest()
    }

    pub async fn renew_lease(
        &self,
        lease_expires_at_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        if lease_expires_at_unix_seconds <= now_unix_seconds {
            return Err(CompactionCoordinatorErrorV2::Invalid(
                "renewed owner lease must expire in the future",
            ));
        }
        self.verify_fence(now_unix_seconds).await?;
        let mut transaction = self
            .metadata
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sql_error)?;
        verify_publication_fence(
            &mut transaction,
            self.owner_id(),
            &self.publication_fence(now_unix_seconds),
        )
        .await?;
        let changed = sqlx::query(
            "UPDATE compaction_owner_fence_v2
             SET lease_expires_at_unix_seconds = ?, updated_at_unix_seconds = ?
             WHERE owner_id = ? AND root_key_digest = ?
               AND lease_token_digest = ? AND lease_epoch = ?
               AND lease_expires_at_unix_seconds > ?
               AND lease_expires_at_unix_seconds <= ?",
        )
        .bind(to_i64(lease_expires_at_unix_seconds, "lease expiry")?)
        .bind(to_i64(now_unix_seconds, "lease update time")?)
        .bind(self.owner_id())
        .bind(self.root_key_digest.to_string())
        .bind(self.lease_token_digest.to_string())
        .bind(to_i64(self.lease_epoch, "lease epoch")?)
        .bind(to_i64(now_unix_seconds, "lease verification time")?)
        .bind(to_i64(lease_expires_at_unix_seconds, "lease expiry")?)
        .execute(&mut *transaction)
        .await
        .map_err(sql_error)?
        .rows_affected();
        if changed != 1 {
            return Err(fenced("owner lease renewal lost its durable fence"));
        }
        transaction.commit().await.map_err(sql_error)?;
        Ok(())
    }

    pub async fn install_successor_manifest(
        &mut self,
        manifest_bytes: &[u8],
        now_unix_seconds: u64,
    ) -> Result<Digest32, CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        let mut candidate = self.inner.clone();
        let digest = candidate.install_successor_manifest(manifest_bytes, now_unix_seconds)?;
        let registry =
            VerifiedCompactionTrustRegistryV1::verify(self.pinned_root_key, manifest_bytes)?;
        let mut transaction = self
            .metadata
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sql_error)?;
        verify_publication_fence(
            &mut transaction,
            self.owner_id(),
            &self.publication_fence(now_unix_seconds),
        )
        .await?;
        persist_one_manifest_tx(
            &mut transaction,
            self.owner_id(),
            &registry,
            manifest_bytes,
            now_unix_seconds,
        )
        .await?;
        transaction.commit().await.map_err(sql_error)?;
        self.inner = candidate;
        Ok(digest)
    }

    pub(super) async fn publish_verified_checkpoint_with_clock(
        &self,
        idempotency_key: &str,
        publication: &VerifiedCompactionPublicationV1,
        retain_source_until_unix_seconds: u64,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<CompactionPublicationReceiptV2, CompactionCoordinatorErrorV2> {
        self.verify_fence(clock.sample_seconds()?).await?;
        let now = clock.sample_seconds()?;
        self.inner
            .validate_publication(publication, retain_source_until_unix_seconds, now)?;
        let fence = self.publication_fence(now);
        let context = MutationFenceContextV1::new(
            self.owner_id(),
            fence.root_key_digest,
            fence.manifest_digest,
            fence.lease_token_digest,
            fence.lease_epoch,
            now,
        )
        .map_err(|_| CompactionCoordinatorErrorV2::Invalid("invalid publication fence context"))?;
        let mutation = reserve_publication_with_clock(
            &self.metadata,
            &context,
            idempotency_key,
            publication,
            retain_source_until_unix_seconds,
            clock,
            self,
        )
        .await?;
        let receipt = self
            .inner
            .publish_verified_checkpoint_with_clock(
                idempotency_key,
                publication,
                retain_source_until_unix_seconds,
                fence,
                &mutation,
                clock,
            )
            .await?;
        finalize_publication_with_clock(
            &self.metadata,
            &mutation,
            receipt.publication_digest,
            &fence,
            &self.inner,
            clock,
            |now| {
                self.inner
                    .validate_publication(publication, retain_source_until_unix_seconds, now)
                    .map(|_| ())
            },
        )
        .await?;
        Ok(receipt)
    }

    pub async fn publish_verified_checkpoint(
        &self,
        idempotency_key: &str,
        publication: &VerifiedCompactionPublicationV1,
        retain_source_until_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<CompactionPublicationReceiptV2, CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        self.inner.validate_publication(
            publication,
            retain_source_until_unix_seconds,
            now_unix_seconds,
        )?;
        let fence = self.publication_fence(now_unix_seconds);
        let context = MutationFenceContextV1::new(
            self.owner_id(),
            fence.root_key_digest,
            fence.manifest_digest,
            fence.lease_token_digest,
            fence.lease_epoch,
            fence.now_unix_seconds,
        )
        .map_err(|_| CompactionCoordinatorErrorV2::Invalid("invalid publication fence context"))?;
        let mutation = reserve_publication(
            &self.metadata,
            &context,
            idempotency_key,
            publication,
            retain_source_until_unix_seconds,
            self,
        )
        .await?;
        let receipt = self
            .inner
            .publish_verified_checkpoint(
                idempotency_key,
                publication,
                retain_source_until_unix_seconds,
                fence,
                &mutation,
            )
            .await?;
        finalize_publication(
            &self.metadata,
            &mutation,
            receipt.publication_digest,
            now_unix_seconds,
            &fence,
            &self.inner,
        )
        .await?;
        Ok(receipt)
    }

    /// Read the verified CURRENT checkpoint without recovering claims or admissions.
    /// A reserved admission must be completed by an explicit recovery operation.
    pub async fn read_current_checkpoint(
        &self,
        scope_id: &str,
        purpose_id: &str,
        now_unix_seconds: u64,
    ) -> Result<Option<VerifiedCompactionSelectionV2>, CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        let selection = self
            .inner
            .read_current_checkpoint(scope_id, purpose_id, now_unix_seconds)
            .await?;
        if let Some(current) = &selection {
            verify_committed_admission(
                &self.metadata,
                self.owner_id(),
                current,
                &self.publication_fence(now_unix_seconds),
            )
            .await?;
        }
        self.verify_fence(now_unix_seconds).await?;
        Ok(selection)
    }

    pub async fn recover_current_checkpoint(
        &self,
        scope_id: &str,
        purpose_id: &str,
        now_unix_seconds: u64,
    ) -> Result<Option<VerifiedCompactionSelectionV2>, CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        let Some(selection) = self
            .inner
            .recover_current_checkpoint(
                scope_id,
                purpose_id,
                now_unix_seconds,
                self.publication_fence(now_unix_seconds),
            )
            .await?
        else {
            return Ok(None);
        };
        reconcile_admission(
            &self.metadata,
            self.owner_id(),
            &selection,
            now_unix_seconds,
            &self.publication_fence(now_unix_seconds),
            &self.inner,
        )
        .await?;
        Ok(Some(selection))
    }

    /// Start an explicitly clock-bound read without exposing the payload.
    ///
    /// Source-owner I/O happens after this transaction is released. Admission
    /// repair is deferred until the final, validated transaction.
    pub async fn prepare_current_source_use<'a>(
        &self,
        scope_id: &str,
        purpose_id: &str,
        authority_clock: &'a dyn AuthorityClock,
    ) -> Result<Option<CurrentSourceUsePreparationV1<'a>>, CurrentSourceValidatedRecoveryErrorV1>
    {
        let mut clock = RecoveryClockV1::new(authority_clock);
        clock.sample_seconds()?;
        self.inner.verify_integrity().await?;
        let mut transaction = self
            .metadata
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sql_error)?;
        let now = clock.sample_seconds()?;
        verify_publication_fence(
            &mut transaction,
            self.owner_id(),
            &self.publication_fence(now),
        )
        .await
        .map_err(CompactionCoordinatorErrorV2::from)?;
        let Some(selection) = self
            .inner
            .select_verified_checkpoint_tx(&mut transaction, scope_id, purpose_id, &mut clock)
            .await?
        else {
            // The read is still checked after the SELECT wait. No payload or
            // source-owner receipt is fabricated for an empty selection.
            let now = clock.sample_seconds()?;
            verify_publication_fence(
                &mut transaction,
                self.owner_id(),
                &self.publication_fence(now),
            )
            .await
            .map_err(CompactionCoordinatorErrorV2::from)?;
            transaction.commit().await.map_err(sql_error)?;
            clock.sample_seconds()?;
            return Ok(None);
        };
        let head = current_checkpoint_head_tx(&mut transaction, &selection).await?;
        let lease_expires_at = self.current_lease_expiry_tx(&mut transaction).await?;
        self.validate_source_selection_at(&selection, lease_expires_at, clock.sample_seconds()?)?;
        transaction.commit().await.map_err(sql_error)?;
        let now = clock.sample_seconds()?;
        self.validate_source_selection_at(&selection, lease_expires_at, now)?;
        let binding = current_source_binding(&selection, self.lease_epoch);
        binding.validate()?;
        Ok(Some(CurrentSourceUsePreparationV1 {
            selection,
            binding,
            active_head: head,
            fence: self.publication_fence(now),
            clock,
        }))
    }

    /// Complete the same preparation after source-owner and caller-authority
    /// waits. The exact active head may be newer than a selected fallback, but
    /// neither may change during this one source-use validation.
    pub async fn finish_current_source_use(
        &self,
        mut prepared: CurrentSourceUsePreparationV1<'_>,
        receipt: CurrentSourceUseReceiptV1,
    ) -> Result<CurrentSourceValidatedSelectionV1, CurrentSourceValidatedRecoveryErrorV1> {
        let now = prepared.clock.sample_seconds()?;
        if prepared.binding.owner_id != self.owner_id()
            || !same_fence_identity(&prepared.fence, &self.publication_fence(now))
        {
            return Err(CurrentSourceUseErrorV1::Stale.into());
        }
        receipt.validate_for(&prepared.binding, now)?;
        let mut transaction = self
            .metadata
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sql_error)?;
        let now = prepared.clock.sample_seconds()?;
        verify_publication_fence(
            &mut transaction,
            self.owner_id(),
            &self.publication_fence(now),
        )
        .await
        .map_err(CompactionCoordinatorErrorV2::from)?;
        let selection = self
            .inner
            .select_verified_checkpoint_tx(
                &mut transaction,
                &prepared.binding.scope_id,
                &prepared.binding.purpose_id,
                &mut prepared.clock,
            )
            .await?
            .ok_or(CurrentSourceUseErrorV1::Stale)?;
        let head = current_checkpoint_head_tx(&mut transaction, &selection).await?;
        let binding = current_source_binding(&selection, self.lease_epoch);
        if !same_selection(&prepared.selection, &selection)
            || head != prepared.active_head
            || binding != prepared.binding
        {
            return Err(CurrentSourceUseErrorV1::Stale.into());
        }
        let lease_expires_at = self.current_lease_expiry_tx(&mut transaction).await?;
        let now = prepared.clock.sample_seconds()?;
        self.validate_source_selection_at(&selection, lease_expires_at, now)?;
        receipt.validate_for(&binding, now)?;
        reconcile_admission_tx(
            &mut transaction,
            self.owner_id(),
            &selection,
            now,
            &self.publication_fence(now),
            &self.inner,
        )
        .await?;
        // SQL completion and COMMIT can both wait. These are fresh observations
        // from the original clock, never historical acceptance timestamps.
        let now = prepared.clock.sample_seconds()?;
        self.validate_source_selection_at(&selection, lease_expires_at, now)?;
        receipt.validate_for(&binding, now)?;
        transaction.commit().await.map_err(sql_error)?;
        let now = prepared.clock.sample_seconds()?;
        self.validate_source_selection_at(&selection, lease_expires_at, now)?;
        receipt.validate_for(&binding, now)?;
        Ok(CurrentSourceValidatedSelectionV1 {
            selection,
            binding,
            receipt,
        })
    }

    pub async fn recover_current_checkpoint_validated(
        &self,
        scope_id: &str,
        purpose_id: &str,
        authority_clock: &dyn AuthorityClock,
        validator: &dyn CurrentSourceUseValidatorV1,
    ) -> Result<Option<CurrentSourceValidatedSelectionV1>, CurrentSourceValidatedRecoveryErrorV1>
    {
        let Some(mut prepared) = self
            .prepare_current_source_use(scope_id, purpose_id, authority_clock)
            .await?
        else {
            return Ok(None);
        };
        let now = prepared.validation_time_unix_seconds()?;
        let receipt = validator
            .validate_current_use(prepared.binding(), now)
            .await?;
        prepared.validate_receipt(&receipt)?;
        self.finish_current_source_use(prepared, receipt)
            .await
            .map(Some)
    }

    async fn current_lease_expiry_tx(
        &self,
        connection: &mut SqliteConnection,
    ) -> Result<u64, CompactionCoordinatorErrorV2> {
        let expires: i64 = sqlx::query_scalar(
            "SELECT lease_expires_at_unix_seconds FROM compaction_owner_fence_v2
             WHERE owner_id = ? AND root_key_digest = ?
               AND lease_token_digest = ? AND lease_epoch = ?",
        )
        .bind(self.owner_id())
        .bind(self.root_key_digest.to_string())
        .bind(self.lease_token_digest.to_string())
        .bind(to_i64(self.lease_epoch, "lease epoch")?)
        .fetch_optional(&mut *connection)
        .await
        .map_err(sql_error)?
        .ok_or_else(|| fenced("source-use recovery lost its exact owner lease"))?;
        u64::try_from(expires).map_err(|_| corrupt("owner lease expiry is negative"))
    }

    fn validate_source_selection_at(
        &self,
        selection: &VerifiedCompactionSelectionV2,
        lease_expires_at: u64,
        now: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        if now >= lease_expires_at {
            return Err(fenced("source-use recovery reached the owner lease expiry"));
        }
        self.inner.validate_recovered_selection_at(selection, now)
    }

    pub(super) async fn query_operation_with_clock(
        &self,
        idempotency_key: &str,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<CompactionOperationStatusV1, CompactionCoordinatorErrorV2> {
        admission_query::query_operation(self, idempotency_key, clock).await
    }

    pub(super) async fn reconcile_admissions_bounded_with_clock(
        &self,
        limit: u32,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<CompactionAdmissionReconciliationSummaryV1, CompactionCoordinatorErrorV2> {
        admission_recovery::reconcile_admissions(self, limit, clock).await
    }

    pub(super) async fn revoke_checkpoint_with_clock(
        &self,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<Digest32, CompactionCoordinatorErrorV2> {
        self.verify_fence(clock.sample_seconds()?).await?;
        let now = clock.sample_seconds()?;
        self.inner.validate_mutation_time(now)?;
        self.inner
            .revoke_checkpoint_with_clock(
                checkpoint_digest,
                reason_digest,
                revoked_at_unix_seconds,
                self.publication_fence(now),
                clock,
            )
            .await
    }

    pub async fn revoke_checkpoint(
        &self,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
    ) -> Result<Digest32, CompactionCoordinatorErrorV2> {
        self.verify_fence(revoked_at_unix_seconds).await?;
        self.inner
            .revoke_checkpoint(
                checkpoint_digest,
                reason_digest,
                revoked_at_unix_seconds,
                self.publication_fence(revoked_at_unix_seconds),
            )
            .await
    }

    /// Release the parent-source reservation only after the checkpoint is
    /// revoked, its outbox is settled, its retention deadline has elapsed and
    /// no live child checkpoint still depends on it.
    pub(super) async fn release_source_retention_with_clock(
        &self,
        checkpoint_digest: Digest32,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        self.verify_fence(clock.sample_seconds()?).await?;
        let now = clock.sample_seconds()?;
        self.inner.validate_mutation_time(now)?;
        let fence = self.publication_fence(now);
        let mut connection = self
            .metadata
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sql_error)?;
        let temporal =
            verify_mutation_fence_with_clock(&mut connection, self.owner_id(), &fence, clock)
                .await?;
        let now = temporal.sample_seconds(clock)?;
        self.inner.validate_mutation_time(now)?;
        let current_fence = PublicationFenceV2 {
            now_unix_seconds: now,
            ..fence
        };
        release_source_retention_tx(
            &mut connection,
            self.owner_id(),
            checkpoint_digest,
            now,
            &current_fence,
        )
        .await?;
        self.inner
            .validate_mutation_time(temporal.sample_seconds(clock)?)?;
        connection.commit().await.map_err(sql_error)?;
        self.inner
            .validate_mutation_time(temporal.sample_seconds(clock)?)?;
        Ok(())
    }

    pub async fn release_source_retention(
        &self,
        checkpoint_digest: Digest32,
        now_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        let mut connection = self
            .metadata
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sql_error)?;
        verify_publication_fence(
            &mut connection,
            self.owner_id(),
            &self.publication_fence(now_unix_seconds),
        )
        .await?;
        release_source_retention_tx(
            &mut connection,
            self.owner_id(),
            checkpoint_digest,
            now_unix_seconds,
            &self.publication_fence(now_unix_seconds),
        )
        .await?;
        connection.commit().await.map_err(sql_error)?;
        Ok(())
    }

    pub(super) async fn claim_next_outbox_for_worker_with_clock(
        &self,
        request: CompactionOutboxClaimRequestV3<'_>,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<Option<DurableCompactionOutboxClaimV2>, CompactionCoordinatorErrorV2> {
        let now = clock.sample_seconds()?;
        self.verify_fence(now).await?;
        self.inner
            .claim_next_outbox_for_worker_with_clock(request, self.publication_fence(now), clock)
            .await
    }

    pub(super) async fn complete_outbox_claim_with_clock(
        &self,
        claim: &DurableCompactionOutboxClaimV2,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        let now = clock.sample_seconds()?;
        self.verify_fence(now).await?;
        self.inner
            .complete_outbox_claim_with_clock(claim, self.publication_fence(now), clock)
            .await
    }

    pub(super) async fn reconcile_claims_bounded_with_clock(
        &self,
        limit: u32,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<CompactionClaimReconciliationSummaryV1, CompactionCoordinatorErrorV2> {
        let now = clock.sample_seconds()?;
        self.verify_fence(now).await?;
        self.inner
            .reconcile_claims_bounded_with_clock(limit, self.publication_fence(now), clock)
            .await
    }

    pub async fn claim_next_outbox(
        &self,
        now_unix_seconds: u64,
        claim_token: &str,
    ) -> Result<Option<DurableCompactionOutboxEventV1>, CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        self.inner
            .claim_next_outbox(
                now_unix_seconds,
                claim_token,
                self.publication_fence(now_unix_seconds),
            )
            .await
    }

    pub async fn complete_outbox(
        &self,
        event: &DurableCompactionOutboxEventV1,
        delivered_at_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        self.verify_fence(delivered_at_unix_seconds).await?;
        self.inner
            .complete_outbox(
                event,
                delivered_at_unix_seconds,
                self.publication_fence(delivered_at_unix_seconds),
            )
            .await
    }

    pub async fn reconcile_claims(
        &self,
        retry_at_unix_seconds: u64,
    ) -> Result<u64, CompactionCoordinatorErrorV2> {
        self.verify_fence(retry_at_unix_seconds).await?;
        self.inner
            .reconcile_claims(
                retry_at_unix_seconds,
                self.publication_fence(retry_at_unix_seconds),
            )
            .await
    }

    pub async fn verify_integrity(
        &self,
        now_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        self.inner.verify_integrity().await?;
        let result: String = sqlx::query_scalar("PRAGMA integrity_check")
            .fetch_one(&self.metadata)
            .await
            .map_err(sql_error)?;
        if result != "ok" {
            return Err(corrupt(
                "SQLite integrity_check rejected compaction metadata",
            ));
        }
        Ok(())
    }

    fn publication_fence(&self, now_unix_seconds: u64) -> PublicationFenceV2 {
        PublicationFenceV2 {
            root_key_digest: self.root_key_digest,
            manifest_digest: self.active_registry_digest(),
            lease_token_digest: self.lease_token_digest,
            lease_epoch: self.lease_epoch,
            minimum_expiry_unix_seconds: self.minimum_lease_expiry_unix_seconds,
            now_unix_seconds,
        }
    }

    async fn verify_fence(
        &self,
        now_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        let mut connection = self.metadata.acquire().await.map_err(sql_error)?;
        verify_publication_fence(
            &mut connection,
            self.owner_id(),
            &self.publication_fence(now_unix_seconds),
        )
        .await?;
        Ok(())
    }
}

async fn open_pool(database_url: &str) -> Result<SqlitePool, CompactionCoordinatorErrorV2> {
    codex_state::SqliteConfig::open_durable_evidence_url(database_url)
        .await
        .map_err(sql_error)
}

async fn persist_manifest_chain_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    pinned_root_key: [u8; 32],
    chain: &[Vec<u8>],
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let mut previous: Option<VerifiedCompactionTrustRegistryV1> = None;
    for bytes in chain {
        let registry = VerifiedCompactionTrustRegistryV1::verify(pinned_root_key, bytes)?;
        if registry.owner_id().as_str() != owner_id {
            return Err(CompactionCoordinatorErrorV2::Invalid(
                "signed manifest owner differs from owner fence",
            ));
        }
        if let Some(prior) = &previous {
            registry.validate_successor_of(prior)?;
        }
        persist_one_manifest_tx(connection, owner_id, &registry, bytes, now).await?;
        previous = Some(registry);
    }
    Ok(())
}

async fn persist_one_manifest_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    registry: &VerifiedCompactionTrustRegistryV1,
    bytes: &[u8],
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let existing = sqlx::query(
        "SELECT manifest_bytes, sequence, predecessor_manifest_digest,
                root_key_digest
         FROM compaction_manifest_log_v2
         WHERE owner_id = ? AND manifest_digest = ?",
    )
    .bind(owner_id)
    .bind(registry.manifest_digest().to_string())
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?;
    if let Some(row) = existing {
        let stored: Vec<u8> = row.try_get("manifest_bytes").map_err(sql_error)?;
        let sequence: i64 = row.try_get("sequence").map_err(sql_error)?;
        let predecessor: Option<String> = row
            .try_get("predecessor_manifest_digest")
            .map_err(sql_error)?;
        let root: String = row.try_get("root_key_digest").map_err(sql_error)?;
        if stored != bytes
            || u64::try_from(sequence).ok() != Some(registry.manifest().sequence)
            || predecessor
                != registry
                    .manifest()
                    .predecessor_manifest_digest
                    .map(|value| value.to_string())
            || root != registry.root_key_digest().to_string()
        {
            return Err(corrupt("signed manifest identity drift"));
        }
    } else {
        sqlx::query(
            "INSERT INTO compaction_manifest_log_v2
             (owner_id, manifest_digest, sequence,
              predecessor_manifest_digest, root_key_digest, manifest_bytes,
              activated_at_unix_seconds)
             VALUES (?, ?, ?, ?, ?, ?, ?)",
        )
        .bind(owner_id)
        .bind(registry.manifest_digest().to_string())
        .bind(to_i64(registry.manifest().sequence, "manifest sequence")?)
        .bind(
            registry
                .manifest()
                .predecessor_manifest_digest
                .map(|value| value.to_string()),
        )
        .bind(registry.root_key_digest().to_string())
        .bind(bytes)
        .bind(to_i64(now, "manifest activation time")?)
        .execute(&mut *connection)
        .await
        .map_err(sql_error)?;
    }

    let active = sqlx::query(
        "SELECT manifest_digest, sequence FROM active_compaction_manifest_v2
         WHERE owner_id = ?",
    )
    .bind(owner_id)
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?;
    match active {
        None => {
            if registry.manifest().sequence != 1
                || registry.manifest().predecessor_manifest_digest.is_some()
            {
                return Err(corrupt(
                    "active manifest history does not begin at sequence one",
                ));
            }
            sqlx::query(
                "INSERT INTO active_compaction_manifest_v2
                 (owner_id, manifest_digest, sequence, updated_at_unix_seconds)
                 VALUES (?, ?, 1, ?)",
            )
            .bind(owner_id)
            .bind(registry.manifest_digest().to_string())
            .bind(to_i64(now, "manifest activation time")?)
            .execute(&mut *connection)
            .await
            .map_err(sql_error)?;
        }
        Some(row) => {
            let active_digest: String = row.try_get("manifest_digest").map_err(sql_error)?;
            let active_sequence: i64 = row.try_get("sequence").map_err(sql_error)?;
            let active_sequence = u64::try_from(active_sequence)
                .map_err(|_| corrupt("negative active manifest sequence"))?;
            if active_digest == registry.manifest_digest().to_string() {
                if active_sequence != registry.manifest().sequence {
                    return Err(corrupt("active manifest sequence drift"));
                }
            } else {
                let predecessor_matches = registry
                    .manifest()
                    .predecessor_manifest_digest
                    .map(|value| value.to_string())
                    .is_some_and(|value| value == active_digest);
                if active_sequence.checked_add(1) == Some(registry.manifest().sequence)
                    && predecessor_matches
                {
                    let changed = sqlx::query(
                        "UPDATE active_compaction_manifest_v2
                         SET manifest_digest = ?, sequence = ?,
                             updated_at_unix_seconds = ?
                         WHERE owner_id = ? AND manifest_digest = ?
                           AND sequence = ?",
                    )
                    .bind(registry.manifest_digest().to_string())
                    .bind(to_i64(registry.manifest().sequence, "manifest sequence")?)
                    .bind(to_i64(now, "manifest activation time")?)
                    .bind(owner_id)
                    .bind(active_digest)
                    .bind(to_i64(active_sequence, "active manifest sequence")?)
                    .execute(&mut *connection)
                    .await
                    .map_err(sql_error)?
                    .rows_affected();
                    if changed != 1 {
                        return Err(fenced("active manifest CAS lost"));
                    }
                } else if registry.manifest().sequence > active_sequence {
                    return Err(corrupt("signed manifest history contains a gap or fork"));
                }
            }
        }
    }
    Ok(())
}

#[allow(clippy::too_many_arguments)]
async fn acquire_fence_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    root: Digest32,
    token: Digest32,
    epoch: u64,
    expires: u64,
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let existing = sqlx::query(
        "SELECT root_key_digest, lease_token_digest, lease_epoch,
                lease_expires_at_unix_seconds
         FROM compaction_owner_fence_v2 WHERE owner_id = ?",
    )
    .bind(owner_id)
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?;
    match existing {
        None => {
            if epoch != 1 {
                return Err(fenced("first owner lease must use epoch one"));
            }
            sqlx::query(
                "INSERT INTO compaction_owner_fence_v2
                 (owner_id, root_key_digest, lease_token_digest, lease_epoch,
                  lease_expires_at_unix_seconds, updated_at_unix_seconds)
                 VALUES (?, ?, ?, ?, ?, ?)",
            )
            .bind(owner_id)
            .bind(root.to_string())
            .bind(token.to_string())
            .bind(to_i64(epoch, "lease epoch")?)
            .bind(to_i64(expires, "lease expiry")?)
            .bind(to_i64(now, "lease activation time")?)
            .execute(&mut *connection)
            .await
            .map_err(sql_error)?;
        }
        Some(row) => {
            let old_root: String = row.try_get("root_key_digest").map_err(sql_error)?;
            let old_token: String = row.try_get("lease_token_digest").map_err(sql_error)?;
            let old_epoch: i64 = row.try_get("lease_epoch").map_err(sql_error)?;
            let old_expires: i64 = row
                .try_get("lease_expires_at_unix_seconds")
                .map_err(sql_error)?;
            let old_epoch =
                u64::try_from(old_epoch).map_err(|_| corrupt("negative owner lease epoch"))?;
            let old_expires =
                u64::try_from(old_expires).map_err(|_| corrupt("negative owner lease expiry"))?;
            if old_root != root.to_string() {
                return Err(fenced("root pin substitution at durable owner"));
            }
            if old_token == token.to_string() && old_epoch == epoch {
                if old_expires <= now {
                    return Err(fenced("expired owner lease requires a new epoch"));
                }
                if expires < old_expires {
                    return Err(fenced("owner lease expiry cannot move backwards"));
                }
            } else if old_expires > now || old_epoch.checked_add(1) != Some(epoch) {
                return Err(fenced("live owner lease cannot be replaced"));
            }
            let changed = sqlx::query(
                "UPDATE compaction_owner_fence_v2
                 SET lease_token_digest = ?, lease_epoch = ?,
                     lease_expires_at_unix_seconds = ?,
                     updated_at_unix_seconds = ?
                 WHERE owner_id = ? AND root_key_digest = ?
                   AND lease_token_digest = ? AND lease_epoch = ?
                   AND lease_expires_at_unix_seconds = ?",
            )
            .bind(token.to_string())
            .bind(to_i64(epoch, "lease epoch")?)
            .bind(to_i64(expires, "lease expiry")?)
            .bind(to_i64(now, "lease activation time")?)
            .bind(owner_id)
            .bind(old_root)
            .bind(old_token)
            .bind(to_i64(old_epoch, "old lease epoch")?)
            .bind(to_i64(old_expires, "old lease expiry")?)
            .execute(&mut *connection)
            .await
            .map_err(sql_error)?
            .rows_affected();
            if changed != 1 {
                return Err(fenced("owner lease CAS lost"));
            }
        }
    }
    Ok(())
}

async fn reserve_publication(
    pool: &SqlitePool,
    fence: &MutationFenceContextV1,
    idempotency_key: &str,
    publication: &VerifiedCompactionPublicationV1,
    retain_source_until: u64,
    coordinator: &MemoryCheckpointCoordinatorV2,
) -> Result<MutationAttemptV4, CompactionCoordinatorErrorV2> {
    validate_text_identity("idempotency key", idempotency_key)?;
    let mut connection = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(sql_error)?;
    let mutation = reserve_publication_tx(
        &mut connection,
        fence,
        idempotency_key,
        publication,
        retain_source_until,
        fence.execution_now_unix_seconds(),
        coordinator,
    )
    .await?;
    connection.commit().await.map_err(sql_error)?;
    Ok(mutation)
}

async fn reserve_publication_with_clock(
    pool: &SqlitePool,
    fence: &MutationFenceContextV1,
    idempotency_key: &str,
    publication: &VerifiedCompactionPublicationV1,
    retain_source_until: u64,
    clock: &mut ClaimOperationClockV3<'_>,
    coordinator: &MemoryCheckpointCoordinatorV2,
) -> Result<MutationAttemptV4, CompactionCoordinatorErrorV2> {
    validate_text_identity("idempotency key", idempotency_key)?;
    let mut connection = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(sql_error)?;
    let transaction_fence = PublicationFenceV2 {
        root_key_digest: fence.root_key_digest(),
        manifest_digest: fence.manifest_digest(),
        lease_token_digest: fence.lease_token_digest(),
        lease_epoch: fence.lease_epoch(),
        minimum_expiry_unix_seconds: coordinator.minimum_lease_expiry_unix_seconds,
        now_unix_seconds: clock.sample_seconds()?,
    };
    let temporal = verify_mutation_fence_with_clock(
        &mut connection,
        fence.owner_id(),
        &transaction_fence,
        clock,
    )
    .await?;
    let now = temporal.sample_seconds(clock)?;
    coordinator
        .inner
        .validate_publication(publication, retain_source_until, now)?;
    let mutation = reserve_publication_tx(
        &mut connection,
        fence,
        idempotency_key,
        publication,
        retain_source_until,
        now,
        coordinator,
    )
    .await?;
    coordinator.inner.validate_publication(
        publication,
        retain_source_until,
        temporal.sample_seconds(clock)?,
    )?;
    connection.commit().await.map_err(sql_error)?;
    coordinator.inner.validate_publication(
        publication,
        retain_source_until,
        temporal.sample_seconds(clock)?,
    )?;
    Ok(mutation)
}

async fn reserve_publication_tx(
    connection: &mut SqliteConnection,
    fence: &MutationFenceContextV1,
    idempotency_key: &str,
    publication: &VerifiedCompactionPublicationV1,
    retain_source_until: u64,
    now: u64,
    coordinator: &MemoryCheckpointCoordinatorV2,
) -> Result<MutationAttemptV4, CompactionCoordinatorErrorV2> {
    let owner_id = fence.owner_id();
    let root = fence.root_key_digest();
    let manifest = fence.manifest_digest();

    async {
        verify_publication_fence(
            connection,
            owner_id,
            &PublicationFenceV2 {
                root_key_digest: root,
                manifest_digest: manifest,
                lease_token_digest: fence.lease_token_digest(),
                lease_epoch: fence.lease_epoch(),
                minimum_expiry_unix_seconds: coordinator.minimum_lease_expiry_unix_seconds,
                now_unix_seconds: now,
            },
        )
        .await?;
        let checkpoint_digest = publication.candidate().checkpoint().checkpoint_digest;
        let existing = sqlx::query(
            "SELECT request_digest, archive_digest, checkpoint_digest,
                    root_key_digest, manifest_digest,
                    retain_source_until_unix_seconds, state, publication_digest,
                    committed_at_unix_seconds, released_at_unix_seconds
             FROM compaction_publication_admissions_v2
             WHERE owner_id = ? AND idempotency_key = ?",
        )
        .bind(owner_id)
        .bind(idempotency_key)
        .fetch_optional(&mut *connection)
        .await
        .map_err(sql_error)?;
        let is_new_admission = existing.is_none();
        let mut effect = EffectStateV4::Absent;
        let mut committed_publication = None;
        let mut prepared_new = None;
        let transaction_fence = PublicationFenceV2 {
            root_key_digest: root,
            manifest_digest: manifest,
            lease_token_digest: fence.lease_token_digest(),
            lease_epoch: fence.lease_epoch(),
            minimum_expiry_unix_seconds: coordinator.minimum_lease_expiry_unix_seconds,
            now_unix_seconds: now,
        };
        if let Some(row) = existing {
            let request: String = row.try_get("request_digest").map_err(sql_error)?;
            let archive: String = row.try_get("archive_digest").map_err(sql_error)?;
            let checkpoint: String = row.try_get("checkpoint_digest").map_err(sql_error)?;
            let stored_root: String = row.try_get("root_key_digest").map_err(sql_error)?;
            let stored_manifest: String = row.try_get("manifest_digest").map_err(sql_error)?;
            let retain: i64 = row
                .try_get("retain_source_until_unix_seconds")
                .map_err(sql_error)?;
            if request != publication.request_digest().to_string()
                || archive != publication.archive_digest().to_string()
                || checkpoint != checkpoint_digest.to_string()
                || stored_root != root.to_string()
                || stored_manifest != manifest.to_string()
                || u64::try_from(retain).ok() != Some(retain_source_until)
            {
                return Err(fenced(
                    "idempotency key was reserved with different semantics",
                ));
            }
            let state: String = row.try_get("state").map_err(sql_error)?;
            let stored_publication: Option<String> =
                row.try_get("publication_digest").map_err(sql_error)?;
            let committed_at: Option<i64> = row
                .try_get("committed_at_unix_seconds")
                .map_err(sql_error)?;
            let released_at: Option<i64> =
                row.try_get("released_at_unix_seconds").map_err(sql_error)?;
            let valid_state = match state.as_str() {
                "reserved" => {
                    stored_publication.is_none() && committed_at.is_none() && released_at.is_none()
                }
                "committed" => {
                    stored_publication.is_some()
                        && committed_at.is_some_and(|value| value >= 0)
                        && released_at.is_none_or(|value| value >= 0)
                }
                _ => false,
            };
            if !valid_state {
                return Err(corrupt(
                    "original publication admission has inconsistent state",
                ));
            }
            effect = if state == "committed" {
                committed_publication = stored_publication;
                EffectStateV4::Committed(
                    u64::try_from(committed_at.ok_or_else(|| corrupt("missing commit time"))?)
                        .map_err(|_| corrupt("negative commit time"))?,
                )
            } else {
                EffectStateV4::Pending
            };
        } else {
            let identity = PublicationIdentityV4::from_verified(
                idempotency_key,
                publication,
                retain_source_until,
            )?;
            let mutation = identity
                .prepare(connection, &transaction_fence, EffectStateV4::Absent)
                .await?;
            let authorization = mutation_transaction::issue(
                connection,
                &mutation,
                &transaction_fence,
                mutation_transaction::Phase::Reserve,
            )
            .await?;
            for binding in publication.nonce_bindings() {
                authorization
                    .expect_nonce(
                        connection,
                        role_label(binding.role),
                        binding.key_id.as_str(),
                        binding.trust_epoch,
                        binding.nonce,
                    )
                    .await?;
            }
            prepared_new = Some((mutation, authorization));
            sqlx::query(
                "INSERT INTO compaction_publication_admissions_v2
                 (owner_id, idempotency_key, request_digest, archive_digest,
                  checkpoint_digest, root_key_digest, manifest_digest,
                  publication_digest, state,
                  retain_source_until_unix_seconds, reserved_at_unix_seconds,
                  committed_at_unix_seconds, released_at_unix_seconds)
                 VALUES (?, ?, ?, ?, ?, ?, ?, NULL, 'reserved', ?, ?, NULL, NULL)",
            )
            .bind(owner_id)
            .bind(idempotency_key)
            .bind(publication.request_digest().to_string())
            .bind(publication.archive_digest().to_string())
            .bind(checkpoint_digest.to_string())
            .bind(root.to_string())
            .bind(manifest.to_string())
            .bind(to_i64(retain_source_until, "source retention deadline")?)
            .bind(to_i64(now, "publication reservation time")?)
            .execute(&mut *connection)
            .await
            .map_err(sql_error)?;
        }

        for binding in publication.nonce_bindings() {
            let role = role_label(binding.role);
            // The original reservation and all nonce rows commit together.
            // Reentry verifies that original fact; it cannot repair a missing
            // nonce or use a terminal admission to issue another INSERT.
            if is_new_admission {
                sqlx::query(
                    "INSERT OR IGNORE INTO compaction_nonce_reservations_v2
                     (owner_id, role, key_id, trust_epoch, nonce_digest,
                      request_digest, idempotency_key, reserved_at_unix_seconds)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                )
                .bind(owner_id)
                .bind(role)
                .bind(binding.key_id.as_str())
                .bind(to_i64(binding.trust_epoch, "trust epoch")?)
                .bind(binding.nonce.to_string())
                .bind(publication.request_digest().to_string())
                .bind(idempotency_key)
                .bind(to_i64(now, "nonce reservation time")?)
                .execute(&mut *connection)
                .await
                .map_err(sql_error)?;
            }
            let row = sqlx::query(
                "SELECT request_digest, idempotency_key
                 FROM compaction_nonce_reservations_v2
                 WHERE owner_id = ? AND role = ? AND key_id = ?
                   AND trust_epoch = ? AND nonce_digest = ?",
            )
            .bind(owner_id)
            .bind(role)
            .bind(binding.key_id.as_str())
            .bind(to_i64(binding.trust_epoch, "trust epoch")?)
            .bind(binding.nonce.to_string())
            .fetch_optional(&mut *connection)
            .await
            .map_err(sql_error)?
            .ok_or_else(|| corrupt("original publication admission lost a signed nonce"))?;
            let request: String = row.try_get("request_digest").map_err(sql_error)?;
            let key: String = row.try_get("idempotency_key").map_err(sql_error)?;
            if request != publication.request_digest().to_string() || key != idempotency_key {
                return Err(fenced("signed compaction nonce replay detected"));
            }
        }
        let identity = PublicationIdentityV4::from_verified(
            idempotency_key,
            publication,
            retain_source_until,
        )?;
        if matches!(effect, EffectStateV4::Committed(_)) {
            let signed = coordinator
                .inner
                .verify_historical_operation_tx(
                    connection,
                    idempotency_key,
                    checkpoint_digest,
                    retain_source_until,
                )
                .await?
                .ok_or_else(|| corrupt("terminal admission has no actual signed artifact"))?;
            if signed.mutation_identity != identity
                || committed_publication != Some(signed.publication_digest.to_string())
            {
                return Err(corrupt(
                    "terminal admission differs from its verified original publication",
                ));
            }
        }
        if let Some((mutation, authorization)) = prepared_new {
            authorization.finish(connection, &transaction_fence).await?;
            return Ok(mutation);
        }
        identity
            .prepare(
                connection,
                &PublicationFenceV2 {
                    root_key_digest: root,
                    manifest_digest: manifest,
                    lease_token_digest: fence.lease_token_digest(),
                    lease_epoch: fence.lease_epoch(),
                    minimum_expiry_unix_seconds: coordinator.minimum_lease_expiry_unix_seconds,
                    now_unix_seconds: now,
                },
                effect,
            )
            .await
            .map_err(CompactionCoordinatorErrorV2::from)
    }
    .await
}

async fn finalize_publication(
    pool: &SqlitePool,
    mutation: &MutationAttemptV4,
    publication_digest: Digest32,
    now: u64,
    fence: &PublicationFenceV2,
    coordinator: &CoreCoordinator,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let owner_id = mutation.owner_id();
    let mut transaction = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(sql_error)?;
    verify_publication_fence(&mut transaction, owner_id, fence).await?;
    finalize_publication_tx(
        &mut transaction,
        mutation,
        publication_digest,
        now,
        fence,
        coordinator,
    )
    .await?;
    transaction.commit().await.map_err(sql_error)?;
    Ok(())
}

async fn finalize_publication_with_clock<F>(
    pool: &SqlitePool,
    mutation: &MutationAttemptV4,
    publication_digest: Digest32,
    fence: &PublicationFenceV2,
    coordinator: &CoreCoordinator,
    clock: &mut ClaimOperationClockV3<'_>,
    mut validate_current: F,
) -> Result<(), CompactionCoordinatorErrorV2>
where
    F: FnMut(u64) -> Result<(), CompactionCoordinatorErrorV2>,
{
    let owner_id = mutation.owner_id();
    let mut transaction = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(sql_error)?;
    let temporal =
        verify_mutation_fence_with_clock(&mut transaction, owner_id, fence, clock).await?;
    let now = temporal.sample_seconds(clock)?;
    validate_current(now)?;
    let current_fence = PublicationFenceV2 {
        now_unix_seconds: now,
        ..*fence
    };
    let fence = &current_fence;
    finalize_publication_tx(
        &mut transaction,
        mutation,
        publication_digest,
        now,
        fence,
        coordinator,
    )
    .await?;
    validate_current(temporal.sample_seconds(clock)?)?;
    transaction.commit().await.map_err(sql_error)?;
    validate_current(temporal.sample_seconds(clock)?)?;
    Ok(())
}

async fn finalize_publication_tx(
    connection: &mut SqliteConnection,
    mutation: &MutationAttemptV4,
    publication_digest: Digest32,
    now: u64,
    fence: &PublicationFenceV2,
    coordinator: &CoreCoordinator,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let owner_id = mutation.owner_id();
    let idempotency_key = mutation.operation_id();
    let publication = publication_digest.to_string();
    let row = sqlx::query(
        "SELECT state, publication_digest, committed_at_unix_seconds, released_at_unix_seconds,
                checkpoint_digest, request_digest, archive_digest, root_key_digest, manifest_digest,
                retain_source_until_unix_seconds
         FROM compaction_publication_admissions_v2
         WHERE owner_id = ? AND idempotency_key = ?",
    )
    .bind(owner_id)
    .bind(idempotency_key)
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?
    .ok_or_else(|| corrupt("durable publication has no original admission"))?;
    let checkpoint: Digest32 = row
        .try_get::<&str, _>("checkpoint_digest")
        .map_err(sql_error)?
        .parse()
        .map_err(|_| corrupt("invalid original checkpoint identity"))?;
    let retention: i64 = row
        .try_get("retain_source_until_unix_seconds")
        .map_err(sql_error)?;
    let retention = u64::try_from(retention).map_err(|_| corrupt("negative original retention"))?;
    let signed = coordinator
        .verify_historical_operation_tx(connection, idempotency_key, checkpoint, retention)
        .await?
        .ok_or_else(|| corrupt("mutation finalization has no actual signed artifact"))?;
    if signed.publication_digest != publication_digest {
        return Err(corrupt(
            "mutation finalization differs from the actual publication",
        ));
    }
    for (field, expected) in [
        ("request_digest", signed.request_digest),
        ("archive_digest", signed.archive_digest),
        ("root_key_digest", signed.root_key_digest),
        ("manifest_digest", signed.manifest_digest),
    ] {
        let stored: String = row.try_get(field).map_err(sql_error)?;
        if stored != expected.to_string() {
            return Err(corrupt("finalization original admission identity drift"));
        }
    }
    signed
        .mutation_identity
        .verify(connection, mutation, fence)
        .await?;
    let state: String = row.try_get("state").map_err(sql_error)?;
    let stored_publication: Option<String> =
        row.try_get("publication_digest").map_err(sql_error)?;
    let committed_at: Option<i64> = row
        .try_get("committed_at_unix_seconds")
        .map_err(sql_error)?;
    let released_at: Option<i64> = row.try_get("released_at_unix_seconds").map_err(sql_error)?;
    if state == "committed" {
        if stored_publication.as_deref() == Some(publication.as_str())
            && committed_at.is_some_and(|value| value >= 0)
            && released_at.is_none_or(|value| value >= 0)
        {
            // Current authority is still checked by the surrounding transaction.
            // A historical commit is evidence only, never another write grant.
            mutation_journal::complete_observed(
                connection,
                mutation,
                fence,
                u64::try_from(committed_at.ok_or_else(|| corrupt("terminal commit time absent"))?)
                    .map_err(|_| corrupt("negative terminal commit time"))?,
            )
            .await?;
            return Ok(());
        }
        return Err(corrupt(
            "committed publication differs from its original outcome",
        ));
    }
    if state != "reserved"
        || stored_publication.is_some()
        || committed_at.is_some()
        || released_at.is_some()
    {
        return Err(corrupt(
            "reserved publication admission has inconsistent state",
        ));
    }
    let authorization = mutation_transaction::issue(
        connection,
        mutation,
        fence,
        mutation_transaction::finalization_phase(mutation, fence)?,
    )
    .await?;
    let changed = sqlx::query(
        "UPDATE compaction_publication_admissions_v2
         SET publication_digest = ?, state = 'committed',
             committed_at_unix_seconds = ?
         WHERE owner_id = ? AND idempotency_key = ?
           AND state = 'reserved' AND publication_digest IS NULL
           AND committed_at_unix_seconds IS NULL AND released_at_unix_seconds IS NULL",
    )
    .bind(publication)
    .bind(to_i64(now, "publication commit time")?)
    .bind(owner_id)
    .bind(idempotency_key)
    .execute(&mut *connection)
    .await
    .map_err(sql_error)?
    .rows_affected();
    if changed != 1 {
        return Err(corrupt(
            "durable publication admission did not finalize exactly once",
        ));
    }
    mutation_journal::complete(connection, mutation, fence, now).await?;
    authorization.finish(connection, fence).await?;
    Ok(())
}

async fn verify_committed_admission(
    pool: &SqlitePool,
    owner_id: &str,
    selection: &VerifiedCompactionSelectionV2,
    fence: &PublicationFenceV2,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let mut connection = pool.acquire().await.map_err(sql_error)?;
    verify_publication_fence(&mut connection, owner_id, fence).await?;
    let row = sqlx::query(
        "SELECT publication_digest, state, root_key_digest, manifest_digest
         FROM compaction_publication_admissions_v2
         WHERE owner_id = ? AND checkpoint_digest = ?",
    )
    .bind(owner_id)
    .bind(selection.checkpoint_digest().to_string())
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?
    .ok_or_else(|| corrupt("checkpoint has no root-bound publication admission"))?;
    let stored: Option<String> = row.try_get("publication_digest").map_err(sql_error)?;
    let state: String = row.try_get("state").map_err(sql_error)?;
    let root: String = row.try_get("root_key_digest").map_err(sql_error)?;
    let manifest: String = row.try_get("manifest_digest").map_err(sql_error)?;
    if state == "reserved" {
        return Err(fenced(
            "current checkpoint requires explicit admission recovery",
        ));
    }
    if state != "committed" {
        return Err(corrupt("unknown publication admission state"));
    }
    if stored.as_deref() != Some(selection.publication_digest().to_string().as_str())
        || root != fence.root_key_digest.to_string()
        || manifest != selection.publication().registry_digest().to_string()
    {
        return Err(corrupt(
            "committed publication admission differs from the verified checkpoint",
        ));
    }
    verify_publication_fence(&mut connection, owner_id, fence).await?;
    Ok(())
}

async fn reconcile_admission(
    pool: &SqlitePool,
    owner_id: &str,
    selection: &VerifiedCompactionSelectionV2,
    now: u64,
    fence: &PublicationFenceV2,
    coordinator: &CoreCoordinator,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let mut transaction = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(sql_error)?;
    verify_publication_fence(&mut transaction, owner_id, fence).await?;
    reconcile_admission_tx(
        &mut transaction,
        owner_id,
        selection,
        now,
        fence,
        coordinator,
    )
    .await?;
    transaction.commit().await.map_err(sql_error)?;
    Ok(())
}

async fn current_checkpoint_head_tx(
    connection: &mut SqliteConnection,
    selection: &VerifiedCompactionSelectionV2,
) -> Result<CurrentCheckpointHeadV1, CompactionCoordinatorErrorV2> {
    let row = sqlx::query(
        "SELECT generation, checkpoint_digest, publication_digest
         FROM active_compaction_checkpoint
         WHERE owner_id = ? AND scope_id = ? AND purpose_id = ?",
    )
    .bind(selection.owner_id())
    .bind(selection.scope_id())
    .bind(selection.purpose_id())
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?
    .ok_or_else(|| corrupt("selected checkpoint has no durable active head"))?;
    let generation: i64 = row.try_get("generation").map_err(sql_error)?;
    if generation <= 0 {
        return Err(corrupt("active checkpoint generation is not positive"));
    }
    Ok(CurrentCheckpointHeadV1 {
        generation,
        checkpoint_digest: row.try_get("checkpoint_digest").map_err(sql_error)?,
        publication_digest: row.try_get("publication_digest").map_err(sql_error)?,
    })
}

async fn reconcile_admission_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    selection: &VerifiedCompactionSelectionV2,
    now: u64,
    fence: &PublicationFenceV2,
    coordinator: &CoreCoordinator,
) -> Result<(), CompactionCoordinatorErrorV2> {
    // An admission's cached state does not prove a commit. The same owner and
    // idempotency key must reach this exact candidate and checkpoint.
    let row = sqlx::query(
        "SELECT a.idempotency_key, a.request_digest, a.archive_digest,
                a.root_key_digest, a.manifest_digest,
                a.publication_digest, a.state, a.committed_at_unix_seconds,
                a.retain_source_until_unix_seconds,
                c.candidate_digest,
                p.publication_digest AS checkpoint_publication_digest
         FROM compaction_publication_admissions_v2 AS a
         JOIN compaction_candidates AS c
           ON c.owner_id = a.owner_id AND c.idempotency_key = a.idempotency_key
         JOIN compaction_checkpoints AS p
           ON p.owner_id = c.owner_id AND p.candidate_digest = c.candidate_digest
          AND p.checkpoint_digest = a.checkpoint_digest
         WHERE a.owner_id = ? AND a.checkpoint_digest = ?",
    )
    .bind(owner_id)
    .bind(selection.checkpoint_digest().to_string())
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?
    .ok_or_else(|| corrupt("checkpoint lacks its exact admission-candidate relation"))?;
    let publication = selection.publication();
    let expected = [
        ("request_digest", publication.request_digest()),
        ("archive_digest", Digest32::of_bytes(publication.archive())),
        ("root_key_digest", publication.root_key_digest()),
        ("manifest_digest", publication.registry_digest()),
        (
            "candidate_digest",
            publication.candidate().candidate_digest(),
        ),
        (
            "checkpoint_publication_digest",
            selection.publication_digest(),
        ),
    ];
    for (field, expected_digest) in expected {
        let stored: String = row.try_get(field).map_err(sql_error)?;
        if stored != expected_digest.to_string() {
            return Err(corrupt(
                "admission identity differs from the verified checkpoint",
            ));
        }
    }
    let key: String = row.try_get("idempotency_key").map_err(sql_error)?;
    let stored: Option<String> = row.try_get("publication_digest").map_err(sql_error)?;
    if stored
        .as_ref()
        .is_some_and(|value| value != &selection.publication_digest().to_string())
    {
        return Err(corrupt(
            "publication admission digest differs from checkpoint",
        ));
    }
    let retention: i64 = row
        .try_get("retain_source_until_unix_seconds")
        .map_err(sql_error)?;
    let retention = u64::try_from(retention).map_err(|_| corrupt("negative original retention"))?;
    let state: &str = row.try_get("state").map_err(sql_error)?;
    let committed_at: Option<i64> = row
        .try_get("committed_at_unix_seconds")
        .map_err(sql_error)?;
    let effect = match (state, committed_at) {
        ("reserved", None) if stored.is_none() => EffectStateV4::Pending,
        ("committed", Some(time)) if time >= 0 && stored.is_some() => {
            EffectStateV4::Committed(time as u64)
        }
        _ => return Err(corrupt("recovery admission state and timestamp disagree")),
    };
    let identity = PublicationIdentityV4::from_verified(&key, publication, retention)?;
    let mutation = identity.prepare(connection, fence, effect).await?;
    finalize_publication_tx(
        connection,
        &mutation,
        selection.publication_digest(),
        now,
        fence,
        coordinator,
    )
    .await?;
    Ok(())
}

async fn release_source_retention_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    checkpoint_digest: Digest32,
    now: u64,
    fence: &PublicationFenceV2,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let admission = sqlx::query(
        "SELECT publication_digest, retain_source_until_unix_seconds,
                released_at_unix_seconds, state, committed_at_unix_seconds
         FROM compaction_publication_admissions_v2
         WHERE owner_id = ? AND checkpoint_digest = ?",
    )
    .bind(owner_id)
    .bind(checkpoint_digest.to_string())
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?
    .ok_or_else(|| corrupt("source retention admission is absent"))?;
    let publication: Option<String> = admission.try_get("publication_digest").map_err(sql_error)?;
    let deadline: i64 = admission
        .try_get("retain_source_until_unix_seconds")
        .map_err(sql_error)?;
    let released: Option<i64> = admission
        .try_get("released_at_unix_seconds")
        .map_err(sql_error)?;
    let state: String = admission.try_get("state").map_err(sql_error)?;
    let operation = OperationIdentityV4::release(owner_id, checkpoint_digest);
    if let Some(time) = released {
        let committed: Option<i64> = admission
            .try_get("committed_at_unix_seconds")
            .map_err(sql_error)?;
        let known_publication = publication
            .as_deref()
            .and_then(|value| value.parse::<Digest32>().ok());
        if state != "committed"
            || committed.is_none_or(|value| value < 0 || value > time)
            || deadline < 0
            || time < deadline
            || known_publication.is_none_or(codex_hepta_types::Digest32::is_zero)
        {
            return Err(corrupt(
                "known release lacks its original committed publication",
            ));
        }
        let time = u64::try_from(time).map_err(|_| corrupt("negative original release time"))?;
        let mutation = mutation_journal::prepare(
            connection,
            &operation,
            fence,
            fence.manifest_digest,
            EffectStateV4::Committed(time),
        )
        .await?;
        if mutation.permits_effect_write() {
            return Err(corrupt("known release has a nonterminal mutation"));
        }
        mutation_journal::complete_observed(connection, &mutation, fence, time).await?;
        return Ok(());
    }
    if state != "committed" || u64::try_from(deadline).ok().is_none_or(|value| value > now) {
        return Err(fenced("source retention is not releasable yet"));
    }
    let publication =
        publication.ok_or_else(|| corrupt("committed admission lacks publication digest"))?;
    let revoked: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM compaction_checkpoint_revocations
         WHERE owner_id = ? AND checkpoint_digest = ?",
    )
    .bind(owner_id)
    .bind(checkpoint_digest.to_string())
    .fetch_one(&mut *connection)
    .await
    .map_err(sql_error)?;
    if revoked != 1 {
        return Err(fenced("source retention requires checkpoint revocation"));
    }
    let undelivered: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM compaction_outbox
         WHERE owner_id = ? AND publication_digest = ?
           AND state NOT IN ('delivered', 'terminal-failure')",
    )
    .bind(owner_id)
    .bind(publication)
    .fetch_one(&mut *connection)
    .await
    .map_err(sql_error)?;
    if undelivered != 0 {
        return Err(fenced("source retention waits for outbox settlement"));
    }
    let dependent: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM compaction_checkpoints child
         LEFT JOIN compaction_checkpoint_revocations revoked
           ON revoked.owner_id = child.owner_id
          AND revoked.checkpoint_digest = child.checkpoint_digest
         WHERE child.owner_id = ?
           AND child.predecessor_checkpoint_digest = ?
           AND revoked.checkpoint_digest IS NULL",
    )
    .bind(owner_id)
    .bind(checkpoint_digest.to_string())
    .fetch_one(&mut *connection)
    .await
    .map_err(sql_error)?;
    if dependent != 0 {
        return Err(fenced(
            "an unrevoked child still depends on the source checkpoint",
        ));
    }
    let mutation = mutation_journal::prepare(
        connection,
        &operation,
        fence,
        fence.manifest_digest,
        EffectStateV4::Absent,
    )
    .await?;
    let authorization = mutation_transaction::issue(
        connection,
        &mutation,
        fence,
        mutation_transaction::Phase::Release,
    )
    .await?;
    let changed = sqlx::query(
        "UPDATE compaction_publication_admissions_v2
         SET released_at_unix_seconds = ?
         WHERE owner_id = ? AND checkpoint_digest = ?
           AND released_at_unix_seconds IS NULL",
    )
    .bind(to_i64(now, "source release time")?)
    .bind(owner_id)
    .bind(checkpoint_digest.to_string())
    .execute(&mut *connection)
    .await
    .map_err(sql_error)?
    .rows_affected();
    if changed != 1 {
        return Err(fenced("source retention release CAS lost"));
    }
    mutation_journal::complete(connection, &mutation, fence, now).await?;
    authorization.finish(connection, fence).await?;
    Ok(())
}

fn validate_lease(
    token: &str,
    epoch: u64,
    expires: u64,
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    if token.trim().is_empty() || token.len() > 256 || epoch == 0 || expires <= now {
        return Err(CompactionCoordinatorErrorV2::Invalid(
            "owner lease requires a non-empty token, non-zero epoch and future expiry",
        ));
    }
    Ok(())
}

fn role_label(role: CompactionTrustRoleV1) -> &'static str {
    match role {
        CompactionTrustRoleV1::RetentionSelector => "retention-selector",
        CompactionTrustRoleV1::SemanticGenerator => "semantic-generator",
        CompactionTrustRoleV1::Tokenizer => "tokenizer",
        CompactionTrustRoleV1::Evaluator => "evaluator",
    }
}

fn to_i64(value: u64, field: &'static str) -> Result<i64, CompactionCoordinatorErrorV2> {
    i64::try_from(value).map_err(|_| CompactionCoordinatorErrorV2::Invalid(field))
}

fn sql_error(error: sqlx::Error) -> CompactionCoordinatorErrorV2 {
    CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Sql(error))
}

fn fenced(message: &'static str) -> CompactionCoordinatorErrorV2 {
    CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Conflict(message.to_string()))
}

fn corrupt(message: &'static str) -> CompactionCoordinatorErrorV2 {
    CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Corrupt(message.to_string()))
}

#[cfg(test)]
#[path = "fenced_coordinator_tests.rs"]
mod concurrency_tests;

#[cfg(test)]
#[path = "current_checkpoint_read_tests.rs"]
mod current_read_tests;

#[cfg(test)]
#[path = "mutation_publication_phase_tests.rs"]
mod mutation_publication_phase_tests;

#[cfg(test)]
#[path = "mutation_journal_product_tests.rs"]
mod mutation_journal_product_tests;
