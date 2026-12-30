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
    // Keep the composed startup state off the caller's inline future.
    // Polling, admission, cancellation and owner closure stay on this task.
    Box::pin(run_composed_with_provider(
        config,
        arg0_paths,
        super::shutdown_signal(),
        /*memory_bootstrap*/ None,
        Some(provider),
    ))
    .await
}

pub(super) async fn run_composed_with_provider(
    config: AgentdConfig,
    arg0_paths: Arg0DispatchPaths,
    shutdown: impl Future<Output = Result<(), AgentdError>> + Send,
    memory_bootstrap: Option<MemoryRuntimeBootstrapV1>,
    borrowed_provider_auth_store: Option<BorrowedProviderAuthStore>,
) -> Result<(), AgentdError> {
    if let Some(provider) = &borrowed_provider_auth_store {
        provider.require_runtime_home(&config.identity().home_root)?;
    }
    // Governance uses this lineage even without evidence API or AuthBus flags.
    // Retain the same registered File until the admitted pool has closed.
    let evidence_owner = crate::evidence_runtime_owner::EvidenceRuntimeOwner::open(&config).await?;
    // Keep the composed startup future out of each caller's inline future state.
    // Its original admission and evidence-close sequence remain on this task.
    let result = Box::pin(super::run_with_admitted_evidence_store(
        config,
        arg0_paths,
        shutdown,
        memory_bootstrap,
        evidence_owner.store(),
        borrowed_provider_auth_store,
    ))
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
