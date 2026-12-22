//! Whole-owner publication and authenticated current-cut observation.

use super::*;
use crate::ObjectiveSenderWriterFence;
use crate::cognitive_store::capture_recovery_anchor;
use sqlx::Sqlite;
use sqlx::Transaction;

#[cfg(test)]
tokio::task_local! {
    // A test-only cut after the actual protected protocol ACK, while the actual
    // SQLite barrier is still held and before its rollback has settled.
    pub(super) static CURRENT_ACK_SETTLEMENT_PAUSE:
        (Arc<tokio::sync::Notify>, Arc<tokio::sync::Notify>);
}

impl ProductionDurableWriter {
    /// Acknowledge this original managed owner's exact current cut without
    /// sending an Objective or retiring native history. The same live authority,
    /// local lease and lock-only BEGIN IMMEDIATE barrier used by retirement
    /// remain mandatory. This adds no source event, grant or replacement owner.
    ///
    /// This acknowledges one cut at the original publication boundary; another
    /// authorized writer action may subsequently invalidate Current. Readback
    /// must independently observe the protected host's actual Current receipt.
    /// A lost/uncertain publication reply fences this writer in the existing
    /// bound coordinator. An unmanaged store cannot claim this acknowledgement.
    /// The preflight uses the original read-only pool, so repeating a Current
    /// readback does not acquire an ordinary writer checkout or request Dirty.
    /// Publication is acknowledged before the barrier is released. The final
    /// return check may reject a revoked caller without undoing that real ACK.
    pub async fn acknowledge_current(&self) -> Result<(), ProductionWriterError> {
        if !self.store.commit_gate.is_managed() {
            self.verify_authority().await?;
            return Err(ProductionWriterError::Durability(
                "Current acknowledgement requires the original bound protected owner".to_string(),
            ));
        }
        self.verify_readonly_authority().await?;
        let attempt = self.store.commit_gate.transition_attempt();
        let mut acquisition = Box::pin(self.store.begin_checkpoint_barrier());
        let acquisition_attempt = attempt;
        let mut transaction = acquisition
            .as_mut()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        drop(acquisition);
        let settlement = acquisition_attempt;
        let publication = self
            .acknowledge_bound_owner_transaction(&mut transaction)
            .await;
        #[cfg(test)]
        if publication.is_ok()
            && let Ok((arrived, release)) = CURRENT_ACK_SETTLEMENT_PAUSE.try_with(Clone::clone)
        {
            arrived.notify_one();
            release.notified().await;
        }
        let mut pending = Box::pin(transaction.rollback());
        let rollback_attempt = settlement;
        pending
            .as_mut()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        rollback_attempt.acknowledge();
        publication?;
        self.retirement_live_check()
    }

    /// Runs under the original lock-only BEGIN IMMEDIATE transaction, so publication
    /// and the following synchronous metadata retirement refer to one cut.
    pub(super) async fn acknowledge_bound_owner_transaction(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
    ) -> Result<(), ProductionWriterError> {
        let lease = self
            .lease
            .verify_current_in_transaction(transaction)
            .await?;
        if !self.store.commit_gate.is_managed() {
            return Ok(());
        }
        let attempt = self.store.commit_gate.checkpoint_attempt();
        let checkpoint = self.store.bound_owner_publication().ok_or_else(|| {
            ProductionWriterError::Durability(
                "managed owner has no bound publication capability".to_string(),
            )
        })?;
        let fence = ObjectiveSenderWriterFence {
            owner_agent_id: self.owner_agent_id().clone(),
            lease_id: self.lease_id().to_string(),
            lease_sha256: lease.lease_sha256,
            generation: self.generation(),
            authority_epoch: self.authority.authority_epoch,
            owner_epoch: self.authority.owner_epoch,
            authority_grant_digest: self.authority.grant_digest.clone(),
            fencing_token_digest: self.authority.fencing_token_digest()?,
            expires_at_unix_seconds: self.authority.lease_expires_at_unix_seconds,
        };
        let cut = capture_recovery_anchor(transaction, self.owner_agent_id())
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        self.retirement_live_check()?;
        let acknowledged =
            tokio::time::timeout(checkpoint.deadline(), checkpoint.acknowledge(&cut, &fence))
                .await
                .map_err(|_| ProductionWriterError::CheckpointFenced)?
                .map_err(|_| ProductionWriterError::CheckpointFenced)?;
        if acknowledged != cut {
            return Err(ProductionWriterError::CheckpointFenced);
        }
        self.retirement_live_check()?;
        attempt.acknowledge();
        Ok(())
    }

    pub(super) fn retirement_live_check(&self) -> Result<(), ProductionWriterError> {
        self.authority
            .validate_for_agent(self.store.owner_agent_id())?;
        self.live_verifier
            .as_ref()
            .ok_or(ProductionWriterError::LiveVerifierRequired)?
            .verify(&self.authority, self.store.owner_agent_id())
            .map_err(ProductionWriterError::AuthorityRejected)
    }

    /// Read the actual bound protected Current while holding the original
    /// lock-only SQLite barrier. No source event or protected head is changed.
    pub async fn observed_current_owner_receipt(
        &self,
    ) -> Result<crate::CognitiveCheckpointReceipt, ProductionWriterError> {
        self.require_protected_retirement_reader().await?;
        let attempt = self.store.commit_gate.transition_attempt();
        let mut acquisition = Box::pin(self.store.begin_checkpoint_barrier());
        let acquisition_attempt = attempt;
        let mut transaction = acquisition
            .as_mut()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        drop(acquisition);
        let settlement = acquisition_attempt;
        let observed = self
            .observe_bound_current_transaction(&mut transaction)
            .await;
        #[cfg(test)]
        if observed.is_ok() {
            checkpoint_observation::pause_observation_settlement().await;
        }
        let mut pending = Box::pin(transaction.rollback());
        let rollback_attempt = settlement;
        pending
            .as_mut()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        rollback_attempt.acknowledge();
        let observed = observed?;
        self.require_protected_retirement_reader().await?;
        Ok(observed)
    }

    pub(super) async fn require_protected_retirement_reader(
        &self,
    ) -> Result<(), ProductionWriterError> {
        self.retirement_live_check()?;
        if !self.store.commit_gate.is_managed() {
            return Err(ProductionWriterError::Durability(
                "retirement observation requires the original protected owner".into(),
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

    /// Validate the retained live owner and complete current lease chains
    /// through the original physical reader. This grants no mutation permission
    /// and does not change either the managed or permanent fence.
    pub(super) async fn verify_readonly_authority(&self) -> Result<(), ProductionWriterError> {
        self.retirement_live_check()?;
        // The existing authority helper checks out the coordinated writer pool,
        // which must invalidate Current. This observation checks the same
        // durability and the complete current lease chains through the bound
        // physical reader, without publishing or dirtying the owner.
        let mut transaction = self
            .store
            .observation_pool()
            .begin()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let journal_mode: String = sqlx::query_scalar("PRAGMA journal_mode")
            .fetch_one(&mut *transaction)
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let synchronous: i64 = sqlx::query_scalar("PRAGMA synchronous")
            .fetch_one(&mut *transaction)
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        if !journal_mode.eq_ignore_ascii_case(PRODUCTION_DURABLE_WRITER_JOURNAL_MODE)
            || synchronous != PRODUCTION_DURABLE_WRITER_SYNCHRONOUS_FULL
        {
            return Err(ProductionWriterError::Durability(format!(
                "required journal_mode=WAL and synchronous=FULL, observed mode={journal_mode:?} synchronous={synchronous}"
            )));
        }
        self.lease
            .verify_current_in_transaction(&mut transaction)
            .await?;
        transaction
            .rollback()
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        self.retirement_live_check()?;
        Ok(())
    }

    pub(super) async fn observe_bound_current_transaction(
        &self,
        transaction: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    ) -> Result<crate::CognitiveCheckpointReceipt, ProductionWriterError> {
        self.lease
            .verify_current_in_transaction(transaction)
            .await?;
        let cut = capture_recovery_anchor(transaction, self.owner_agent_id())
            .await
            .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        let publication = self.store.bound_owner_publication().ok_or_else(|| {
            ProductionWriterError::Durability(
                "protected retirement observation has no bound coordinator".into(),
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
