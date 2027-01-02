//! In-memory task/permit controls only: no model, source writer or control socket.

use std::future::pending;
use std::time::Duration;

use codex_hepta_agent_protocol::MemoryCellReadSnapshot;
use codex_hepta_agent_protocol::MemoryCellReadState;
use tokio::sync::oneshot;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

use super::NativeMemoryLifecycle;
use crate::AgentdError;
use crate::RuntimeTasks;
use crate::native_memory_process::NativeMemoryProcessTerminal;

#[tokio::test]
async fn normal_queue_drain_waits_for_completion_and_host_join() {
    let cancellation = CancellationToken::new();
    let lifecycle = NativeMemoryLifecycle::new(cancellation);
    let host = CancellationToken::new();
    let mut tasks = RuntimeTasks::new(host.clone(), Duration::from_secs(/*secs*/ 1)).unwrap();
    tasks
        .spawn_required(
            "native-memory-owner",
            lifecycle.prepare_worker(host.clone()).unwrap(),
        )
        .unwrap();
    let (started, ready) = oneshot::channel();
    let (release, released) = oneshot::channel();
    let mut permit = lifecycle.acquire().unwrap();
    permit.begin_admission();
    lifecycle
        .submit(permit, async move {
            started.send(()).unwrap();
            released.await.unwrap();
            Ok(())
        })
        .unwrap();
    ready.await.unwrap();
    lifecycle.begin_drain();
    assert!(!lifecycle.is_drained());
    release.send(()).unwrap();
    timeout(Duration::from_secs(/*secs*/ 1), async {
        while !lifecycle.is_drained() {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    assert!(
        !lifecycle
            .state
            .acknowledged
            .load(std::sync::atomic::Ordering::SeqCst)
    );
    host.cancel();
    tasks
        .run_until(pending::<Result<(), AgentdError>>())
        .await
        .unwrap();
    lifecycle.require_shutdown_acknowledged().unwrap();
}

#[tokio::test]
async fn host_cancel_reaches_and_joins_cooperative_work() {
    let cancellation = CancellationToken::new();
    let lifecycle = NativeMemoryLifecycle::new(cancellation.clone());
    let host = CancellationToken::new();
    let mut tasks = RuntimeTasks::new(host.clone(), Duration::from_secs(/*secs*/ 1)).unwrap();
    tasks
        .spawn_required(
            "native-memory-owner",
            lifecycle.prepare_worker(host.clone()).unwrap(),
        )
        .unwrap();
    let (started, ready) = oneshot::channel();
    let (completed, completion) = oneshot::channel();
    let mut permit = lifecycle.acquire().unwrap();
    permit.begin_admission();
    lifecycle
        .submit(permit, async move {
            started.send(()).unwrap();
            cancellation.cancelled().await;
            completed.send(()).unwrap();
            Ok(())
        })
        .unwrap();
    ready.await.unwrap();
    tasks.run_until(async { Ok(()) }).await.unwrap();
    completion.await.unwrap();
    lifecycle.require_shutdown_acknowledged().unwrap();
}

#[tokio::test]
async fn admission_in_progress_is_counted_until_its_call_finishes() {
    let cancellation = CancellationToken::new();
    let lifecycle = NativeMemoryLifecycle::new(cancellation.clone());
    let host = CancellationToken::new();
    let mut tasks = RuntimeTasks::new(host.clone(), Duration::from_secs(/*secs*/ 1)).unwrap();
    tasks
        .spawn_required(
            "native-memory-owner",
            lifecycle.prepare_worker(host.clone()).unwrap(),
        )
        .unwrap();
    let mut permit = lifecycle.acquire().unwrap();
    permit.begin_admission();
    let shutdown = tokio::spawn(async move { tasks.run_until(async { Ok(()) }).await });
    cancellation.cancelled().await;
    assert!(!lifecycle.is_drained());
    assert!(
        !lifecycle
            .state
            .acknowledged
            .load(std::sync::atomic::Ordering::SeqCst)
    );
    // This controlled call finished without scheduling work. No durable owner
    // or authorization result is manufactured by this fixture.
    permit.completed();
    drop(permit);
    shutdown.await.unwrap().unwrap();
    lifecycle.require_shutdown_acknowledged().unwrap();
}

#[tokio::test]
async fn generic_host_abort_cannot_supply_a_native_owner_acknowledgement() {
    let cancellation = CancellationToken::new();
    let lifecycle = NativeMemoryLifecycle::new(cancellation.clone());
    let host = CancellationToken::new();
    let mut tasks = RuntimeTasks::new(host.clone(), Duration::from_millis(/*millis*/ 10)).unwrap();
    tasks
        .spawn_required(
            "native-memory-owner",
            lifecycle.prepare_worker(host).unwrap(),
        )
        .unwrap();
    let (started, ready) = oneshot::channel();
    let mut permit = lifecycle.acquire().unwrap();
    permit.begin_admission();
    lifecycle
        .submit(permit, async move {
            started.send(()).unwrap();
            pending::<Result<(), AgentdError>>().await
        })
        .unwrap();
    ready.await.unwrap();
    let generic_outcome = tasks.run_until(async { Ok(()) }).await;
    assert!(generic_outcome.is_ok());
    assert!(cancellation.is_cancelled());
    assert!(
        generic_outcome
            .and(lifecycle.require_shutdown_acknowledged())
            .is_err()
    );
}

fn running_snapshot() -> MemoryCellReadSnapshot {
    MemoryCellReadSnapshot {
        invocation_id: "memory:lifecycle:terminal".to_string(),
        state: MemoryCellReadState::Running,
        text: None,
        execution_json: None,
        execution_sha256: None,
        source_commit_event_id: None,
        refusal: None,
    }
}

#[tokio::test]
async fn confirmed_rejections_keep_normal_owner_shutdown() {
    for terminal in [
        NativeMemoryProcessTerminal::NotStarted,
        NativeMemoryProcessTerminal::Joined,
    ] {
        let lifecycle = NativeMemoryLifecycle::new(CancellationToken::new());
        let host = CancellationToken::new();
        let mut tasks = RuntimeTasks::new(host.clone(), Duration::from_secs(/*secs*/ 1)).unwrap();
        tasks
            .spawn_required(
                "native-memory-owner",
                lifecycle.prepare_worker(host).unwrap(),
            )
            .unwrap();
        let (completed, completion) = oneshot::channel();
        let mut permit = lifecycle.acquire().unwrap();
        permit.begin_admission();
        lifecycle
            .submit(permit, async move {
                let mut record = running_snapshot();
                let outcome = super::super::complete_native_memory_record(
                    &mut record,
                    Err(terminal.rejection("controlled refusal".to_string())),
                );
                completed.send(record).unwrap();
                outcome
            })
            .unwrap();
        let record = completion.await.unwrap();
        assert_eq!(record.state, MemoryCellReadState::Rejected);
        assert_eq!(
            record.refusal.as_deref(),
            Some("native memory rejected: controlled refusal")
        );
        tasks.run_until(async { Ok(()) }).await.unwrap();
        lifecycle.require_shutdown_acknowledged().unwrap();
    }
}

#[tokio::test]
async fn unconfirmed_execution_keeps_indeterminate_and_no_acknowledgement() {
    let cancellation = CancellationToken::new();
    let lifecycle = NativeMemoryLifecycle::new(cancellation.clone());
    let host = CancellationToken::new();
    let mut tasks = RuntimeTasks::new(host.clone(), Duration::from_secs(/*secs*/ 1)).unwrap();
    tasks
        .spawn_required(
            "native-memory-owner",
            lifecycle.prepare_worker(host).unwrap(),
        )
        .unwrap();
    let (completed, completion) = oneshot::channel();
    let mut permit = lifecycle.acquire().unwrap();
    permit.begin_admission();
    lifecycle
        .submit(permit, async move {
            let mut record = running_snapshot();
            let outcome = super::super::complete_native_memory_record(
                &mut record,
                Err(NativeMemoryProcessTerminal::Unconfirmed
                    .rejection("controlled unfinished work".to_string())),
            );
            completed.send(record).unwrap();
            outcome
        })
        .unwrap();
    let record = completion.await.unwrap();
    assert_eq!(record.state, MemoryCellReadState::Indeterminate);
    assert_eq!(
        record.refusal.as_deref(),
        Some("native memory terminal outcome is indeterminate: controlled unfinished work")
    );
    assert!(
        tasks
            .run_until(pending::<Result<(), AgentdError>>())
            .await
            .is_err()
    );
    assert!(cancellation.is_cancelled());
    assert!(!lifecycle.is_drained());
    assert!(lifecycle.require_shutdown_acknowledged().is_err());
}
