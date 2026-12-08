use super::*;

use std::sync::Arc;
use std::sync::Mutex;

use codex_extension_api::ModelProviderOutputBatch;
use codex_extension_api::ModelProviderOutputDecision;

#[derive(Clone, Copy)]
enum RejectAs {
    Error,
    Drop,
}

#[derive(Clone, Copy)]
enum TerminalFailure {
    None,
    Provider,
    Observer,
}

#[derive(Debug)]
struct OutputObserver {
    terminals: Arc<Mutex<Vec<codex_api::EncodedRequestTerminal>>>,
    fail_terminal: bool,
}

impl codex_api::EncodedRequestBodyObserver for OutputObserver {
    fn observe_encoded_body<'a>(
        &'a self,
        _body: &'a [u8],
    ) -> futures::future::BoxFuture<'a, std::result::Result<(), String>> {
        Box::pin(std::future::ready(Ok(())))
    }

    fn observe_terminal<'a>(
        &'a self,
        terminal: codex_api::EncodedRequestTerminal,
    ) -> futures::future::BoxFuture<'a, std::result::Result<(), String>> {
        Box::pin(async move {
            self.terminals.lock().expect("observer lock").push(terminal);
            if self.fail_terminal {
                Err("test_encoded_terminal_failed".to_owned())
            } else {
                Ok(())
            }
        })
    }
}

struct OutputLease {
    reject_sequence: u64,
    reject_as: RejectAs,
    observed: Arc<Mutex<Vec<ModelProviderOutputBatch>>>,
    terminal: oneshot::Sender<ModelProviderTerminal>,
    fail_terminal: bool,
}

impl ModelProviderAttemptLease for OutputLease {
    fn authorize_output<'a>(
        &'a mut self,
        batch: ModelProviderOutputBatch,
    ) -> ModelProviderPolicyFuture<'a, ModelProviderOutputDecision> {
        Box::pin(async move {
            self.observed
                .lock()
                .expect("observation lock")
                .push(batch.clone());
            if batch.sequence != self.reject_sequence {
                return Ok(ModelProviderOutputDecision::Allow);
            }
            match self.reject_as {
                RejectAs::Error => Err(ModelProviderPolicyError::new(
                    "test_output_revoked",
                    "current owner revoked the attachment",
                )),
                RejectAs::Drop => Ok(ModelProviderOutputDecision::Drop {
                    reason_code: "test_output_dropped".to_owned(),
                    message: "current owner withheld this output".to_owned(),
                }),
            }
        })
    }

    fn finish(
        self: Box<Self>,
        terminal: ModelProviderTerminal,
    ) -> ModelProviderPolicyFuture<'static, ()> {
        let _ = self.terminal.send(terminal);
        Box::pin(std::future::ready(if self.fail_terminal {
            Err(ModelProviderPolicyError::new(
                "test_provider_terminal_failed",
                "provider terminal persistence failed",
            ))
        } else {
            Ok(())
        }))
    }
}

async fn assert_output_fenced(
    reject_sequence: u64,
    reject_as: RejectAs,
    terminal_failure: TerminalFailure,
) {
    let item = output_item();
    let source = [
        ResponseEvent::OutputItemDone(item.clone()),
        ResponseEvent::OutputItemDone(item.clone()),
        ResponseEvent::Completed {
            response_id: "fenced-response".to_owned(),
            token_usage: None,
            end_turn: Some(true),
        },
    ];
    let observed = Arc::new(Mutex::new(Vec::new()));
    let (terminal_tx, terminal_rx) = oneshot::channel();
    let owner = ProviderAttemptOwner::new(
        Box::new(OutputLease {
            reject_sequence,
            reject_as,
            observed: Arc::clone(&observed),
            terminal: terminal_tx,
            fail_terminal: matches!(terminal_failure, TerminalFailure::Provider),
        }),
        RequestDispatchMetadata::new(),
    );
    let encoded_terminals = Arc::new(Mutex::new(Vec::new()));
    let observer: Arc<dyn codex_api::EncodedRequestBodyObserver> = Arc::new(OutputObserver {
        terminals: Arc::clone(&encoded_terminals),
        fail_terminal: matches!(terminal_failure, TerminalFailure::Observer),
    });
    let expected: Vec<_> = source
        .iter()
        .enumerate()
        .take(usize::try_from(reject_sequence).expect("small sequence"))
        .map(|(index, event)| ModelProviderOutputBatch {
            sequence: u64::try_from(index).expect("small index") + 1,
            event_sha256: canonical_sha256(event).expect("event digest"),
            encoded_bytes: u64::try_from(serde_json::to_vec(event).expect("event encoding").len())
                .expect("small event"),
        })
        .collect();
    let (mut stream, last_response) = map_response_events(
        /*upstream_request_id*/ None,
        futures::stream::iter(source.into_iter().map(Ok)),
        test_telemetry(),
        InferenceTraceAttempt::disabled(),
        test_provider(),
        Some(owner),
        /*redact_provider_errors*/ false,
        Some(observer),
    );
    for _ in 1..reject_sequence {
        let released = stream
            .next()
            .await
            .expect("authorized event")
            .expect("authorized output");
        let ResponseEvent::OutputItemDone(released_item) = released else {
            panic!("only the authorized prefix may be released");
        };
        assert_eq!(released_item, item);
    }
    let error = stream
        .next()
        .await
        .expect("authorization error")
        .expect_err("fenced event must not be released");
    assert!(
        error
            .to_string()
            .contains(match (terminal_failure, reject_as) {
                (TerminalFailure::Provider, _) => "test_provider_terminal_failed",
                (TerminalFailure::Observer, _) => "test_encoded_terminal_failed",
                (TerminalFailure::None, RejectAs::Error) => "test_output_revoked",
                (TerminalFailure::None, RejectAs::Drop) => "test_output_dropped",
            })
    );
    assert_eq!(
        *encoded_terminals.lock().expect("observer lock"),
        vec![codex_api::EncodedRequestTerminal::Indeterminate {
            reason_code: "provider_output_authorization_failed".to_owned(),
        },]
    );
    assert!(stream.next().await.is_none());
    assert!(last_response.await.is_err());
    let partial = if reject_sequence == 1 {
        None
    } else {
        let released = vec![item; usize::try_from(reject_sequence - 1).expect("small prefix")];
        Some(canonical_sha256(&released).expect("partial response digest"))
    };
    assert_eq!(
        terminal_rx.await.expect("terminal must be attempted"),
        ModelProviderTerminal::Indeterminate {
            reason_code: "provider_output_authorization_failed".to_owned(),
            partial_response_sha256: partial,
        }
    );
    assert_eq!(*observed.lock().expect("observation lock"), expected);
}

#[tokio::test]
async fn output_drop_before_first_event_prevents_output_and_completion() {
    assert_output_fenced(
        /*reject_sequence*/ 1,
        RejectAs::Drop,
        TerminalFailure::None,
    )
    .await;
}

#[tokio::test]
async fn output_revocation_after_first_event_records_only_released_prefix() {
    assert_output_fenced(
        /*reject_sequence*/ 2,
        RejectAs::Error,
        TerminalFailure::None,
    )
    .await;
}

#[tokio::test]
async fn output_drop_at_completion_cannot_persist_completed_terminal() {
    assert_output_fenced(
        /*reject_sequence*/ 3,
        RejectAs::Drop,
        TerminalFailure::None,
    )
    .await;
}

#[tokio::test]
async fn output_drop_notifies_encoded_observer_after_provider_terminal_failure() {
    assert_output_fenced(
        /*reject_sequence*/ 1,
        RejectAs::Drop,
        TerminalFailure::Provider,
    )
    .await;
}

#[tokio::test]
async fn output_drop_surfaces_encoded_terminal_failure_without_release() {
    assert_output_fenced(
        /*reject_sequence*/ 1,
        RejectAs::Drop,
        TerminalFailure::Observer,
    )
    .await;
}
