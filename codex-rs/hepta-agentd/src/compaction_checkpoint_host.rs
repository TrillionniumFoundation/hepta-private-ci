//! Named Agentd product host for durable cognitive compaction checkpoints.
//!
//! The host composes the existing production writer owner with the canonical
//! compact.engine coordinator. It does not mint memory-write or compaction
//! authority and it never accepts a raw candidate, proof or trust key.

use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_compact_engine::durable_v2::CompactionPublicationReceiptV2;
use codex_hepta_compact_engine::durable_v2::CurrentSourceValidatedRecoveryErrorV1;
use codex_hepta_compact_engine::durable_v2::CurrentSourceValidatedSelectionV1;
use codex_hepta_compact_engine::durable_v2::DurableCompactionOutboxEventV1;
use codex_hepta_compact_engine::durable_v2::MemoryCheckpointCoordinatorV2;
use codex_hepta_compact_engine::durable_v2::VerifiedCompactionPublicationV1;
use codex_hepta_compact_engine::operational_contract::CurrentSourceUseValidatorV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_types::Digest32;
use tokio::sync::Semaphore;
use tokio::sync::SemaphorePermit;

use crate::AgentdError;
use crate::AgentdProductionWriterHost;

pub const AGENTD_COMPACTION_SCHEDULER_CALLER_V1: &str = "agentd.runtime.compaction-scheduler.v1";

#[derive(Clone)]
pub struct AgentdCompactionCheckpointHostV1 {
    production_writer: Arc<AgentdProductionWriterHost>,
    owner_id: String,
    coordinator: Arc<Mutex<Arc<MemoryCheckpointCoordinatorV2>>>,
    operation: Arc<Semaphore>,
}

impl AgentdCompactionCheckpointHostV1 {
    #[allow(clippy::too_many_arguments)]
    pub async fn open(
        production_writer: Arc<AgentdProductionWriterHost>,
        database_url: &str,
        pinned_root_key: [u8; 32],
        manifest_chain: &[Vec<u8>],
        lease_token: &str,
        lease_epoch: u64,
        lease_expires_at_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<Self, AgentdError> {
        production_writer
            .writer()
            .verify_current_authority()
            .await?;
        let owner_id = production_writer
            .writer()
            .owner_agent_id()
            .as_str()
            .to_string();
        let coordinator = MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
            database_url,
            &owner_id,
            pinned_root_key,
            manifest_chain,
            lease_token,
            lease_epoch,
            lease_expires_at_unix_seconds,
            now_unix_seconds,
        )
        .await
        .map_err(AgentdError::from)?;
        coordinator
            .verify_integrity(now_unix_seconds)
            .await
            .map_err(AgentdError::from)?;
        coordinator
            .reconcile_claims(now_unix_seconds)
            .await
            .map_err(AgentdError::from)?;
        production_writer
            .writer()
            .verify_current_authority()
            .await?;
        Ok(Self {
            production_writer,
            owner_id,
            coordinator: Arc::new(Mutex::new(Arc::new(coordinator))),
            operation: Arc::new(Semaphore::new(1)),
        })
    }

    #[must_use]
    pub fn owner_agent_id(&self) -> &str {
        &self.owner_id
    }

    // Serialize a complete host operation, then validate current authority after
    // the wait. The state mutex only protects the in-memory manifest snapshot.
    async fn checked_coordinator(
        &self,
    ) -> Result<(SemaphorePermit<'_>, Arc<MemoryCheckpointCoordinatorV2>), AgentdError> {
        let operation = self.operation.acquire().await.map_err(compaction_error)?;
        self.production_writer
            .writer()
            .verify_current_authority()
            .await?;
        let coordinator = self.coordinator.lock().map_err(compaction_error)?.clone();
        Ok((operation, coordinator))
    }

    pub async fn renew_owner_lease(
        &self,
        lease_expires_at_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<(), AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator().await?;
        coordinator
            .renew_lease(lease_expires_at_unix_seconds, now_unix_seconds)
            .await
            .map_err(AgentdError::from)
    }

    pub async fn install_successor_manifest(
        &self,
        manifest_bytes: &[u8],
        now_unix_seconds: u64,
    ) -> Result<Digest32, AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator().await?;
        let mut successor = (*coordinator).clone();
        let digest = successor
            .install_successor_manifest(manifest_bytes, now_unix_seconds)
            .await
            .map_err(AgentdError::from)?;
        *self.coordinator.lock().map_err(compaction_error)? = Arc::new(successor);
        Ok(digest)
    }

    pub async fn publish_checkpoint(
        &self,
        idempotency_key: &str,
        publication: &VerifiedCompactionPublicationV1,
        retain_source_until_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<CompactionPublicationReceiptV2, AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator().await?;
        coordinator
            .publish_verified_checkpoint(
                idempotency_key,
                publication,
                retain_source_until_unix_seconds,
                now_unix_seconds,
            )
            .await
            .map_err(AgentdError::from)
    }

    /// Return a payload only after explicit current-source admission.
    ///
    /// The existing complete-operation permit remains held across both
    /// external waits. The final transaction occurs after the writer-authority
    /// check, so it samples the same clock again before releasing the payload.
    pub async fn recover_current_checkpoint(
        &self,
        scope_id: &str,
        purpose_id: &str,
        authority_clock: &dyn AuthorityClock,
        validator: &dyn CurrentSourceUseValidatorV1,
    ) -> Result<Option<CurrentSourceValidatedSelectionV1>, AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator().await?;
        let Some(mut prepared) = coordinator
            .prepare_current_source_use(scope_id, purpose_id, authority_clock)
            .await?
        else {
            self.production_writer
                .writer()
                .verify_current_authority()
                .await?;
            return Ok(None);
        };
        let now = prepared.validation_time_unix_seconds()?;
        let receipt = validator
            .validate_current_use(prepared.binding(), now)
            .await
            .map_err(CurrentSourceValidatedRecoveryErrorV1::from)?;
        prepared.validate_receipt(&receipt)?;
        self.production_writer
            .writer()
            .verify_current_authority()
            .await?;
        coordinator
            .finish_current_source_use(prepared, receipt)
            .await
            .map(Some)
            .map_err(AgentdError::from)
    }

    pub async fn revoke_checkpoint(
        &self,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
    ) -> Result<Digest32, AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator().await?;
        coordinator
            .revoke_checkpoint(checkpoint_digest, reason_digest, revoked_at_unix_seconds)
            .await
            .map_err(AgentdError::from)
    }

    pub async fn release_source_retention(
        &self,
        checkpoint_digest: Digest32,
        now_unix_seconds: u64,
    ) -> Result<(), AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator().await?;
        coordinator
            .release_source_retention(checkpoint_digest, now_unix_seconds)
            .await
            .map_err(AgentdError::from)
    }

    pub async fn claim_next_publication_event(
        &self,
        now_unix_seconds: u64,
        claim_token: &str,
    ) -> Result<Option<DurableCompactionOutboxEventV1>, AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator().await?;
        coordinator
            .claim_next_outbox(now_unix_seconds, claim_token)
            .await
            .map_err(AgentdError::from)
    }

    pub async fn complete_publication_event(
        &self,
        event: &DurableCompactionOutboxEventV1,
        delivered_at_unix_seconds: u64,
    ) -> Result<(), AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator().await?;
        coordinator
            .complete_outbox(event, delivered_at_unix_seconds)
            .await
            .map_err(AgentdError::from)
    }

    pub async fn reconcile_startup(&self, now_unix_seconds: u64) -> Result<u64, AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator().await?;
        coordinator
            .verify_integrity(now_unix_seconds)
            .await
            .map_err(AgentdError::from)?;
        coordinator
            .reconcile_claims(now_unix_seconds)
            .await
            .map_err(AgentdError::from)
    }
}

fn compaction_error(error: impl std::fmt::Display) -> AgentdError {
    AgentdError::Protocol(format!(
        "compact.engine product boundary rejected the operation: {error}"
    ))
}
