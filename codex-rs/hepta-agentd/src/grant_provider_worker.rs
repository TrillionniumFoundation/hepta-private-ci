//! One outstanding blocking issuer request per original writer host.

use std::sync::Arc;

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;
use tokio::runtime::Handle;
use tokio::sync::OwnedSemaphorePermit;
use tokio::sync::Semaphore;

use crate::AgentdError;
use crate::AgentdFinalUseGrantProvider;

pub(crate) struct GrantProviderWorker {
    provider: Arc<dyn AgentdFinalUseGrantProvider>,
    gate: Arc<Semaphore>,
}

/// One pending admission to the original provider, without issuing a grant.
/// A failed or cancelled preflight drops this reservation. Once submitted,
/// the blocking closure retains the same permit until the provider returns.
pub(crate) struct GrantProviderReservation {
    runtime: Handle,
    provider: Arc<dyn AgentdFinalUseGrantProvider>,
    permit: OwnedSemaphorePermit,
}

impl GrantProviderWorker {
    pub(crate) fn new(provider: Arc<dyn AgentdFinalUseGrantProvider>) -> Self {
        Self {
            provider,
            gate: Arc::new(Semaphore::new(/*permits*/ 1)),
        }
    }

    pub(crate) fn reserve(&self) -> Result<GrantProviderReservation, AgentdError> {
        let runtime = Handle::try_current().map_err(|_| {
            AgentdError::Protocol("grant provider requires the Agentd runtime".to_string())
        })?;
        let permit = Arc::clone(&self.gate)
            .try_acquire_owned()
            .map_err(|_| AgentdError::Overloaded { retry_after_ms: 25 })?;
        Ok(GrantProviderReservation {
            runtime,
            provider: Arc::clone(&self.provider),
            permit,
        })
    }

    pub(crate) async fn signed_grant(
        &self,
        binding: &FinalUseBinding,
    ) -> Result<SignedFinalUseGrant, AgentdError> {
        self.reserve()?.signed_grant(binding).await
    }
}

impl GrantProviderReservation {
    pub(crate) async fn signed_grant(
        self,
        binding: &FinalUseBinding,
    ) -> Result<SignedFinalUseGrant, AgentdError> {
        let Self {
            runtime,
            provider,
            permit,
        } = self;
        let binding = binding.clone();
        runtime
            .spawn_blocking(move || {
                // Cancellation of the waiting future cannot release capacity while
                // the provider is still running, or authorize a replacement effect.
                let _permit = permit;
                provider.signed_grant(&binding)
            })
            .await
            .map_err(|_| AgentdError::Protocol("grant provider worker failed".to_string()))?
    }
}

#[cfg(test)]
#[path = "grant_provider_worker_tests.rs"]
mod tests;
