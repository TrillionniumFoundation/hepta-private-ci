use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_api::EncodedRequestBodyObserver;
use codex_extension_api::ModelProviderAttemptLease;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderTerminal;
use pretty_assertions::assert_eq;
use tokio::sync::Semaphore;
use tokio::sync::mpsc;
use tokio::sync::oneshot;

use super::LeaseFinalRequestObserver;
use super::ProviderAttemptOwner;
use super::SharedAttemptLease;

struct RecordingLease {
    terminal: oneshot::Sender<ModelProviderTerminal>,
}

impl ModelProviderAttemptLease for RecordingLease {
    fn finish(
        self: Box<Self>,
        terminal: ModelProviderTerminal,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        let _ = self.terminal.send(terminal);
        Box::pin(std::future::ready(Ok(())))
    }
}

fn owner(
    transport_invoked: bool,
) -> (
    ProviderAttemptOwner,
    oneshot::Receiver<ModelProviderTerminal>,
    Arc<AtomicBool>,
) {
    let (terminal, observed) = oneshot::channel();
    let dispatch_probe = Arc::new(AtomicBool::new(transport_invoked));
    let dispatch_probe_for_owner = Arc::clone(&dispatch_probe);
    (
        ProviderAttemptOwner::new_with_dispatch_probe(
            Box::new(RecordingLease { terminal }),
            Box::new(move || dispatch_probe_for_owner.load(Ordering::Acquire)),
        ),
        observed,
        dispatch_probe,
    )
}

#[tokio::test]
async fn dropped_owner_records_not_dispatched_before_transport() {
    let (owner, observed, _dispatch_probe) = owner(/*transport_invoked*/ false);

    drop(owner);

    assert_eq!(
        observed.await.expect("owner should finish its lease"),
        ModelProviderTerminal::NotDispatched {
            reason_code: "model_provider_policy_owner_dropped_before_dispatch".to_string(),
        }
    );
}

#[tokio::test]
async fn dropped_owner_records_indeterminate_after_transport() {
    let (owner, observed, dispatch_probe) = owner(/*transport_invoked*/ false);
    dispatch_probe.store(true, Ordering::Release);

    drop(owner);

    assert_eq!(
        observed.await.expect("owner should finish its lease"),
        ModelProviderTerminal::Indeterminate {
            reason_code: "model_provider_policy_owner_dropped_after_dispatch".to_string(),
            partial_response_sha256: None,
        }
    );
}

#[tokio::test]
async fn explicit_terminal_is_acknowledged_exactly_once() {
    let (owner, observed, _dispatch_probe) = owner(/*transport_invoked*/ false);
    let terminal = ModelProviderTerminal::Rejected {
        reason_code: "provider_rejected".to_string(),
    };

    owner
        .finish(terminal.clone())
        .await
        .expect("explicit terminal should be acknowledged");

    assert_eq!(
        observed.await.expect("owner should finish its lease"),
        terminal
    );
}

#[derive(Debug, Eq, PartialEq)]
enum LeaseEvent {
    ObservationStarted,
    ObservationCompleted,
    Finished(ModelProviderTerminal),
}

struct ObservedLease {
    events: mpsc::UnboundedSender<LeaseEvent>,
    resume_observation: Arc<Semaphore>,
    observation_result: Result<(), ModelProviderPolicyError>,
}

impl ModelProviderAttemptLease for ObservedLease {
    fn requires_final_request_observation(&self) -> bool {
        true
    }

    fn observe_final_request<'a>(&'a self, body: &'a [u8]) -> ModelProviderPolicyFuture<'a, ()> {
        Box::pin(async move {
            assert_eq!(body, b"bounded request fixture");
            self.events
                .send(LeaseEvent::ObservationStarted)
                .expect("record observation start");
            self.resume_observation
                .acquire()
                .await
                .expect("observation gate remains open")
                .forget();
            self.events
                .send(LeaseEvent::ObservationCompleted)
                .expect("record completed observation");
            self.observation_result.clone()
        })
    }

    fn finish(
        self: Box<Self>,
        terminal: ModelProviderTerminal,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        self.events
            .send(LeaseEvent::Finished(terminal))
            .expect("record terminal");
        Box::pin(std::future::ready(Ok(())))
    }
}

struct ObservedAttempt {
    shared: Arc<SharedAttemptLease>,
    observer: LeaseFinalRequestObserver,
    resume_observation: Arc<Semaphore>,
    events: mpsc::UnboundedReceiver<LeaseEvent>,
}

fn observed_attempt(observation_result: Result<(), ModelProviderPolicyError>) -> ObservedAttempt {
    let (events, observed) = mpsc::unbounded_channel();
    let resume_observation = Arc::new(Semaphore::new(/*permits*/ 0));
    let shared = Arc::new(SharedAttemptLease::new(Box::new(ObservedLease {
        events,
        resume_observation: Arc::clone(&resume_observation),
        observation_result,
    })));
    ObservedAttempt {
        observer: LeaseFinalRequestObserver {
            lease: Arc::clone(&shared),
        },
        shared,
        resume_observation,
        events: observed,
    }
}

#[tokio::test]
async fn terminal_waits_for_in_progress_final_request_observation() {
    let mut attempt = observed_attempt(Ok(()));
    let mut observation = attempt
        .observer
        .observe_encoded_body(b"bounded request fixture");
    assert!(futures::poll!(&mut observation).is_pending());
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::ObservationStarted)
    );

    let terminal = ModelProviderTerminal::Rejected {
        reason_code: "provider_rejected".to_string(),
    };
    let mut finish = Box::pin(attempt.shared.finish(terminal.clone()));
    assert!(futures::poll!(&mut finish).is_pending());
    assert_eq!(
        attempt.events.try_recv(),
        Err(mpsc::error::TryRecvError::Empty)
    );

    attempt.resume_observation.add_permits(/*n*/ 1);
    observation.await.expect("final request observation");
    finish.await.expect("finish after observation");
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::ObservationCompleted)
    );
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::Finished(terminal))
    );
    assert_eq!(attempt.events.recv().await, None);
}

#[tokio::test]
async fn cancelled_observation_returns_lease_to_waiting_terminal() {
    let mut attempt = observed_attempt(Ok(()));
    let mut observation = attempt
        .observer
        .observe_encoded_body(b"bounded request fixture");
    assert!(futures::poll!(&mut observation).is_pending());
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::ObservationStarted)
    );
    let terminal = ModelProviderTerminal::NotDispatched {
        reason_code: "request_cancelled".to_string(),
    };
    let mut finish = Box::pin(attempt.shared.finish(terminal.clone()));
    assert!(futures::poll!(&mut finish).is_pending());

    drop(observation);
    finish
        .await
        .expect("cancelled observation returned the lease");
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::Finished(terminal))
    );
    assert_eq!(attempt.events.recv().await, None);
}

#[tokio::test]
async fn dropped_owner_finishes_once_after_observation_is_cancelled() {
    let mut attempt = observed_attempt(Ok(()));
    let owner = ProviderAttemptOwner::new_with_shared_lease(
        Arc::clone(&attempt.shared),
        Box::new(|| false),
    );
    let mut observation = attempt
        .observer
        .observe_encoded_body(b"bounded request fixture");
    assert!(futures::poll!(&mut observation).is_pending());
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::ObservationStarted)
    );

    drop(owner);
    drop(observation);
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::Finished(ModelProviderTerminal::NotDispatched {
            reason_code: "model_provider_policy_owner_dropped_before_dispatch".to_string(),
        }))
    );
    assert_eq!(attempt.events.recv().await, None);
}

#[tokio::test]
async fn cancelled_terminal_waiter_keeps_explicit_finish_after_observation_cancellation() {
    let mut attempt = observed_attempt(Ok(()));
    let owner = ProviderAttemptOwner::new_with_shared_lease(
        Arc::clone(&attempt.shared),
        Box::new(|| false),
    );
    let mut observation = attempt
        .observer
        .observe_encoded_body(b"bounded request fixture");
    assert!(futures::poll!(&mut observation).is_pending());
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::ObservationStarted)
    );
    let terminal = ModelProviderTerminal::Rejected {
        reason_code: "provider_rejected".to_string(),
    };
    let mut finish = Box::pin(owner.finish(terminal.clone()));
    assert!(futures::poll!(&mut finish).is_pending());

    drop(finish);
    drop(observation);
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::Finished(terminal))
    );
    assert_eq!(attempt.events.recv().await, None);
}

#[tokio::test]
async fn failed_observation_returns_lease_for_explicit_terminal() {
    let mut attempt = observed_attempt(Err(ModelProviderPolicyError::new(
        "observation_declined",
        "bounded fixture declined",
    )));
    attempt.resume_observation.add_permits(/*n*/ 1);
    assert_eq!(
        attempt
            .observer
            .observe_encoded_body(b"bounded request fixture")
            .await,
        Err("observation_declined: bounded fixture declined".to_string())
    );
    let terminal = ModelProviderTerminal::NotDispatched {
        reason_code: "observation_declined".to_string(),
    };
    attempt
        .shared
        .finish(terminal.clone())
        .await
        .expect("observation error returned the lease");
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::ObservationStarted)
    );
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::ObservationCompleted)
    );
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::Finished(terminal))
    );
    assert_eq!(attempt.events.recv().await, None);
}

#[tokio::test]
async fn completed_terminal_leaves_no_observer_or_second_terminal_capability() {
    let mut attempt = observed_attempt(Ok(()));
    let terminal = ModelProviderTerminal::NotDispatched {
        reason_code: "request_cancelled".to_string(),
    };
    attempt
        .shared
        .finish(terminal.clone())
        .await
        .expect("first terminal consumes the lease");
    assert_eq!(
        attempt
            .observer
            .observe_encoded_body(b"bounded request fixture")
            .await,
        Err("provider attempt lease was consumed before final request observation".to_string())
    );
    assert_eq!(
        attempt.shared.finish(terminal.clone()).await,
        Err(ModelProviderPolicyError::new(
            "model_provider_policy_owner_stopped",
            "provider attempt terminal owner stopped before acknowledging completion"
        ))
    );
    assert_eq!(
        attempt.events.recv().await,
        Some(LeaseEvent::Finished(terminal))
    );
    assert_eq!(attempt.events.recv().await, None);
}
