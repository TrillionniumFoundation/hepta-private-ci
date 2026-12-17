//! Explicit signed recovery publication at the Agentd product-host boundary.

use std::sync::Arc;

use codex_hepta_cognitive_store::CognitiveRecoveryGrantProvider;
use codex_hepta_cognitive_store::CognitiveRecoveryPublication;
use codex_hepta_cognitive_store::CognitiveRecoveryRequirement;
use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
use codex_hepta_cognitive_store::ProductionAuthorityLease;
use codex_hepta_cognitive_store::ProductionAuthorityVerifier;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;

use super::AgentdFinalUseGrantProvider;
use super::AgentdProductionWriterHost;
use crate::AgentdConfig;
use crate::AgentdError;

struct RecoveryGrantAdapter<'a>(&'a dyn AgentdFinalUseGrantProvider);

impl CognitiveRecoveryGrantProvider for RecoveryGrantAdapter<'_> {
    fn signed_grant(&self, binding: &FinalUseBinding) -> Result<SignedFinalUseGrant, String> {
        self.0
            .signed_grant(binding)
            .map_err(|error| error.to_string())
    }
}

impl AgentdProductionWriterHost {
    /// Recover the exact retained cut with an externally signed, single-use
    /// grant bound to the actual fresh candidate. The same final-use owner
    /// fences coordinated revocation across final verification, pointer rename
    /// and directory fsync. The host must route that revocation through this
    /// owner; independently mutable verifier state is not covered by its lock.
    ///
    /// The provider is invoked after the candidate is known. Missing or invalid
    /// grants return an error; this entry never retries verifier-only recovery.
    /// No issuer key or default authority is created by Agentd or Memory.
    #[allow(clippy::too_many_arguments)]
    pub async fn open_with_recovery_guarded(
        config: &AgentdConfig,
        requirement: CognitiveRecoveryRequirement<'_>,
        authority: ProductionAuthorityLease,
        verifier: Arc<dyn ProductionAuthorityVerifier>,
        lease_id: impl Into<String>,
        lease_generation: u64,
        publication_owner: &FinalUseAuthority,
        grants: &dyn AgentdFinalUseGrantProvider,
    ) -> Result<Self, AgentdError> {
        let lease_id = lease_id.into();
        let spawn_generation = config.identity().spawn_generation;
        let verifier = config.retain_production_verifier(verifier);
        verifier
            .verify_sender_process_binding(
                &authority,
                &config.identity().agent_id,
                &lease_id,
                lease_generation,
                spawn_generation,
            )
            .map_err(AgentdError::GenerationFenced)?;
        let recovery_grants = RecoveryGrantAdapter(grants);
        let store = CognitiveStore::open_with_recovery_guarded(
            &config.identity().layout,
            requirement,
            &authority,
            verifier.as_ref(),
            CognitiveRecoveryPublication {
                authority: publication_owner,
                grants: &recovery_grants,
            },
        )
        .await
        .map_err(|error| {
            AgentdError::Protocol(format!("recover production cognitive store: {error}"))
        })?;
        Self::from_recovered_store(
            config,
            store,
            authority,
            verifier,
            lease_id,
            lease_generation,
        )
        .await
    }
}
