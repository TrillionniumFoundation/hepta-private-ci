//! Read-only recovery of an operation owned by the existing writer.
use super::ProductionDurableWriter;
use super::ProductionWriterError;
use crate::LocalOutcomeState;
use codex_hepta_operations::OperationIntentV1;

/// Exact original operation and payload, verified against its immutable event
/// and outbox pair. This is observation, not a dispatch permission or receipt.
pub struct ProductionRetainedOperation {
    pub operation: OperationIntentV1,
    pub topic: String,
    pub payload_json: String,
    pub state: LocalOutcomeState,
}

impl ProductionDurableWriter {
    pub async fn retained_operation(
        &self,
        operation_id: &str,
    ) -> Result<Option<ProductionRetainedOperation>, ProductionWriterError> {
        if self.live_verifier.is_none() {
            return Err(ProductionWriterError::LiveVerifierRequired);
        }
        self.verify_observation_authority().await?;
        let result = self.lease.retained_operation(operation_id).await?;
        self.verify_observation_authority().await?;
        Ok(result)
    }

    /// Observe the original live authority, durability profile and current lease
    /// head without checking out a managed writer connection. This read path
    /// changes no Current/Dirty state and never reopens a permanent fence.
    /// Legacy stores keep their original pool and optional verifier semantics.
    pub(super) async fn verify_observation_authority(&self) -> Result<(), ProductionWriterError> {
        self.verify_observation_live_authority()?;
        let mut transaction = self
            .store
            .observation_pool()
            .begin()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let journal_mode: String = sqlx::query_scalar(/*sql*/ "PRAGMA journal_mode")
            .fetch_one(&mut *transaction)
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let synchronous: i64 = sqlx::query_scalar(/*sql*/ "PRAGMA synchronous")
            .fetch_one(&mut *transaction)
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        if !journal_mode.eq_ignore_ascii_case(super::PRODUCTION_DURABLE_WRITER_JOURNAL_MODE)
            || synchronous != super::PRODUCTION_DURABLE_WRITER_SYNCHRONOUS_FULL
        {
            return Err(ProductionWriterError::Durability(format!(
                "required journal_mode=WAL and synchronous=FULL, observed mode={journal_mode:?} synchronous={synchronous}"
            )));
        }
        // Preserve the current head-only hot-path check. Whole event, outbox
        // and operation-chain audits remain on their existing open, recovery
        // and lifecycle paths; this helper adds no independent history.
        self.lease
            .verify_current_head_for_observation(&mut transaction)
            .await?;
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        self.verify_observation_live_authority()
    }

    pub(super) fn verify_observation_live_authority(&self) -> Result<(), ProductionWriterError> {
        self.authority
            .validate_for_agent(self.store.owner_agent_id())?;
        if let Some(verifier) = &self.live_verifier {
            verifier
                .verify(&self.authority, self.store.owner_agent_id())
                .map_err(ProductionWriterError::AuthorityRejected)?;
        }
        Ok(())
    }
}
