//! This target is private: the independent capability can only enter it through
//! the existing durable effect-entry fence and a verified FinalUse signature.

use super::super::FinalUseProductionOutboxTarget;
use super::super::ProductionDispatchFuture;
use super::super::ProductionDispatchRequest;
use super::super::ProductionOutboxTarget;
use super::super::ProductionTargetOutcome;
use super::super::replay_grant_effect::append_effect_tx;
use super::*;

pub(super) struct ReplayGrantTarget {
    pub(super) writer: Arc<ProductionDurableWriter>,
    pub(super) final_use_grant_sha256: Sha256Digest,
    #[cfg(test)]
    pub(super) checkout_pause: Option<Arc<ReplayCheckoutPause>>,
}

#[cfg(test)]
pub(super) struct ReplayCheckoutPause {
    pub(super) verified: tokio::sync::Notify,
    pub(super) release: tokio::sync::Notify,
    pub(super) pending: tokio::sync::Notify,
}

pub(super) async fn validate_current(
    writer: &ProductionDurableWriter,
    tx: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    proposal: &ReplayGrantProposalV1,
) -> Result<(), ProductionReplayGrantError> {
    let request = proposal.request()?;
    let now = i64::try_from(super::super::now_unix_seconds()?).map_err(unavailable)?;
    let memory = writer
        .store
        .latest_memory_tx(tx, &owner_access(writer, proposal)?, &request.memory_id)
        .await?;
    if proposal.owner_agent_id != *writer.owner_agent_id()
        || memory.id.revision != proposal.memory_revision
        || memory.content_sha256 != proposal.content_sha256
        || memory.scope != proposal.source_scope()?
        || !crate::shared_experience::valid_memory(&memory, now)
        || request.expires_at_unix_seconds <= now
        || request.expires_at_unix_seconds.saturating_sub(now)
            > crate::shared_experience::MAX_LIFETIME_SECONDS
    {
        return Err(CognitiveStoreError::Conflict(
            "Replay source or policy lifetime is not current".into(),
        )
        .into());
    }
    let policy_id = crate::shared_experience::policy_id(writer.owner_agent_id(), &request)?;
    let previous: i64 = sqlx::query_scalar(
        "SELECT COALESCE(MAX(revision),0) FROM shared_experience_use_events WHERE policy_id=?",
    )
    .bind(policy_id.as_str())
    .fetch_one(&mut **tx)
    .await
    .map_err(unavailable)?;
    if u64::try_from(previous).ok() != Some(proposal.expected_policy_revision) {
        return Err(CognitiveStoreError::Conflict(
            "Replay operation requires a fresh exact policy predecessor".into(),
        )
        .into());
    }
    Ok(())
}

impl ReplayGrantTarget {
    async fn apply(
        &self,
        request: ProductionDispatchRequest,
    ) -> Result<String, ProductionReplayGrantError> {
        self.writer.verify_current_authority().await?;
        let proposal = decode_request(&self.writer, &request)?;
        #[cfg(test)]
        if let Some(pause) = &self.checkout_pause {
            pause.verified.notify_one();
            pause.release.notified().await;
        }
        // Fence cancellation before either checkout or settlement can release
        // the actual SQLite transaction without its acknowledgement.
        let acquisition_guard = self.writer.store.commit_gate.transition_attempt();
        let mut acquisition = Box::pin(self.writer.store.begin_write_transaction());
        let acquisition_attempt = acquisition_guard;
        #[cfg(test)]
        let mut tx = if let Some(pause) = &self.checkout_pause {
            std::future::poll_fn(|context| {
                let polled = std::future::Future::poll(acquisition.as_mut(), context);
                if polled.is_pending() {
                    pause.pending.notify_one();
                }
                polled
            })
            .await?
        } else {
            acquisition.as_mut().await?
        };
        #[cfg(not(test))]
        let mut tx = acquisition.as_mut().await?;
        drop(acquisition);
        let settlement = acquisition_attempt;
        let result: Result<String, ProductionReplayGrantError> = async {
            self.writer
                .lease
                .verify_current_in_transaction(&mut tx)
                .await
                .map_err(ProductionWriterError::from)?;
            validate_current(&self.writer, &mut tx, &proposal).await?;
            let policy = self
                .writer
                .store
                .grant_shared_experience_tx(
                    &mut tx,
                    &owner_access(&self.writer, &proposal)?,
                    &proposal.request()?,
                    proposal.expected_policy_revision,
                )
                .await?;
            let effect = append_effect_tx(
                &self.writer,
                &mut tx,
                &request,
                &policy,
                &self.final_use_grant_sha256,
            )
            .await?;
            let json = serde_json::to_string(&effect).map_err(unavailable)?;
            self.writer
                .lease
                .apply_in_transaction(&mut tx, request.occurrence_key, json.clone())
                .await
                .map_err(ProductionWriterError::from)?;
            Ok(json)
        }
        .await;
        match result {
            Ok(json) => {
                let mut pending = Box::pin(tx.commit());
                let commit_attempt = settlement;
                pending.as_mut().await.map_err(unavailable)?;
                commit_attempt.acknowledge();
                Ok(json)
            }
            Err(error) => {
                let mut pending = Box::pin(tx.rollback());
                let rollback_attempt = settlement;
                pending.as_mut().await.map_err(unavailable)?;
                rollback_attempt.acknowledge();
                Err(error)
            }
        }
    }
}

impl ProductionOutboxTarget for ReplayGrantTarget {
    fn dispatch<'a>(&'a self, request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        Box::pin(async move {
            match self.apply(request).await {
                Ok(receipt) => ProductionTargetOutcome::Committed { receipt },
                // In particular a lost SQLite COMMIT acknowledgement is never
                // converted into permission to consume another nonce or grant.
                Err(error) => ProductionTargetOutcome::Indeterminate {
                    reason: error.to_string(),
                },
            }
        })
    }
}

impl FinalUseProductionOutboxTarget for ReplayGrantTarget {
    fn destination_id(&self) -> &str {
        DESTINATION
    }
}
