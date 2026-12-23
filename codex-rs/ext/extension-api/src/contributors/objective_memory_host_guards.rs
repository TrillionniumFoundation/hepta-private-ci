use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;

use codex_api::EncodedRequestBodyObserver;
use codex_api::EncodedRequestTerminal;

use super::super::EphemeralModelInputFinalUseBinding;
use super::super::EphemeralModelInputFinalUseGuard;
use super::super::ModelProviderPolicyFuture;
use super::TurnClaim;

pub(super) struct ScopeGuard {
    pub(super) claim: Arc<TurnClaim>,
    pub(super) guard: Box<dyn EphemeralModelInputFinalUseGuard>,
}

impl EphemeralModelInputFinalUseGuard for ScopeGuard {
    fn revalidate(self: Box<Self>) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            let Self { claim, guard } = *self;
            claim.require_bound_current()?;
            guard.revalidate().await?;
            claim.require_bound_current()?;
            Ok(())
        })
    }

    fn revalidate_for_provider_attempt(
        self: Box<Self>,
        binding: EphemeralModelInputFinalUseBinding,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            let Self { claim, guard } = *self;
            claim.require_bound_current()?;
            if binding.thread_id.as_str() != claim.scope.0.as_str()
                || binding.turn_id.as_str() != claim.scope.1.as_str()
            {
                return Err(super::scope_error(
                    "finalized provider binding differs from the original turn scope",
                ));
            }
            guard.revalidate_for_provider_attempt(binding).await?;
            claim.require_bound_current()?;
            Ok(())
        })
    }
}

pub(super) struct ScopeObserver {
    pub(super) claim: Arc<TurnClaim>,
    pub(super) observer: Arc<dyn EncodedRequestBodyObserver>,
}

impl std::fmt::Debug for ScopeObserver {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("ScopeObserver")
            .finish_non_exhaustive()
    }
}

impl EncodedRequestBodyObserver for ScopeObserver {
    fn observe_encoded_body<'a>(
        &'a self,
        body: &'a [u8],
    ) -> Pin<Box<dyn Future<Output = Result<(), String>> + Send + 'a>> {
        Box::pin(async move {
            self.claim
                .require_bound_current()
                .map_err(scope_error_text)?;
            self.observer.observe_encoded_body(body).await?;
            self.claim
                .require_bound_current()
                .map_err(scope_error_text)?;
            Ok(())
        })
    }

    fn observe_terminal<'a>(
        &'a self,
        terminal: EncodedRequestTerminal,
    ) -> Pin<Box<dyn Future<Output = Result<(), String>> + Send + 'a>> {
        // Withdrawal must not suppress an actual dispatched attempt's result.
        self.observer.observe_terminal(terminal)
    }
}

fn scope_error_text(error: super::ModelProviderPolicyError) -> String {
    format!("{}: {}", error.reason_code(), error.detail())
}
