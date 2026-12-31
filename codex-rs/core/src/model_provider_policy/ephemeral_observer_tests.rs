use std::sync::Mutex;

use pretty_assertions::assert_eq;

use super::*;

#[derive(Debug)]
struct Probe {
    name: &'static str,
    calls: Arc<Mutex<Vec<(&'static str, Vec<u8>)>>>,
    terminals: Arc<Mutex<Vec<(&'static str, EncodedRequestTerminal)>>>,
    reject_body: bool,
    reject_terminal: bool,
}

impl EncodedRequestBodyObserver for Probe {
    fn observe_encoded_body<'a>(&'a self, body: &'a [u8]) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            self.calls
                .lock()
                .expect("calls")
                .push((self.name, body.to_vec()));
            if self.reject_body {
                Err("fixture body rejected".to_owned())
            } else {
                Ok(())
            }
        })
    }

    fn observe_terminal<'a>(
        &'a self,
        terminal: EncodedRequestTerminal,
    ) -> BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            self.terminals
                .lock()
                .expect("terminals")
                .push((self.name, terminal));
            if self.reject_terminal {
                Err("fixture terminal rejected".to_owned())
            } else {
                Ok(())
            }
        })
    }
}

#[tokio::test]
async fn proposal_observer_sees_exact_body_after_existing_domain_and_can_refuse() {
    let calls = Arc::new(Mutex::new(Vec::new()));
    let terminals = Arc::new(Mutex::new(Vec::new()));
    let existing = Arc::new(Probe {
        name: "existing",
        calls: calls.clone(),
        terminals: terminals.clone(),
        reject_body: false,
        reject_terminal: false,
    });
    let required = Arc::new(Probe {
        name: "memory",
        calls: calls.clone(),
        terminals,
        reject_body: true,
        reject_terminal: false,
    });
    let observer = compose_ephemeral_body_observer(Some(existing), required);
    let bytes = br#"{"input":[{"role":"user","content":"actual encoded bytes"}]}"#;
    assert!(observer.observe_encoded_body(bytes).await.is_err());
    assert_eq!(
        *calls.lock().expect("calls"),
        vec![("existing", bytes.to_vec()), ("memory", bytes.to_vec())]
    );
}

#[tokio::test]
async fn existing_terminal_failure_does_not_discard_required_memory_terminal() {
    let calls = Arc::new(Mutex::new(Vec::new()));
    let terminals = Arc::new(Mutex::new(Vec::new()));
    let existing = Arc::new(Probe {
        name: "existing",
        calls: calls.clone(),
        terminals: terminals.clone(),
        reject_body: false,
        reject_terminal: true,
    });
    let required = Arc::new(Probe {
        name: "memory",
        calls,
        terminals: terminals.clone(),
        reject_body: false,
        reject_terminal: false,
    });
    let observer = compose_ephemeral_body_observer(Some(existing), required);
    let terminal = EncodedRequestTerminal::Indeterminate {
        reason_code: "fixture_stream_closed".to_owned(),
    };
    assert!(observer.observe_terminal(terminal.clone()).await.is_err());
    assert_eq!(
        *terminals.lock().expect("terminals"),
        vec![("existing", terminal.clone()), ("memory", terminal)]
    );
}

#[tokio::test]
async fn same_registered_observer_is_consumed_once() {
    let calls = Arc::new(Mutex::new(Vec::new()));
    let terminals = Arc::new(Mutex::new(Vec::new()));
    let required: Arc<dyn EncodedRequestBodyObserver> = Arc::new(Probe {
        name: "memory",
        calls: calls.clone(),
        terminals: terminals.clone(),
        reject_body: false,
        reject_terminal: false,
    });
    let observer = compose_ephemeral_body_observer(Some(required.clone()), required);
    observer.observe_encoded_body(b"{}").await.expect("body");
    observer
        .observe_terminal(EncodedRequestTerminal::Abandoned {
            reason_code: "fixture_drop".to_owned(),
        })
        .await
        .expect("terminal");
    assert_eq!(calls.lock().expect("calls").len(), 1);
    assert_eq!(terminals.lock().expect("terminals").len(), 1);
}
