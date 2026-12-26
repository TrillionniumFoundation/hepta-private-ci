use pretty_assertions::assert_eq;

use std::cell::Cell;
use std::cell::RefCell;

use super::*;

#[test]
fn failed_parent_startup_cannot_release_the_readiness_gate() {
    let shutdown = CancellationToken::new();
    let service_stop = shutdown.child_token();
    let ready = startup_readiness_gate_v1();
    shutdown.cancel();
    assert!(service_stop.is_cancelled());
    assert!(!ready.is_cancelled());
    ready.cancel();
    assert!(ready.is_cancelled());
}

#[tokio::test]
async fn initial_fence_rejects_without_polling_owner_validation() {
    let polled = Cell::new(false);
    let result = fenced_startup(
        || Err(rejected()),
        async {
            polled.set(true);
            Ok(())
        },
        MEMORY_STARTUP_DEADLINE,
    )
    .await;
    assert!(result.is_err());
    assert!(!polled.get());
}

fn rejected() -> AgentdError {
    AgentdError::GenerationFenced("test generation changed".to_string())
}

#[tokio::test]
async fn owner_denial_never_becomes_startup_success() {
    let calls = Cell::new(0);
    let result = fenced_startup(
        || {
            calls.set(calls.get() + 1);
            Ok(())
        },
        async { Err(AgentdError::Protocol("owner unavailable".to_string())) },
        MEMORY_STARTUP_DEADLINE,
    )
    .await;
    assert!(result.is_err());
    assert_eq!(calls.get(), 1);
}

#[tokio::test]
async fn generation_change_during_validation_rejects_before_attachment() {
    let calls = Cell::new(0);
    let result = fenced_startup(
        || {
            calls.set(calls.get() + 1);
            if calls.get() == 1 {
                Ok(())
            } else {
                Err(rejected())
            }
        },
        async { Ok(()) },
        MEMORY_STARTUP_DEADLINE,
    )
    .await;
    assert!(result.is_err());
    assert_eq!(calls.get(), 2);
}

#[tokio::test]
async fn successful_validation_is_bracketed_by_both_generation_checks() {
    let events = RefCell::new(Vec::new());
    fenced_startup(
        || {
            events.borrow_mut().push("fence");
            Ok(())
        },
        async {
            events.borrow_mut().push("owner");
            Ok(())
        },
        MEMORY_STARTUP_DEADLINE,
    )
    .await
    .expect("ordered startup checks");
    assert_eq!(*events.borrow(), ["fence", "owner", "fence"]);
}

#[tokio::test]
async fn unavailable_owner_times_out_without_a_post_validation_acknowledgement() {
    let calls = Cell::new(0);
    let result = fenced_startup(
        || {
            calls.set(calls.get() + 1);
            Ok(())
        },
        std::future::pending(),
        Duration::from_millis(1),
    )
    .await;
    assert!(matches!(result, Err(AgentdError::Protocol(_))));
    assert_eq!(calls.get(), 1);
}
