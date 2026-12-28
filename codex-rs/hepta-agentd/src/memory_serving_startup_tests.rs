use pretty_assertions::assert_eq;

use std::cell::Cell;

use super::*;

#[tokio::test]
async fn ready_gate_executes_the_factory_only_after_release() {
    let stop = CancellationToken::new();
    let ready = CancellationToken::new();
    let calls = Cell::new(0);
    let work = run_after_ready(stop, ready.clone(), |_| async {
        calls.set(calls.get() + 1);
        Ok(())
    });
    tokio::pin!(work);
    tokio::select! {
        biased;
        _ = &mut work => panic!("factory ran before Agentd startup completed"),
        _ = tokio::task::yield_now() => {},
    }
    assert_eq!(calls.get(), 0);
    ready.cancel();
    work.await.expect("released service");
    assert_eq!(calls.get(), 1);
}

#[tokio::test]
async fn failed_startup_drops_the_factory_without_execution() {
    let stop = CancellationToken::new();
    stop.cancel();
    let calls = Cell::new(0);
    run_after_ready(stop, CancellationToken::new(), |_| async {
        calls.set(calls.get() + 1);
        Ok(())
    })
    .await
    .expect("cancelled unopened service");
    assert_eq!(calls.get(), 0);
}

#[tokio::test]
async fn stop_takes_precedence_when_release_and_shutdown_are_both_ready() {
    let stop = CancellationToken::new();
    let ready = CancellationToken::new();
    stop.cancel();
    ready.cancel();
    let calls = Cell::new(0);
    run_after_ready(stop, ready, |_| async {
        calls.set(calls.get() + 1);
        Ok(())
    })
    .await
    .expect("shutdown wins");
    assert_eq!(calls.get(), 0);
}
