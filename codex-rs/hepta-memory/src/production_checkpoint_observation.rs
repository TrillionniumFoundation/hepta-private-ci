//! Read the bound protected Current without publication or dispatch.

use super::*;
use crate::cognitive_store::capture_recovery_anchor;

impl ProductionDurableWriter {
    pub async fn observed_current_owner_receipt(
        &self,
    ) -> Result<crate::CognitiveCheckpointReceipt, ProductionWriterError> {
        self.require_protected_checkpoint_reader().await?;
        let mut transaction = self
            .store
            .begin_checkpoint_barrier()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let observed = self
            .observe_bound_current_transaction(&mut transaction)
            .await?;
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        self.verify_authority().await?;
        Ok(observed)
    }

    async fn require_protected_checkpoint_reader(&self) -> Result<(), ProductionWriterError> {
        if self.live_verifier.is_none() {
            return Err(ProductionWriterError::LiveVerifierRequired);
        }
        self.verify_authority().await?;
        if !self.store.commit_gate.is_managed() {
            return Err(ProductionWriterError::Durability(
                "checkpoint observation requires the original protected owner".into(),
            ));
        }
        if self.store.commit_gate.is_fenced() {
            return Err(ProductionWriterError::CheckpointFenced);
        }
        Ok(())
    }

    async fn observe_bound_current_transaction(
        &self,
        transaction: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    ) -> Result<crate::CognitiveCheckpointReceipt, ProductionWriterError> {
        self.lease.require_current_transaction(transaction).await?;
        let cut = capture_recovery_anchor(transaction, self.owner_agent_id())
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let publication = self.store.bound_owner_publication().ok_or_else(|| {
            ProductionWriterError::Durability(
                "protected checkpoint observation has no bound coordinator".into(),
            )
        })?;
        self.retirement_live_check()?;
        let observed =
            tokio::time::timeout(publication.deadline(), publication.observe_current(&cut))
                .await
                .map_err(|_| ProductionWriterError::CheckpointFenced)?
                .map_err(|_| ProductionWriterError::CheckpointFenced)?;
        self.retirement_live_check()?;
        if self.store.commit_gate.is_fenced() {
            return Err(ProductionWriterError::CheckpointFenced);
        }
        Ok(observed)
    }
}
