//! Final request observation and terminal settlement share one admitted lease.
//!
//! The short storage lock never crosses an await. An observation owns the
//! actual lease until its future completes or is dropped; its guard returns
//! that same lease before releasing the operation permit.

use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::PoisonError;

use codex_api::EncodedRequestBodyObserver;
use codex_api::RequestDispatchMetadata;
use codex_extension_api::ModelProviderAttemptLease;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderTerminal;
use futures::future::BoxFuture;
use tokio::sync::Semaphore;
use tokio::sync::SemaphorePermit;

pub(super) struct SharedAttemptLease {
    lease: Mutex<Option<Box<dyn ModelProviderAttemptLease>>>,
    operation: Semaphore,
}

struct ObservingLease<'a> {
    shared: &'a SharedAttemptLease,
    lease: Option<Box<dyn ModelProviderAttemptLease>>,
    _operation: SemaphorePermit<'a>,
}

impl Drop for ObservingLease<'_> {
    fn drop(&mut self) {
        if let Some(lease) = self.lease.take() {
            *self
                .shared
                .lease
                .lock()
                .unwrap_or_else(PoisonError::into_inner) = Some(lease);
        }
    }
}

impl SharedAttemptLease {
    pub(super) fn new(
        lease: Box<dyn ModelProviderAttemptLease>,
        dispatch: &RequestDispatchMetadata,
    ) -> Arc<Self> {
        let requires_observation = lease.requires_final_request_observation();
        let shared = Arc::new(Self {
            lease: Mutex::new(Some(lease)),
            operation: Semaphore::new(/*permits*/ 1),
        });
        if requires_observation {
            dispatch.require_final_request_observation();
            if dispatch
                .install_final_request_observer(Arc::new(LeaseFinalRequestObserver {
                    lease: Arc::clone(&shared),
                }))
                .is_err()
            {
                // RequestDispatchMetadata retains this conflict and rejects the
                // physical send. The supervisor must still settle this lease.
                tracing::warn!(
                    reason_code = "native_final_request_observer_conflict",
                    "provider final-request observer installation failed"
                );
            }
        }
        shared
    }

    fn take_lease(&self) -> Option<Box<dyn ModelProviderAttemptLease>> {
        self.lease
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .take()
    }

    pub(super) async fn finish(
        &self,
        terminal: ModelProviderTerminal,
    ) -> Result<(), ModelProviderPolicyError> {
        let operation = self
            .operation
            .acquire()
            .await
            .map_err(|_| owner_stopped_error())?;
        let lease = self.take_lease().ok_or_else(owner_stopped_error)?;
        drop(operation);
        lease.finish(terminal).await
    }
}

struct LeaseFinalRequestObserver {
    lease: Arc<SharedAttemptLease>,
}

impl fmt::Debug for LeaseFinalRequestObserver {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("LeaseFinalRequestObserver")
            .finish_non_exhaustive()
    }
}

impl EncodedRequestBodyObserver for LeaseFinalRequestObserver {
    fn observe_encoded_body<'a>(&'a self, body: &'a [u8]) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            let operation = self
                .lease
                .operation
                .acquire()
                .await
                .map_err(|_| "provider attempt owner stopped before observation".to_owned())?;
            let observing = ObservingLease {
                shared: &self.lease,
                lease: self.lease.take_lease(),
                _operation: operation,
            };
            let observation = {
                let Some(lease) = observing.lease.as_ref() else {
                    return Err("provider attempt lease already consumed".to_owned());
                };
                lease.observe_final_request(body)
            };
            observation
                .await
                .map_err(|_| "provider final-request observation rejected".to_owned())
        })
    }
}

fn owner_stopped_error() -> ModelProviderPolicyError {
    ModelProviderPolicyError::new(
        "native_provider_attempt_owner_stopped",
        "provider attempt terminal owner stopped before acknowledging completion",
    )
}
