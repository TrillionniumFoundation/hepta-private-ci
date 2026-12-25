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
use tokio::sync::mpsc;
use tokio::sync::oneshot;

const OWNER_DROPPED_BEFORE_DISPATCH: &str = "model_provider_policy_owner_dropped_before_dispatch";
const OWNER_DROPPED_AFTER_DISPATCH: &str = "model_provider_policy_owner_dropped_after_dispatch";

struct SharedAttemptLease {
    lease: Mutex<Option<Box<dyn ModelProviderAttemptLease>>>,
    operation: Semaphore,
}

// An observation owns the lease while awaiting contributor work. The short
// storage lock is never held across an await. Returning the lease before the
// operation permit is released also makes observation cancellation safe.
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
    fn new(lease: Box<dyn ModelProviderAttemptLease>) -> Self {
        Self {
            lease: Mutex::new(Some(lease)),
            operation: Semaphore::new(/*permits*/ 1),
        }
    }

    fn take_lease(&self) -> Option<Box<dyn ModelProviderAttemptLease>> {
        self.lease
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .take()
    }

    async fn finish(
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
            let operation = self.lease.operation.acquire().await.map_err(|_| {
                "provider attempt lease owner stopped before observation".to_owned()
            })?;
            let observing = ObservingLease {
                shared: &self.lease,
                lease: self.lease.take_lease(),
                _operation: operation,
            };
            let observation = {
                let Some(lease) = observing.lease.as_ref() else {
                    return Err(
                        "provider attempt lease was consumed before final request observation"
                            .to_owned(),
                    );
                };
                lease.observe_final_request(body)
            };
            observation
                .await
                .map_err(|error| format!("{}: {}", error.reason_code(), error.detail()))
        })
    }
}

/// Cancellation-safe terminal owner for one admitted physical provider send.
///
/// A detached supervisor owns the policy lease. Dropping this handle closes
/// its command channel and forces exactly one fallback terminal based on the
/// shared dispatch witness; no `Drop` implementation spawns new async work.
#[must_use = "an admitted provider attempt must retain its terminal owner"]
pub(crate) struct ProviderAttemptOwner {
    commands: OwnerCommands,
}

impl ProviderAttemptOwner {
    pub(crate) fn new(
        lease: Box<dyn ModelProviderAttemptLease>,
        dispatch_metadata: RequestDispatchMetadata,
    ) -> Self {
        let requires_final_request_observation = lease.requires_final_request_observation();
        let lease = Arc::new(SharedAttemptLease::new(lease));
        if requires_final_request_observation {
            dispatch_metadata.require_final_request_observation();
        }
        if requires_final_request_observation
            && let Err(error) = dispatch_metadata.install_final_request_observer(Arc::new(
                LeaseFinalRequestObserver {
                    lease: Arc::clone(&lease),
                },
            ))
        {
            tracing::error!(
                detail = error,
                "provider final-request observer installation invariant failed"
            );
        }
        Self::new_with_shared_lease(
            lease,
            Box::new(move || dispatch_metadata.transport_invoked()),
        )
    }

    #[cfg(test)]
    fn new_with_dispatch_probe(
        lease: Box<dyn ModelProviderAttemptLease>,
        dispatch_probe: Box<dyn Fn() -> bool + Send + 'static>,
    ) -> Self {
        Self::new_with_shared_lease(Arc::new(SharedAttemptLease::new(lease)), dispatch_probe)
    }

    fn new_with_shared_lease(
        lease: Arc<SharedAttemptLease>,
        dispatch_probe: Box<dyn Fn() -> bool + Send + 'static>,
    ) -> Self {
        let (commands, receiver) = mpsc::unbounded_channel();
        tokio::spawn(run_owner(lease, dispatch_probe, receiver));
        Self {
            commands: OwnerCommands::Current(commands),
        }
    }

    #[cfg(feature = "source16d-client-v1")]
    pub(crate) fn new_source16d_v1(
        lease: Box<dyn ModelProviderAttemptLease>,
        dispatch_metadata: RequestDispatchMetadata,
    ) -> Self {
        Self {
            commands: OwnerCommands::Source16dV1(source16d_v1::ProviderAttemptOwner::new(
                lease,
                dispatch_metadata,
            )),
        }
    }

    pub(crate) async fn finish(
        self,
        terminal: ModelProviderTerminal,
    ) -> Result<(), ModelProviderPolicyError> {
        match self.commands {
            OwnerCommands::Current(commands) => {
                let (acknowledge, acknowledged) = oneshot::channel();
                commands
                    .send(OwnerCommand::Finish {
                        terminal,
                        acknowledge,
                    })
                    .map_err(|_| owner_stopped_error())?;
                acknowledged.await.map_err(|_| owner_stopped_error())?
            }
            #[cfg(feature = "source16d-client-v1")]
            OwnerCommands::Source16dV1(owner) => owner.finish(terminal).await,
        }
    }
}

enum OwnerCommands {
    Current(mpsc::UnboundedSender<OwnerCommand>),
    #[cfg(feature = "source16d-client-v1")]
    Source16dV1(source16d_v1::ProviderAttemptOwner),
}

#[cfg(feature = "source16d-client-v1")]
#[path = "attempt_owner_source16d_v1.rs"]
mod source16d_v1;

enum OwnerCommand {
    Finish {
        terminal: ModelProviderTerminal,
        acknowledge: oneshot::Sender<Result<(), ModelProviderPolicyError>>,
    },
}

async fn run_owner(
    lease: Arc<SharedAttemptLease>,
    dispatch_probe: Box<dyn Fn() -> bool + Send + 'static>,
    mut commands: mpsc::UnboundedReceiver<OwnerCommand>,
) {
    match commands.recv().await {
        Some(OwnerCommand::Finish {
            terminal,
            acknowledge,
        }) => {
            let _ = acknowledge.send(lease.finish(terminal).await);
        }
        None => {
            let terminal = if dispatch_probe() {
                ModelProviderTerminal::Indeterminate {
                    reason_code: OWNER_DROPPED_AFTER_DISPATCH.to_string(),
                    partial_response_sha256: None,
                }
            } else {
                ModelProviderTerminal::NotDispatched {
                    reason_code: OWNER_DROPPED_BEFORE_DISPATCH.to_string(),
                }
            };
            if let Err(error) = lease.finish(terminal).await {
                tracing::warn!(
                    reason_code = error.reason_code(),
                    detail = error.detail(),
                    "failed to persist provider terminal after owner cancellation"
                );
            }
        }
    }
}

fn owner_stopped_error() -> ModelProviderPolicyError {
    ModelProviderPolicyError::new(
        "model_provider_policy_owner_stopped",
        "provider attempt terminal owner stopped before acknowledging completion",
    )
}

#[cfg(test)]
#[path = "attempt_owner_tests.rs"]
mod tests;
