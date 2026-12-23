use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;

use codex_api::EncodedRequestBodyObserver;
use codex_api::EncodedRequestTerminal;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::EphemeralModelInputFinalUseBinding;
use codex_extension_api::EphemeralModelInputFinalUseGuard;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::ExtensionData;
use codex_extension_api::ModelProviderPolicyFuture;

use super::Scope;
use super::unavailable;

pub(super) struct ScopedSource {
    pub(super) scope: Scope,
    pub(super) source: Arc<dyn EphemeralModelInputContributor>,
}

impl EphemeralModelInputContributor for ScopedSource {
    fn is_active(&self, thread: &ExtensionData, turn: &ExtensionData) -> bool {
        self.scope.require_live().is_ok() && self.source.is_active(thread, turn)
    }

    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        Box::pin(async move {
            self.scope.current_thread().await?;
            if input.thread_id != self.scope.thread_id.to_string()
                || input.cwd != self.scope.cwd.as_path()
            {
                return Err(unavailable(
                    "actual provider attempt differs from the observed App Server thread",
                ));
            }
            let proposal = self.source.contribute(input).await?.ok_or_else(|| {
                unavailable("required original Memory source returned no contribution")
            })?;
            self.scope.require_live()?;
            let observer_scope = self.scope.clone();
            proposal
                .map_required_attempt_gates(
                    |guard| {
                        Box::new(ScopeGuard {
                            scope: self.scope.clone(),
                            guard,
                        })
                    },
                    |observer| {
                        Arc::new(ScopeObserver {
                            scope: observer_scope,
                            observer,
                        })
                    },
                )
                .map(Some)
        })
    }
}

struct ScopeGuard {
    scope: Scope,
    guard: Box<dyn EphemeralModelInputFinalUseGuard>,
}

impl EphemeralModelInputFinalUseGuard for ScopeGuard {
    fn revalidate(self: Box<Self>) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            self.scope.current_thread().await?;
            self.guard.revalidate().await?;
            self.scope.require_live()
        })
    }

    fn revalidate_for_provider_attempt(
        self: Box<Self>,
        binding: EphemeralModelInputFinalUseBinding,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            self.scope.current_thread().await?;
            if binding.thread_id != self.scope.thread_id.to_string() {
                return Err(unavailable("actual finalized provider thread differs"));
            }
            self.guard.revalidate_for_provider_attempt(binding).await?;
            self.scope.require_live()
        })
    }
}

struct ScopeObserver {
    scope: Scope,
    observer: Arc<dyn EncodedRequestBodyObserver>,
}

impl std::fmt::Debug for ScopeObserver {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("ObjectiveTurnScopeObserver")
            .finish_non_exhaustive()
    }
}

impl EncodedRequestBodyObserver for ScopeObserver {
    fn observe_encoded_body<'a>(
        &'a self,
        body: &'a [u8],
    ) -> Pin<Box<dyn Future<Output = Result<(), String>> + Send + 'a>> {
        Box::pin(async move {
            self.scope
                .current_thread()
                .await
                .map_err(|error| error.detail().to_owned())?;
            self.observer.observe_encoded_body(body).await?;
            // Synchronous ownership only after the original Memory observer;
            // no new await separates its final source/CURRENT check from use.
            self.scope
                .require_live()
                .map_err(|error| error.detail().to_owned())
        })
    }

    fn observe_terminal<'a>(
        &'a self,
        terminal: EncodedRequestTerminal,
    ) -> Pin<Box<dyn Future<Output = Result<(), String>> + Send + 'a>> {
        // An actual already-dispatched result remains evidence after shutdown.
        self.observer.observe_terminal(terminal)
    }
}
