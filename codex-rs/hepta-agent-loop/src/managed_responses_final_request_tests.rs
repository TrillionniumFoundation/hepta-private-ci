//! Controlled same-lease observations through the real loopback Responses path.

use super::error_tests::fixture;
use super::error_tests::http_fixture::Server;
use super::*;
use codex_api::EncodedRequestTerminal;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderTerminal;
use codex_http_client::EncodedJsonBody;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use tokio::sync::Notify;
use tokio::time::timeout;

struct ObservedLease {
    state: Arc<fixture::State>,
    dispatch: RequestDispatchMetadata,
    expected_body: Digest32,
    observations: Arc<AtomicUsize>,
    required: bool,
    reject: bool,
    gates: Option<(Arc<Notify>, Arc<Notify>)>,
}

impl ModelProviderAttemptLease for ObservedLease {
    fn requires_final_request_observation(&self) -> bool {
        self.required
    }

    fn observe_final_request<'a>(&'a self, body: &'a [u8]) -> ModelProviderPolicyFuture<'a, ()> {
        Box::pin(async move {
            if self.dispatch.transport_invoked() || Digest32::of_bytes(body) != self.expected_body {
                return Err(ModelProviderPolicyError::new(
                    "fixture_final_body",
                    "observation must bind the encoded body before transport",
                ));
            }
            self.observations.fetch_add(1, Ordering::SeqCst);
            if let Some((started, proceed)) = &self.gates {
                started.notify_one();
                proceed.notified().await;
            }
            if self.reject {
                return Err(ModelProviderPolicyError::new(
                    "fixture_final_rejection",
                    "PRIVATE_LEASE_ERROR_SENTINEL",
                ));
            }
            Ok(())
        })
    }

    fn finish(
        self: Box<Self>,
        terminal: ModelProviderTerminal,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            self.state
                .policy
                .lock()
                .map_err(|_| {
                    ModelProviderPolicyError::new("fixture_lock", "terminal lock poisoned")
                })?
                .push(terminal);
            Ok(())
        })
    }
}

fn completed_stream() -> String {
    let item = serde_json::json!({
        "type": "message", "id": "message:observation", "role": "assistant",
        "status": "completed",
        "content": [{"type": "output_text", "text": "fixture result", "annotations": []}],
    });
    let completed = serde_json::json!({
        "type": "response.completed",
        "response": {
            "id": "response:observation", "status": "completed", "output": [item.clone()],
            "usage": {"input_tokens": 0, "output_tokens": 2, "total_tokens": 2},
        },
    });
    let item = serde_json::json!({"type": "response.output_item.done", "item": item});
    format!(
        "event: response.output_item.done\ndata: {item}\n\nevent: response.completed\ndata: {completed}\n\n"
    )
}

async fn run(
    client: ManagedResponsesClient,
    lease: ObservedLease,
    binding: TurnBinding,
    request: ModelRequest,
    api_request: ResponsesApiRequest,
) -> (
    Result<ManagedResponsesObservation>,
    Vec<Result<crate::ModelEvent>>,
) {
    let state = Arc::clone(&lease.state);
    let dispatch = lease.dispatch.clone();
    let (events, mut received) = mpsc::channel(/*buffer*/ 4);
    let mut continuation = fixture::Continuation(Arc::clone(&state));
    let result = client
        .stream_admitted(
            ManagedResponsesAttempt {
                binding: &binding,
                request: &request,
                expected_model: "diagnostic-fixture",
                api_request,
                options: ResponsesOptions {
                    encoded_body_observer: Some(Arc::new(fixture::Observer(state))),
                    ..Default::default()
                },
                dispatch,
                lease: Box::new(lease),
                maximum_elapsed: Duration::from_secs(5),
                terminal_timeout: Duration::from_secs(2),
                bridge_limits: ResponsesBridgeLimits {
                    maximum_items: 4,
                    maximum_retained_bytes: 4096,
                    maximum_visible_bytes: 256,
                },
            },
            &mut continuation,
            events,
            &CancellationToken::new(),
        )
        .await;
    let mut observed = Vec::new();
    while let Ok(event) = received.try_recv() {
        observed.push(event);
    }
    (result, observed)
}

struct Observation {
    result: Result<ManagedResponsesObservation>,
    events: Vec<Result<crate::ModelEvent>>,
    requests: Vec<bool>,
    state: Arc<fixture::State>,
    dispatch: RequestDispatchMetadata,
    observations: usize,
}

async fn observe(required: bool, reject: bool, conflict: bool) -> Result<Observation> {
    let (binding, request, api_request) = fixture::request();
    let state = fixture::State::new(&api_request);
    let encoded = EncodedJsonBody::encode(&api_request)
        .map_err(|_| Error::Contract("controlled request encoding"))?;
    let dispatch = RequestDispatchMetadata::new();
    if conflict {
        dispatch
            .install_final_request_observer(Arc::new(fixture::Observer(Arc::clone(&state))))
            .map_err(|_| Error::Contract("controlled observer installation"))?;
    }
    let observations = Arc::new(AtomicUsize::new(0));
    let lease = ObservedLease {
        state: Arc::clone(&state),
        dispatch: dispatch.clone(),
        expected_body: Digest32::of_bytes(encoded.as_bytes()),
        observations: Arc::clone(&observations),
        required,
        reject,
        gates: None,
    };
    let (client, requests, stop_server, server_task) =
        Server::start(/*status*/ 200, completed_stream(), "text/event-stream")
            .await
            .parts();
    let (result, events) = run(client, lease, binding, request, api_request).await;
    stop_server.cancel();
    server_task
        .await
        .map_err(|_| Error::Owner("controlled server join failed".into()))?;
    let requests = requests
        .lock()
        .map_err(|_| Error::Owner("controlled request lock poisoned".into()))?
        .clone();
    Ok(Observation {
        result,
        events,
        requests,
        state,
        dispatch,
        observations: observations.load(Ordering::SeqCst),
    })
}

fn assert_not_dispatched(observed: &Observation) -> Result<()> {
    assert!(matches!(
        &observed.result,
        Err(Error::Responses(failure))
            if failure.stage == crate::ResponsesFailureStage::Request
                && failure.category == crate::ResponsesFailureCategory::ApiStream
    ));
    assert!(observed.requests.is_empty());
    assert!(!observed.dispatch.transport_invoked());
    assert!(observed.events.is_empty());
    assert_eq!(observed.state.continuations.load(Ordering::SeqCst), 0);
    let policy = observed
        .state
        .policy
        .lock()
        .map_err(|_| Error::Owner("controlled policy lock poisoned".into()))?;
    assert_eq!(policy.len(), 1);
    assert!(matches!(
        &policy[0],
        ModelProviderTerminal::NotDispatched { .. }
    ));
    let encoded = observed
        .state
        .encoded
        .lock()
        .map_err(|_| Error::Owner("controlled encoded lock poisoned".into()))?;
    assert_eq!(encoded.len(), 1);
    assert!(matches!(
        &encoded[0],
        EncodedRequestTerminal::Abandoned { .. }
    ));
    Ok(())
}

#[tokio::test]
async fn same_required_lease_observes_exact_body_before_one_send_and_both_terminals() -> Result<()>
{
    let observed = observe(
        /*required*/ true, /*reject*/ false, /*conflict*/ false,
    )
    .await?;
    assert_eq!(observed.observations, 1);
    assert_eq!(observed.requests, vec![true]);
    assert!(observed.dispatch.transport_invoked());
    assert_eq!(observed.state.bodies.load(Ordering::SeqCst), 1);
    assert_eq!(observed.state.continuations.load(Ordering::SeqCst), 1);
    assert!(observed.result.is_ok());
    assert!(
        observed
            .events
            .iter()
            .any(|event| matches!(event, Ok(crate::ModelEvent::Completed { .. })))
    );
    let policy = observed
        .state
        .policy
        .lock()
        .map_err(|_| Error::Owner("controlled policy lock poisoned".into()))?;
    assert_eq!(policy.len(), 1);
    assert!(matches!(
        &policy[0],
        ModelProviderTerminal::Completed { .. }
    ));
    let encoded = observed
        .state
        .encoded
        .lock()
        .map_err(|_| Error::Owner("controlled encoded lock poisoned".into()))?;
    assert_eq!(encoded.len(), 1);
    assert!(
        matches!(&encoded[0], EncodedRequestTerminal::Completed { response_id }
        if response_id == "response:observation")
    );
    Ok(())
}

#[tokio::test]
async fn lease_without_requirement_keeps_the_existing_payload_blind_path() -> Result<()> {
    let observed = observe(
        /*required*/ false, /*reject*/ true, /*conflict*/ false,
    )
    .await?;
    assert_eq!(observed.observations, 0);
    assert_eq!(observed.state.bodies.load(Ordering::SeqCst), 1);
    assert_eq!(observed.requests, vec![true]);
    assert!(observed.result.is_ok());
    assert_eq!(observed.state.continuations.load(Ordering::SeqCst), 1);
    Ok(())
}

#[tokio::test]
async fn required_lease_rejection_settles_both_owners_without_transport() -> Result<()> {
    let observed = observe(
        /*required*/ true, /*reject*/ true, /*conflict*/ false,
    )
    .await?;
    assert_not_dispatched(&observed)?;
    assert_eq!(observed.observations, 1);
    assert_eq!(observed.state.bodies.load(Ordering::SeqCst), 1);
    let diagnostic = match &observed.result {
        Err(error) => format!("{error} {error:?}"),
        Ok(_) => {
            return Err(Error::Contract(
                "controlled observation unexpectedly accepted",
            ));
        }
    };
    assert!(!diagnostic.contains("PRIVATE_LEASE_ERROR_SENTINEL"));
    Ok(())
}

#[tokio::test]
async fn conflicting_observer_rejects_before_the_required_lease_or_transport() -> Result<()> {
    let observed = observe(
        /*required*/ true, /*reject*/ false, /*conflict*/ true,
    )
    .await?;
    assert_not_dispatched(&observed)?;
    assert_eq!(observed.observations, 0);
    assert_eq!(observed.state.bodies.load(Ordering::SeqCst), 1);
    Ok(())
}

#[tokio::test]
async fn aborting_final_observation_returns_the_same_lease_to_terminal_supervision() -> Result<()> {
    let (binding, request, api_request) = fixture::request();
    let state = fixture::State::new(&api_request);
    let encoded = EncodedJsonBody::encode(&api_request)
        .map_err(|_| Error::Contract("controlled request encoding"))?;
    let dispatch = RequestDispatchMetadata::new();
    let observations = Arc::new(AtomicUsize::new(0));
    let started = Arc::new(Notify::new());
    let proceed = Arc::new(Notify::new());
    let lease = ObservedLease {
        state: Arc::clone(&state),
        dispatch: dispatch.clone(),
        expected_body: Digest32::of_bytes(encoded.as_bytes()),
        observations: Arc::clone(&observations),
        required: true,
        reject: false,
        gates: Some((Arc::clone(&started), proceed)),
    };
    let (client, requests, stop_server, server_task) =
        Server::start(/*status*/ 200, completed_stream(), "text/event-stream")
            .await
            .parts();
    let waiter = tokio::spawn(run(client, lease, binding, request, api_request));
    let started = timeout(Duration::from_secs(2), started.notified()).await;
    waiter.abort();
    let stopped = waiter.await;
    stop_server.cancel();
    let server_stopped = server_task.await;
    started.map_err(|_| Error::Owner("controlled observation deadline".into()))?;
    assert!(matches!(stopped, Err(error) if error.is_cancelled()));
    server_stopped.map_err(|_| Error::Owner("controlled server join failed".into()))?;
    timeout(Duration::from_secs(2), async {
        loop {
            let settled = !state
                .encoded
                .lock()
                .map_err(|_| Error::Owner("controlled encoded lock poisoned".into()))?
                .is_empty();
            if settled {
                return Ok::<(), Error>(());
            }
            tokio::task::yield_now().await;
        }
    })
    .await
    .map_err(|_| Error::Owner("controlled terminal deadline".into()))??;
    assert_eq!(observations.load(Ordering::SeqCst), 1);
    assert!(!dispatch.transport_invoked());
    assert!(
        requests
            .lock()
            .map_err(|_| Error::Owner("controlled request lock poisoned".into()))?
            .is_empty()
    );
    assert_eq!(state.continuations.load(Ordering::SeqCst), 0);
    let policy = state
        .policy
        .lock()
        .map_err(|_| Error::Owner("controlled policy lock poisoned".into()))?;
    assert_eq!(policy.len(), 1);
    assert!(matches!(
        &policy[0],
        ModelProviderTerminal::NotDispatched { .. }
    ));
    let encoded = state
        .encoded
        .lock()
        .map_err(|_| Error::Owner("controlled encoded lock poisoned".into()))?;
    assert_eq!(encoded.len(), 1);
    assert!(matches!(
        &encoded[0],
        EncodedRequestTerminal::Abandoned { .. }
    ));
    Ok(())
}
