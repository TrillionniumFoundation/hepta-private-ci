//! Explicit provider custody enters the existing Agentd composition only.
//! This path does not prepare evidence, authorize recovery or select a different
//! runtime profile. Default and embedded-memory callers retain their old entry.

use std::future::Future;

use codex_app_server::BorrowedProviderAuthStore;
use codex_arg0::Arg0DispatchPaths;

use crate::AgentdConfig;
use crate::AgentdError;

use super::memory_bootstrap::MemoryRuntimeBootstrapV1;

/// Run the ordinary lifecycle with an independently validated provider store.
/// Recovery admission, generation fences, shutdown and owner closure all remain
/// on the same runtime path as `run`; the capability grants no learning writes.
pub async fn run_with_borrowed_provider_auth_store(
    config: AgentdConfig,
    arg0_paths: Arg0DispatchPaths,
    provider: BorrowedProviderAuthStore,
) -> Result<(), AgentdError> {
    run_composed_with_provider(
        config,
        arg0_paths,
        super::shutdown_signal(),
        /*memory_bootstrap*/ None,
        Some(provider),
    )
    .await
}

pub(super) async fn run_composed_with_provider(
    mut config: AgentdConfig,
    arg0_paths: Arg0DispatchPaths,
    shutdown: impl Future<Output = Result<(), AgentdError>> + Send,
    memory_bootstrap: Option<MemoryRuntimeBootstrapV1>,
    borrowed_provider_auth_store: Option<BorrowedProviderAuthStore>,
) -> Result<(), AgentdError> {
    let configured_provider = config.take_borrowed_provider_auth_store();
    let borrowed_provider_auth_store = match (borrowed_provider_auth_store, configured_provider) {
        (Some(_), Some(_)) => {
            return Err(AgentdError::Invalid(
                "provider auth store already configured".into(),
            ));
        }
        (Some(provider), None) | (None, Some(provider)) => Some(provider),
        (None, None) => None,
    };
    if let Some(provider) = &borrowed_provider_auth_store {
        provider.require_runtime_home(&config.identity().home_root)?;
    }
    // Governance uses this lineage even without evidence API or AuthBus flags.
    // Retain the same registered File until the admitted pool has closed.
    let evidence_owner = crate::evidence_runtime_owner::EvidenceRuntimeOwner::open(&config).await?;
    let result = super::run_with_admitted_evidence_store(
        config,
        arg0_paths,
        shutdown,
        memory_bootstrap,
        evidence_owner.store(),
        borrowed_provider_auth_store,
    )
    .await;
    let closed = evidence_owner.close().await;
    match (result, closed) {
        (Err(error), _) => Err(error),
        (Ok(()), closed) => closed,
    }
}

#[cfg(all(test, unix))]
#[path = "runtime_borrowed_provider_tests.rs"]
mod tests;
