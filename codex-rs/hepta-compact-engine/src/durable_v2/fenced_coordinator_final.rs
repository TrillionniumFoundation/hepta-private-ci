//! Closed-world, preflighted product boundary for the V2 checkpoint owner.
//!
//! The guarded coordinator performs continuous durable-manifest checks. This
//! outermost facade additionally verifies the complete signed manifest chain
//! and compares its final digest with durable state before the lower layer can
//! acquire or replace an owner lease. A stale chain therefore cannot cause a
//! durable fencing denial of service as a side effect of a rejected open.

#[path = "fenced_coordinator_guarded.rs"]
mod guarded;
pub use guarded::CompactionAdmissionReconciliationSummaryV1;
pub use guarded::CompactionOperationStatusV1;
pub use guarded::CompactionRecoveryStartupSummaryV1;

use crate::durable_v2::source_use::CurrentSourceUsePreparationV1;
use crate::durable_v2::source_use::CurrentSourceValidatedRecoveryErrorV1;
use crate::durable_v2::source_use::CurrentSourceValidatedSelectionV1;
use crate::operational_contract::CurrentSourceUseReceiptV1;
use crate::operational_contract::CurrentSourceUseValidatorV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_types::Digest32;
use sqlx::Row;
use sqlx::SqlitePool;

use crate::durable_v2::VerifiedCompactionPublicationV1;
use crate::durable_v2::VerifiedCompactionTrustRegistryV1;
use crate::durable_v2::coordinator::CompactionCoordinatorErrorV2;
use crate::durable_v2::coordinator::CompactionPublicationReceiptV2;
use crate::durable_v2::coordinator::VerifiedCompactionSelectionV2;
use crate::durable_v2::durable::ClaimOperationClockV3;
use crate::durable_v2::durable::CompactionClaimReconciliationSummaryV1;
use crate::durable_v2::durable::CompactionOutboxClaimRequestV3;
use crate::durable_v2::durable::DurableCompactionError;
use crate::durable_v2::durable::DurableCompactionOutboxClaimV2;
use crate::durable_v2::durable::DurableCompactionOutboxEventV1;

pub const MEMORY_CHECKPOINT_COORDINATOR_CALLER_V2: &str =
    guarded::MEMORY_CHECKPOINT_COORDINATOR_CALLER_V2;

#[derive(Clone)]
pub struct MemoryCheckpointCoordinatorV2 {
    inner: guarded::MemoryCheckpointCoordinatorV2,
}

impl MemoryCheckpointCoordinatorV2 {
    #[allow(clippy::too_many_arguments)]
    pub async fn open(
        database_url: &str,
        owner_id: &str,
        pinned_root_key: [u8; 32],
        manifest_bytes: &[u8],
        lease_token: &str,
        lease_epoch: u64,
        lease_expires_at_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<Self, CompactionCoordinatorErrorV2> {
        Self::open_with_manifest_chain(
            database_url,
            owner_id,
            pinned_root_key,
            &[manifest_bytes.to_vec()],
            lease_token,
            lease_epoch,
            lease_expires_at_unix_seconds,
            now_unix_seconds,
        )
        .await
    }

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
        let expected = verify_supplied_manifest_chain(
            owner_id,
            pinned_root_key,
            manifest_chain,
            now_unix_seconds,
        )?;
        let metadata = open_pool(database_url).await?;
        verify_durable_manifest_preflight(
            &metadata,
            owner_id,
            expected.manifest_digest(),
            expected.root_key_digest(),
        )
        .await?;

        let inner = guarded::MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
            database_url,
            owner_id,
            pinned_root_key,
            manifest_chain,
            lease_token,
            lease_epoch,
            lease_expires_at_unix_seconds,
            now_unix_seconds,
        )
        .await?;
        if inner.active_registry_digest() != expected.manifest_digest() {
            return Err(manifest_conflict(
                "opened coordinator differs from the preflighted manifest chain",
            ));
        }
        Ok(Self { inner })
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
        self.inner
            .renew_lease(lease_expires_at_unix_seconds, now_unix_seconds)
            .await
    }

    pub async fn install_successor_manifest(
        &mut self,
        manifest_bytes: &[u8],
        now_unix_seconds: u64,
    ) -> Result<Digest32, CompactionCoordinatorErrorV2> {
        self.inner
            .install_successor_manifest(manifest_bytes, now_unix_seconds)
            .await
    }

    /// Explicit live-clock publication. The same borrowed clock covers every
    /// reservation, artifact and finalization transaction. Postcommit failure
    /// can mean durable progress; resolve with the original operation key.
    pub async fn publish_verified_checkpoint_with_clock(
        &self,
        idempotency_key: &str,
        publication: &VerifiedCompactionPublicationV1,
        retain_source_until_unix_seconds: u64,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<CompactionPublicationReceiptV2, CompactionCoordinatorErrorV2> {
        let mut clock = ClaimOperationClockV3::authority(authority_clock);
        clock.sample_seconds()?;
        self.inner
            .publish_verified_checkpoint_with_clock(
                idempotency_key,
                publication,
                retain_source_until_unix_seconds,
                &mut clock,
            )
            .await
    }

    /// Compatibility entry: one caller-supplied whole-second timestamp.
    /// Use the explicit-clock variant for live resampling after waits.
    pub async fn publish_verified_checkpoint(
        &self,
        idempotency_key: &str,
        publication: &VerifiedCompactionPublicationV1,
        retain_source_until_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<CompactionPublicationReceiptV2, CompactionCoordinatorErrorV2> {
        self.inner
            .publish_verified_checkpoint(
                idempotency_key,
                publication,
                retain_source_until_unix_seconds,
                now_unix_seconds,
            )
            .await
    }

    pub async fn read_current_checkpoint(
        &self,
        scope_id: &str,
        purpose_id: &str,
        now_unix_seconds: u64,
    ) -> Result<Option<VerifiedCompactionSelectionV2>, CompactionCoordinatorErrorV2> {
        self.inner
            .read_current_checkpoint(scope_id, purpose_id, now_unix_seconds)
            .await
    }

    pub async fn recover_current_checkpoint(
        &self,
        scope_id: &str,
        purpose_id: &str,
        now_unix_seconds: u64,
    ) -> Result<Option<VerifiedCompactionSelectionV2>, CompactionCoordinatorErrorV2> {
        self.inner
            .recover_current_checkpoint(scope_id, purpose_id, now_unix_seconds)
            .await
    }

    /// Prepare a current-source read using the caller's explicit clock.
    pub async fn prepare_current_source_use<'a>(
        &self,
        scope_id: &str,
        purpose_id: &str,
        authority_clock: &'a dyn AuthorityClock,
    ) -> Result<Option<CurrentSourceUsePreparationV1<'a>>, CurrentSourceValidatedRecoveryErrorV1>
    {
        self.inner
            .prepare_current_source_use(scope_id, purpose_id, authority_clock)
            .await
    }

    pub async fn finish_current_source_use(
        &self,
        prepared: CurrentSourceUsePreparationV1<'_>,
        receipt: CurrentSourceUseReceiptV1,
    ) -> Result<CurrentSourceValidatedSelectionV1, CurrentSourceValidatedRecoveryErrorV1> {
        self.inner
            .finish_current_source_use(prepared, receipt)
            .await
    }

    pub async fn recover_current_checkpoint_validated(
        &self,
        scope_id: &str,
        purpose_id: &str,
        authority_clock: &dyn AuthorityClock,
        validator: &dyn CurrentSourceUseValidatorV1,
    ) -> Result<Option<CurrentSourceValidatedSelectionV1>, CurrentSourceValidatedRecoveryErrorV1>
    {
        self.inner
            .recover_current_checkpoint_validated(scope_id, purpose_id, authority_clock, validator)
            .await
    }

    /// Query the exact original operation without granting current payload use.
    /// This never rewrites an admission or its historical commit timestamp.
    pub async fn query_operation(
        &self,
        idempotency_key: &str,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<CompactionOperationStatusV1, CompactionCoordinatorErrorV2> {
        let mut clock = ClaimOperationClockV3::authority(authority_clock);
        clock.sample_seconds()?;
        self.inner
            .query_operation_with_clock(idempotency_key, &mut clock)
            .await
    }

    /// Recover one bounded page of original operation metadata.
    /// A returned quarantine flag is a continuing hold, not permission to use
    /// any payload or resume a quarantined owner.
    pub async fn reconcile_admissions_bounded(
        &self,
        limit: u32,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<CompactionAdmissionReconciliationSummaryV1, CompactionCoordinatorErrorV2> {
        let mut clock = ClaimOperationClockV3::authority(authority_clock);
        clock.sample_seconds()?;
        self.inner
            .reconcile_admissions_bounded_with_clock(limit, &mut clock)
            .await
    }

    /// Explicit startup recovery with the original 256-row limit per phase.
    /// This is not automatically invoked with a synthetic or system clock.
    /// Both phases commit their bounded metadata work before any retained
    /// quarantine makes the overall startup result fail closed.
    pub async fn reconcile_startup_with_clock(
        &self,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<CompactionRecoveryStartupSummaryV1, CompactionCoordinatorErrorV2> {
        let mut clock = ClaimOperationClockV3::authority(authority_clock);
        clock.sample_seconds()?;
        let claims = self
            .inner
            .reconcile_claims_bounded_with_clock(/*limit*/ 256, &mut clock)
            .await?;
        let admissions = self
            .inner
            .reconcile_admissions_bounded_with_clock(/*limit*/ 256, &mut clock)
            .await?;
        if claims.quarantine_present || claims.quarantine_pending || admissions.quarantine_present {
            return Err(CompactionCoordinatorErrorV2::Durable(
                DurableCompactionError::Corrupt(
                    "startup recovery retains a quarantined compaction operation".to_owned(),
                ),
            ));
        }
        Ok(CompactionRecoveryStartupSummaryV1 { claims, admissions })
    }

    /// Explicit live-clock revocation. The original event time remains part
    /// of the immutable digest; the supplied clock is the execution clock.
    pub async fn revoke_checkpoint_with_clock(
        &self,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<Digest32, CompactionCoordinatorErrorV2> {
        let mut clock = ClaimOperationClockV3::authority(authority_clock);
        clock.sample_seconds()?;
        self.inner
            .revoke_checkpoint_with_clock(
                checkpoint_digest,
                reason_digest,
                revoked_at_unix_seconds,
                &mut clock,
            )
            .await
    }

    /// Compatibility entry: one caller-supplied whole-second timestamp.
    /// Use the explicit-clock variant for live resampling after waits.
    pub async fn revoke_checkpoint(
        &self,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
    ) -> Result<Digest32, CompactionCoordinatorErrorV2> {
        self.inner
            .revoke_checkpoint(checkpoint_digest, reason_digest, revoked_at_unix_seconds)
            .await
    }

    /// Explicit live-clock release with the existing settlement, child and
    /// retention prerequisites and immutable known release timestamp.
    pub async fn release_source_retention_with_clock(
        &self,
        checkpoint_digest: Digest32,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        let mut clock = ClaimOperationClockV3::authority(authority_clock);
        clock.sample_seconds()?;
        self.inner
            .release_source_retention_with_clock(checkpoint_digest, &mut clock)
            .await
    }

    /// Compatibility entry: one caller-supplied whole-second timestamp.
    /// Use the explicit-clock variant for live resampling after waits.
    pub async fn release_source_retention(
        &self,
        checkpoint_digest: Digest32,
        now_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        self.inner
            .release_source_retention(checkpoint_digest, now_unix_seconds)
            .await
    }

    /// Claim with a named worker and the caller's explicit protected clock.
    /// The absolute deadline is never restarted after an await.
    pub async fn claim_next_outbox_for_worker(
        &self,
        request: CompactionOutboxClaimRequestV3<'_>,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<Option<DurableCompactionOutboxClaimV2>, CompactionCoordinatorErrorV2> {
        let mut clock = ClaimOperationClockV3::authority(authority_clock);
        clock.sample_seconds()?;
        self.inner
            .claim_next_outbox_for_worker_with_clock(request, &mut clock)
            .await
    }

    pub async fn complete_outbox_claim(
        &self,
        claim: &DurableCompactionOutboxClaimV2,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        let mut clock = ClaimOperationClockV3::authority(authority_clock);
        clock.sample_seconds()?;
        self.inner
            .complete_outbox_claim_with_clock(claim, &mut clock)
            .await
    }

    /// Returns actual write counts and retained-quarantine presence. This
    /// diagnostic result is not permission to resume a quarantined owner.
    pub async fn reconcile_claims_bounded(
        &self,
        limit: u32,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<CompactionClaimReconciliationSummaryV1, CompactionCoordinatorErrorV2> {
        let mut clock = ClaimOperationClockV3::authority(authority_clock);
        clock.sample_seconds()?;
        self.inner
            .reconcile_claims_bounded_with_clock(limit, &mut clock)
            .await
    }

    pub async fn claim_next_outbox(
        &self,
        now_unix_seconds: u64,
        claim_token: &str,
    ) -> Result<Option<DurableCompactionOutboxEventV1>, CompactionCoordinatorErrorV2> {
        self.inner
            .claim_next_outbox(now_unix_seconds, claim_token)
            .await
    }

    pub async fn complete_outbox(
        &self,
        event: &DurableCompactionOutboxEventV1,
        delivered_at_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        self.inner
            .complete_outbox(event, delivered_at_unix_seconds)
            .await
    }

    pub async fn reconcile_claims(
        &self,
        retry_at_unix_seconds: u64,
    ) -> Result<u64, CompactionCoordinatorErrorV2> {
        self.inner.reconcile_claims(retry_at_unix_seconds).await
    }

    pub async fn verify_integrity(
        &self,
        now_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        self.inner.verify_integrity(now_unix_seconds).await
    }
}

fn verify_supplied_manifest_chain(
    owner_id: &str,
    pinned_root_key: [u8; 32],
    manifest_chain: &[Vec<u8>],
    now_unix_seconds: u64,
) -> Result<VerifiedCompactionTrustRegistryV1, CompactionCoordinatorErrorV2> {
    if manifest_chain.is_empty() {
        return Err(CompactionCoordinatorErrorV2::Invalid(
            "at least one signed trust manifest is required",
        ));
    }
    let mut previous: Option<VerifiedCompactionTrustRegistryV1> = None;
    for manifest in manifest_chain {
        let registry = VerifiedCompactionTrustRegistryV1::verify(pinned_root_key, manifest)?;
        if registry.owner_id().as_str() != owner_id {
            return Err(CompactionCoordinatorErrorV2::Invalid(
                "signed manifest owner differs from the durable owner",
            ));
        }
        if let Some(prior) = &previous {
            registry.validate_successor_of(prior)?;
        } else if registry.manifest().sequence != 1
            || registry.manifest().predecessor_manifest_digest.is_some()
        {
            return Err(CompactionCoordinatorErrorV2::Invalid(
                "manifest chain must begin with the root generation",
            ));
        }
        previous = Some(registry);
    }
    let active = previous.ok_or(CompactionCoordinatorErrorV2::Invalid(
        "signed trust manifest chain is empty",
    ))?;
    active.validate_current_at(now_unix_seconds)?;
    Ok(active)
}

async fn verify_durable_manifest_preflight(
    pool: &SqlitePool,
    owner_id: &str,
    expected_manifest: Digest32,
    expected_root: Digest32,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let table_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_master
         WHERE type = 'table'
           AND name IN (
             'compaction_manifest_log_v2',
             'active_compaction_manifest_v2'
           )",
    )
    .fetch_one(pool)
    .await
    .map_err(sql_error)?;
    if table_count == 0 {
        return Ok(());
    }
    if table_count != 2 {
        return Err(manifest_corrupt(
            "durable manifest schema is only partially materialized",
        ));
    }
    let row = sqlx::query(
        "SELECT a.manifest_digest, m.root_key_digest
         FROM active_compaction_manifest_v2 AS a
         JOIN compaction_manifest_log_v2 AS m
           ON m.owner_id = a.owner_id
          AND m.manifest_digest = a.manifest_digest
         WHERE a.owner_id = ?",
    )
    .bind(owner_id)
    .fetch_optional(pool)
    .await
    .map_err(sql_error)?;
    let Some(row) = row else {
        return Ok(());
    };
    let manifest: String = row.try_get("manifest_digest").map_err(sql_error)?;
    let root: String = row.try_get("root_key_digest").map_err(sql_error)?;
    if manifest != expected_manifest.to_string() || root != expected_root.to_string() {
        return Err(manifest_conflict(
            "supplied manifest chain is stale, forked or bound to another root",
        ));
    }
    Ok(())
}

async fn open_pool(database_url: &str) -> Result<SqlitePool, CompactionCoordinatorErrorV2> {
    codex_state::SqliteConfig::open_durable_evidence_url(database_url)
        .await
        .map_err(sql_error)
}

fn sql_error(error: sqlx::Error) -> CompactionCoordinatorErrorV2 {
    CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Sql(error))
}

fn manifest_conflict(message: impl Into<String>) -> CompactionCoordinatorErrorV2 {
    CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Conflict(message.into()))
}

fn manifest_corrupt(message: impl Into<String>) -> CompactionCoordinatorErrorV2 {
    CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Corrupt(message.into()))
}
