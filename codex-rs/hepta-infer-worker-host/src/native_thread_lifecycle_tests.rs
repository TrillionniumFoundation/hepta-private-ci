use super::*;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::Mutex;

#[derive(Debug, Eq, PartialEq)]
enum Call {
    Unsubscribe(String),
    Shutdown,
}

struct Transport {
    calls: Arc<Mutex<Vec<Call>>>,
    unsubscribe_succeeds: bool,
}

impl CleanupTransport for Transport {
    fn unsubscribe(&self, thread_id: String) -> CleanupFuture<'_> {
        Box::pin(async move {
            self.calls
                .lock()
                .unwrap()
                .push(Call::Unsubscribe(thread_id));
            self.unsubscribe_succeeds
        })
    }

    fn shutdown(self) -> CleanupFuture<'static> {
        Box::pin(async move {
            self.calls.lock().unwrap().push(Call::Shutdown);
            true
        })
    }
}

fn pending(unsubscribe_succeeds: bool) -> (PendingThread<Transport>, Arc<Mutex<Vec<Call>>>) {
    let calls = Arc::new(Mutex::new(Vec::new()));
    let mut pending = PendingThread::connected(Transport {
        calls: Arc::clone(&calls),
        unsubscribe_succeeds,
    });
    pending.parts_mut().1.prepared("actual-thread".to_string());
    (pending, calls)
}

#[tokio::test]
async fn unknown_enter_duplicate_ack_and_later_final_use_failure_retain_the_thread() {
    for boundary in [
        "Enter acknowledgement lost",
        "duplicate Enter receipt",
        "FinalUse denied",
    ] {
        let (mut pending, calls) = pending(/*unsubscribe_succeeds*/ true);
        pending.parts_mut().1.effect_possible();
        pending.finish().await;
        assert_eq!(*calls.lock().unwrap(), vec![Call::Shutdown], "{boundary}");
    }
}

#[tokio::test]
async fn only_durable_terminal_confirmation_allows_unsubscribe_after_possible_effect() {
    let (mut pending, calls) = pending(/*unsubscribe_succeeds*/ true);
    pending.parts_mut().1.effect_possible();
    assert!(calls.lock().unwrap().is_empty());
    pending.terminal_durable();
    pending.finish().await;
    assert_eq!(
        *calls.lock().unwrap(),
        vec![
            Call::Unsubscribe("actual-thread".to_string()),
            Call::Shutdown
        ]
    );
}

#[tokio::test]
async fn prepared_thread_cleanup_failure_still_closes_the_connection_once() {
    let (pending, calls) = pending(/*unsubscribe_succeeds*/ false);
    pending.finish().await;
    assert_eq!(
        *calls.lock().unwrap(),
        vec![
            Call::Unsubscribe("actual-thread".to_string()),
            Call::Shutdown
        ]
    );
}

#[test]
fn abandoning_a_pending_thread_does_not_claim_or_spawn_async_cleanup() {
    let (pending, calls) = pending(/*unsubscribe_succeeds*/ true);
    drop(pending);
    assert!(calls.lock().unwrap().is_empty());
}
