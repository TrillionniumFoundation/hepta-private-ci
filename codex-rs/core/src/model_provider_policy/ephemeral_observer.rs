use std::sync::Arc;

use codex_api::EncodedRequestBodyObserver;
use codex_api::EncodedRequestTerminal;
use futures::future::BoxFuture;

/// Carry a proposal's required observer through the existing exact-byte seam.
/// The same attempt-local composition receives the terminal observation.
pub(crate) fn compose_ephemeral_body_observer(
    existing: Option<Arc<dyn EncodedRequestBodyObserver>>,
    required: Arc<dyn EncodedRequestBodyObserver>,
) -> Arc<dyn EncodedRequestBodyObserver> {
    match existing {
        Some(existing) if !Arc::ptr_eq(&existing, &required) => {
            Arc::new(ComposedObserver { existing, required })
        }
        _ => required,
    }
}

#[derive(Debug)]
struct ComposedObserver {
    existing: Arc<dyn EncodedRequestBodyObserver>,
    required: Arc<dyn EncodedRequestBodyObserver>,
}

impl EncodedRequestBodyObserver for ComposedObserver {
    fn observe_encoded_body<'a>(&'a self, body: &'a [u8]) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            self.existing.observe_encoded_body(body).await?;
            // Keep the required source check closest to the transport boundary.
            self.required.observe_encoded_body(body).await
        })
    }

    fn observe_terminal<'a>(
        &'a self,
        terminal: EncodedRequestTerminal,
    ) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            // A failure in one domain must not discard the other's real terminal.
            let existing = self.existing.observe_terminal(terminal.clone()).await;
            let required = self.required.observe_terminal(terminal).await;
            existing.and(required)
        })
    }
}

#[cfg(test)]
#[path = "ephemeral_observer_tests.rs"]
mod tests;
