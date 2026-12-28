//! Read the bound protected Current without publication or dispatch.

use super::*;
use crate::cognitive_store::capture_recovery_anchor;

#[cfg(test)]
tokio::task_local! {
    pub(super) static PROTECTED_READ_SETTLEMENT_PAUSE:
        (Arc<tokio::sync::Notify>, Arc<tokio::sync::Notify>);
}

#[cfg(test)]
pub(super) async fn pause_observation_settlement() {
    if let Ok((arrived, release)) = PROTECTED_READ_SETTLEMENT_PAUSE.try_with(Clone::clone) {
        arrived.notify_one();
        release.notified().await;
    }
}

impl ProductionDurableWriter {
    pub async fn observed_current_owner_receipt(
        &self,
    ) -> Result<crate::CognitiveCheckpointReceipt, ProductionWriterError> {
        self.require_protected_checkpoint_reader().await?;
        let attempt = self.store.commit_gate.transition_attempt();
        let mut transaction = self
            .store
            .begin_checkpoint_barrier()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let settlement = attempt;
        let observed = self
            .observe_bound_current_transaction(&mut transaction)
            .await;
        #[cfg(test)]
        if observed.is_ok() {
            pause_observation_settlement().await;
        }
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        settlement.acknowledge();
        let observed = observed?;
        self.require_protected_checkpoint_reader().await?;
        self.retirement_live_check()?;
        Ok(observed)
    }

    pub(super) async fn require_protected_checkpoint_reader(
        &self,
    ) -> Result<(), ProductionWriterError> {
        self.retirement_live_check()?;
        if !self.store.commit_gate.is_managed() {
            return Err(ProductionWriterError::Durability(
                "checkpoint observation requires the original protected owner".into(),
            ));
        }
        if self.store.commit_gate.is_fenced() {
            return Err(ProductionWriterError::CheckpointFenced);
        }
        self.verify_readonly_authority().await?;
        if self.store.commit_gate.is_fenced() {
            return Err(ProductionWriterError::CheckpointFenced);
        }
        Ok(())
    }

    pub(super) async fn observe_bound_current_transaction(
        &self,
        transaction: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    ) -> Result<crate::CognitiveCheckpointReceipt, ProductionWriterError> {
        self.lease.require_current_transaction(transaction).await?;
        self.lease
            .verify_current_in_transaction(transaction)
            .await?;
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
