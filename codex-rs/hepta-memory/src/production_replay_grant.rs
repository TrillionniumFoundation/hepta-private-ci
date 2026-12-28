//! Explicit host composition, separate from ordinary Memory write authority.
//! A supplied FinalUseAuthority must already be trusted for this source owner.
//! This module neither establishes that issuer/user relationship nor creates
//! signing keys. Default hosts receive no capability. Historical effect data
//! does not replace current Memory policy checks at training/use boundaries.

use super::ProductionDurableWriter;
use super::ProductionFinalUseOutboxDispatcher;
use super::ProductionQueuedReceipt;
use super::ProductionWriterError;
use super::replay_grant_effect::ReplayGrantEffectReceiptV1;
use super::replay_grant_effect::read_effect_tx;
use super::replay_grant_profile::DESTINATION;
use super::replay_grant_profile::PROFILE;
use super::replay_grant_profile::ReplayGrantProposalV1;
use super::replay_grant_profile::decode_request;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStoreError;
use crate::LocalOutcomeState;
use crate::SharedExperienceGrantV1;
use crate::cognitive_store::unavailable;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::SignedFinalUseGrant;
use sqlx::Row;
use std::sync::Arc;

#[path = "production_replay_grant_target.rs"]
mod target;
use target::ReplayGrantTarget;

#[derive(Debug, thiserror::Error)]
pub enum ProductionReplayGrantError {
    #[error(transparent)]
    Writer(#[from] ProductionWriterError),
    #[error(transparent)]
    Store(#[from] CognitiveStoreError),
}

/// Only the explicitly configured host can compose this opaque capability.
/// Possession alone cannot grant Replay: dispatch also needs the exact signed
/// FinalUse grant. No target handle or raw CognitiveStore escapes this type.
pub struct ProductionReplayGrantCapability {
    writer: Arc<ProductionDurableWriter>,
    final_use: FinalUseAuthority,
}

/// Not Clone/Deserialize. Only a confirmed first preparation creates a ticket.
pub struct PreparedReplayGrantV1 {
    proposal: ReplayGrantProposalV1,
    binding: FinalUseBinding,
    queued: ProductionQueuedReceipt,
}

impl PreparedReplayGrantV1 {
    pub fn proposal(&self) -> &ReplayGrantProposalV1 {
        &self.proposal
    }
    pub fn binding(&self) -> &FinalUseBinding {
        &self.binding
    }
}

pub enum ReplayGrantPreparationV1 {
    New(PreparedReplayGrantV1),
    Existing(ReplayGrantReadbackV1),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ReplayGrantReadbackV1 {
    /// Even a generic journal Committed state cannot mint an effect witness.
    Unconfirmed {
        operation_id: String,
        journal_state: LocalOutcomeState,
    },
    /// Historical operation result, not proof that the policy is still usable.
    Committed {
        proposal: ReplayGrantProposalV1,
        effect: ReplayGrantEffectReceiptV1,
    },
}

impl ProductionDurableWriter {
    pub fn replay_grant_capability(
        self: &Arc<Self>,
        final_use: FinalUseAuthority,
    ) -> Result<ProductionReplayGrantCapability, ProductionWriterError> {
        if self.live_verifier.is_none() {
            return Err(ProductionWriterError::LiveVerifierRequired);
        }
        Ok(ProductionReplayGrantCapability {
            writer: Arc::clone(self),
            final_use,
        })
    }
}

impl ProductionReplayGrantCapability {
    /// Read actual owner/source bindings before any durable operation. Retain
    /// the complete proposal and operation_id before calling prepare; this key
    /// remains usable for readback if preparation acknowledgement is lost.
    pub async fn propose(
        &self,
        request: &SharedExperienceGrantV1,
        expected_policy_revision: u64,
    ) -> Result<ReplayGrantProposalV1, ProductionReplayGrantError> {
        self.writer.verify_current_authority().await?;
        Ok(
            ReplayGrantProposalV1::from_owner(&self.writer, request, expected_policy_revision)
                .await?,
        )
    }

    /// Reconstruct actual source metadata; caller-supplied owner/hash/scope
    /// substitutions cannot change the proposal that is durably admitted.
    /// Existing operations never receive a replacement dispatch ticket, even
    /// when still Queued. This deliberately does not recover unused consent.
    pub async fn prepare(
        &self,
        proposal: &ReplayGrantProposalV1,
    ) -> Result<ReplayGrantPreparationV1, ProductionReplayGrantError> {
        self.writer.verify_current_authority().await?;
        let request = proposal.request()?;
        if self
            .propose(&request, proposal.expected_policy_revision)
            .await?
            != *proposal
        {
            return Err(CognitiveStoreError::Conflict(
                "Replay proposal changed actual owner/source binding".into(),
            )
            .into());
        }
        let intent = proposal.intent()?;
        let id = intent.operation_id().as_str().to_string();
        let exists: bool = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM cognitive_operation_ledger WHERE operation_id=?)",
        )
        .bind(&id)
        .fetch_one(&self.writer.store.pool)
        .await
        .map_err(unavailable)?;
        if exists {
            return Ok(ReplayGrantPreparationV1::Existing(
                self.readback(&id).await?,
            ));
        }
        let mut tx = self.writer.store.pool.begin().await.map_err(unavailable)?;
        target::validate_current(&self.writer, &mut tx, proposal).await?;
        tx.commit().await.map_err(unavailable)?;
        let queued = self
            .writer
            .prepare_operation(
                intent,
                PROFILE,
                serde_json::to_string(proposal).map_err(unavailable)?,
            )
            .await?;
        if queued.replayed {
            return Ok(ReplayGrantPreparationV1::Existing(
                self.readback(&id).await?,
            ));
        }
        let binding = self.writer.final_use_binding(&queued, DESTINATION).await?;
        Ok(ReplayGrantPreparationV1::New(PreparedReplayGrantV1 {
            proposal: proposal.clone(),
            binding,
            queued,
        }))
    }

    /// Consume the first ticket. Neither failure nor unknown acknowledgement
    /// refunds its nonce or creates a retry ticket. Read back the same key.
    pub async fn dispatch(
        &self,
        prepared: PreparedReplayGrantV1,
        signed: &SignedFinalUseGrant,
    ) -> Result<ReplayGrantReadbackV1, ProductionReplayGrantError> {
        self.writer.verify_current_authority().await?;
        let id = prepared.queued.occurrence_key.clone();
        let target = Arc::new(ReplayGrantTarget {
            writer: Arc::clone(&self.writer),
            final_use_grant_sha256: Sha256Digest::for_bytes(
                &serde_json::to_vec(signed).map_err(unavailable)?,
            ),
            #[cfg(test)]
            checkout_pause: None,
        });
        let dispatcher = ProductionFinalUseOutboxDispatcher::attach(self.final_use.clone(), target);
        let dispatched = dispatcher
            .dispatch(&self.writer, signed, &prepared.binding, prepared.queued)
            .await;
        let observed = self.readback(&id).await?;
        if matches!(observed, ReplayGrantReadbackV1::Committed { .. }) {
            return Ok(observed);
        }
        dispatched?;
        Ok(observed)
    }

    /// Read only, without a nonce. The journal state and private effect/policy
    /// rows are checked in one SQLite snapshot, including after owner handoff.
    pub async fn readback(
        &self,
        operation_id: &str,
    ) -> Result<ReplayGrantReadbackV1, ProductionReplayGrantError> {
        self.writer.verify_current_authority().await?;
        let request = self
            .writer
            .reconciliation_request(operation_id, DESTINATION)
            .await?;
        let proposal = decode_request(&self.writer, &request)?;
        let mut tx = self.writer.store.pool.begin().await.map_err(unavailable)?;
        let state = self
            .writer
            .lease
            .status_in_transaction(&mut tx, operation_id)
            .await
            .map_err(ProductionWriterError::from)?;
        let Some(effect) = read_effect_tx(&self.writer.store, &mut tx, operation_id).await? else {
            tx.commit().await.map_err(unavailable)?;
            return Ok(ReplayGrantReadbackV1::Unconfirmed {
                operation_id: operation_id.into(),
                journal_state: state,
            });
        };
        let json = serde_json::to_string(&effect).map_err(unavailable)?;
        let terminal = sqlx::query("SELECT payload_json,payload_sha256 FROM cognitive_local_events WHERE lease_id=? AND occurrence_key=? AND event_kind='reconcile_committed'")
            .bind(&request.lease_id).bind(operation_id).fetch_optional(&mut *tx).await.map_err(unavailable)?;
        let terminal_matches = match terminal {
            Some(row) => {
                row.try_get::<String, _>("payload_json")
                    .map_err(unavailable)?
                    == json
                    && row
                        .try_get::<String, _>("payload_sha256")
                        .map_err(unavailable)?
                        == Sha256Digest::for_bytes(json.as_bytes()).as_str()
            }
            None => false,
        };
        let original = proposal.request()?;
        let policy_id =
            crate::shared_experience::policy_id(self.writer.owner_agent_id(), &original)?;
        let matches: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM shared_experience_use_events p JOIN memory_revisions m ON m.memory_id=p.memory_id AND m.revision=p.memory_revision WHERE p.policy_id=? AND p.revision=? AND p.revoked=0 AND p.purpose='replay' AND p.memory_id=? AND p.memory_revision=? AND p.content_sha256=? AND p.consumer_agent_id=? AND p.consumer_workspace_sha256=? AND p.parameter_scope=? AND p.artifact_consumer_id=? AND p.expires_at=? AND m.owner_agent_id=? AND m.content_sha256=p.content_sha256 AND m.scope_kind=? AND m.workspace_sha256 IS ?")
            .bind(effect.data.policy_id.as_str()).bind(i64::try_from(effect.data.policy_revision).map_err(unavailable)?)
            .bind(&proposal.memory_id).bind(i64::try_from(proposal.memory_revision).map_err(unavailable)?)
            .bind(proposal.content_sha256.as_str()).bind(proposal.consumer_agent_id.as_str()).bind(proposal.consumer_workspace_sha256.as_str())
            .bind(&proposal.parameter_scope).bind(proposal.artifact_consumer_id.as_str()).bind(proposal.policy_expires_at_unix_seconds)
            .bind(self.writer.owner_agent_id().as_str()).bind(&proposal.source_scope_kind).bind(proposal.source_workspace_sha256.as_ref().map(Sha256Digest::as_str))
            .fetch_one(&mut *tx).await.map_err(unavailable)?;
        if state != LocalOutcomeState::Committed
            || !terminal_matches
            || matches != 1
            || effect.data.policy_id != policy_id
            || effect.data.policy_revision != proposal.expected_policy_revision + 1
            || effect.data.payload_sha256 != request.payload_sha256
            || effect.data.operation_semantic_sha256 != request.operation_semantic_sha256
        {
            return Err(CognitiveStoreError::Corrupt(
                "Replay effect, original intent and journal disagree".into(),
            )
            .into());
        }
        tx.commit().await.map_err(unavailable)?;
        Ok(ReplayGrantReadbackV1::Committed { proposal, effect })
    }
}

pub(super) fn owner_access(
    writer: &ProductionDurableWriter,
    proposal: &ReplayGrantProposalV1,
) -> Result<CognitiveAccess, CognitiveStoreError> {
    Ok(match proposal.source_scope()? {
        CognitiveScope::AgentPrivate => {
            CognitiveAccess::agent_private(writer.owner_agent_id().clone())
        }
        CognitiveScope::WorkspacePrivate { workspace_sha256 } => {
            CognitiveAccess::workspace_private(writer.owner_agent_id().clone(), workspace_sha256)
        }
    })
}

#[cfg(test)]
#[path = "production_replay_grant_tests.rs"]
mod tests;
