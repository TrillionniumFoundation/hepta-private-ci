//! Product construction keeps recovery, checkpoint, read side and writer on
//! the same original SQLite owner. No writable store is accepted from callers.

use super::*;
use codex_hepta_memory::CognitiveCheckpointPhase;
use codex_hepta_memory::CognitiveCheckpointReceipt;
use codex_hepta_memory::CognitiveCheckpointTransport;
use codex_hepta_memory::CognitiveCheckpointWriterBinding;
use codex_hepta_memory::ProtectedCognitiveCheckpoint;

/// Authenticated independent Current observation and fixed protected peer.
/// The transport must not reconnect or substitute an in-process local echo.
pub struct AgentdProtectedCheckpointInputs<T> {
    pub transport: Arc<T>,
    pub current_receipt: CognitiveCheckpointReceipt,
    pub deadline: Duration,
}

impl AgentdProductionWriterHost {
    /// Recover the independently authenticated exact cut, bind the whole-owner
    /// protected checkpoint, then create the sole production writer. No writer
    /// or read-side clone exists before binding. The returned checkpoint must
    /// be reused for this host's original Objective sender.
    pub async fn open_with_protected_recovery<T: CognitiveCheckpointTransport + 'static>(
        config: &AgentdConfig,
        authority: ProductionAuthorityLease,
        verifier: Arc<dyn ProductionAuthorityVerifier>,
        lease_id: impl Into<String>,
        lease_generation: u64,
        checkpoint: AgentdProtectedCheckpointInputs<T>,
    ) -> Result<(Self, Arc<ProtectedCognitiveCheckpoint<T>>), AgentdError> {
        let lease_id = lease_id.into();
        // Keep the current config's original File and verifier through the
        // initial check, recovery awaits, checkpoint binding and writer creation.
        let verifier = config.retain_production_verifier(verifier);
        let binding = CognitiveCheckpointWriterBinding {
            lease_id: lease_id.clone(),
            generation: lease_generation,
            authority_epoch: authority.authority_epoch,
            owner_epoch: authority.owner_epoch,
            authority_grant_digest: authority.grant_digest.clone(),
            fencing_token_digest: authority.fencing_token_digest()?,
            expires_at_unix_seconds: authority.lease_expires_at_unix_seconds,
        };
        let receipt = checkpoint.current_receipt;
        if authority.agent_id != config.identity().agent_id
            || lease_generation == 0
            || receipt.head.owner_agent_id != authority.agent_id
            || receipt.head.writer_binding != binding
            || receipt.head.phase != CognitiveCheckpointPhase::Current
        {
            return Err(AgentdError::GenerationFenced(
                "protected Current does not bind this Agentd owner, authority and writer generation"
                    .to_string(),
            ));
        }
        verifier
            .verify_sender_process_binding(
                &authority,
                &config.identity().agent_id,
                &lease_id,
                lease_generation,
                config.identity().spawn_generation,
            )
            .map_err(AgentdError::GenerationFenced)?;
        let store = CognitiveStore::open_with_recovery(
            &config.identity().layout,
            CognitiveRecoveryRequirement::ExactCurrentCut(&receipt.head.last_current),
            &authority,
            verifier.as_ref(),
        )
        .await
        .map_err(|error| {
            AgentdError::Protocol(format!("recover protected cognitive store: {error}"))
        })?;
        let (store, checkpoint) = store
            .bind_protected_checkpoint(checkpoint.transport, receipt, checkpoint.deadline)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("bind protected cognitive checkpoint: {error}"))
            })?;
        let host = Self::from_recovered_store(
            config,
            store,
            authority,
            verifier,
            lease_id,
            lease_generation,
        )
        .await?;
        Ok((host, checkpoint))
    }

    /// Explicitly transition an independently authenticated original ARM
    /// cognitive lineage, or resume its retained completed Current image.
    ///
    /// This entry is selected explicitly by the caller. Ordinary protected
    /// recovery never falls back to it. Memory checks the original descriptor
    /// copy and lease chain, publishes through the fixed protected peer, and
    /// returns the already bound owner and its original coordinator.
    /// No caller-supplied local lease digest or writable store is accepted.
    pub async fn open_with_protected_legacy_transition<
        T: CognitiveCheckpointTransport + 'static,
    >(
        config: &AgentdConfig,
        authority: ProductionAuthorityLease,
        verifier: Arc<dyn ProductionAuthorityVerifier>,
        lease_id: impl Into<String>,
        lease_generation: u64,
        checkpoint: AgentdProtectedCheckpointInputs<T>,
    ) -> Result<(Self, Arc<ProtectedCognitiveCheckpoint<T>>), AgentdError> {
        let lease_id = lease_id.into();
        // Keep the current config's original File and verifier through the
        // initial check, recovery awaits, checkpoint binding and writer creation.
        let verifier = config.retain_production_verifier(verifier);
        let binding = CognitiveCheckpointWriterBinding {
            lease_id: lease_id.clone(),
            generation: lease_generation,
            authority_epoch: authority.authority_epoch,
            owner_epoch: authority.owner_epoch,
            authority_grant_digest: authority.grant_digest.clone(),
            fencing_token_digest: authority.fencing_token_digest()?,
            expires_at_unix_seconds: authority.lease_expires_at_unix_seconds,
        };
        let receipt = checkpoint.current_receipt;
        if authority.agent_id != config.identity().agent_id
            || lease_generation == 0
            || receipt.head.owner_agent_id != authority.agent_id
            || receipt.head.writer_binding != binding
            || receipt.head.phase != CognitiveCheckpointPhase::Current
        {
            return Err(AgentdError::GenerationFenced(
                "protected Current does not bind this Agentd owner, authority and writer generation"
                    .to_string(),
            ));
        }
        verifier
            .verify_sender_process_binding(
                &authority,
                &config.identity().agent_id,
                &lease_id,
                lease_generation,
                config.identity().spawn_generation,
            )
            .map_err(AgentdError::GenerationFenced)?;
        let (store, checkpoint) = CognitiveStore::open_with_legacy_transition(
            &config.identity().layout,
            &authority,
            verifier.clone(),
            config.identity().spawn_generation,
            checkpoint.transport,
            receipt,
            checkpoint.deadline,
        )
        .await
        .map_err(|error| {
            AgentdError::Protocol(format!(
                "transition protected legacy cognitive store: {error}"
            ))
        })?;
        let host = Self::from_recovered_store(
            config,
            store,
            authority,
            verifier,
            lease_id,
            lease_generation,
        )
        .await?;
        Ok((host, checkpoint))
    }
}
