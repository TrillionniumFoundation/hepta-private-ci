//! Explicit signed recovery publication at the Agentd product-host boundary.

use std::collections::BTreeMap;
use std::sync::Arc;

use codex_hepta_cognitive_store::CognitiveRecoveryGrantProvider;
use codex_hepta_cognitive_store::CognitiveRecoveryPublication;
use codex_hepta_cognitive_store::CognitiveRecoveryRequirement;
use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
use codex_hepta_cognitive_store::ProductionAuthorityLease;
use codex_hepta_cognitive_store::ProductionAuthorityVerifier;
use codex_hepta_cognitive_store::ProductionDurableWriter;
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
        Self::bind_recovered_store(store, authority, verifier, lease_id, lease_generation).await
    }

    pub(super) async fn bind_recovered_store(
        store: CognitiveStore,
        authority: ProductionAuthorityLease,
        verifier: Arc<dyn ProductionAuthorityVerifier>,
        lease_id: impl Into<String>,
        lease_generation: u64,
    ) -> Result<Self, AgentdError> {
        let runtime_store = store.clone();
        let writer = Arc::new(
            ProductionDurableWriter::open_with_live_verifier(
                store,
                authority,
                verifier,
                lease_id,
                lease_generation,
            )
            .await?,
        );
        let mutation = Arc::new(writer.cognitive_mutation_capability()?);
        Ok(Self {
            writer,
            cognitive_runtime: codex_hepta_memory::CognitiveRuntime::Available(Arc::new(
                runtime_store,
            )),
            mutation: Some(mutation),
            dispatchers: BTreeMap::new(),
            grants: None,
        })
    }
}
