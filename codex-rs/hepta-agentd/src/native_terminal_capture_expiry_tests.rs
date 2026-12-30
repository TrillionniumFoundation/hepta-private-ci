//! Controlled clocks exercise the existing durable writer and Memory owners.
//! These are admission regressions, not live user/provider or model experiments.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;

use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_memory::CognitiveStoreError;

use crate::SharedTerminalCellError;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1 as Recovery;
use crate::intuition_policy::shared_terminal_runtime_tests::capture::support::Capture;
use crate::shared_terminal_clock::SharedTerminalClockV1;

enum ClockAdvance {
    BeforeExpiry,
    AtExpiry,
}

struct LockedAppend {
    before: Vec<LedgerRecord>,
    after: Vec<LedgerRecord>,
    result: Result<AppendReceipt, Error>,
}

async fn append_after_controlled_writer_wait(advance: ClockAdvance) -> LockedAppend {
    let mut capture = Capture::new().await;
    let actual_now = crate::authbus_ingress::now_ms().expect("real pre-read clock");
    capture.grant.expires_at_unix_seconds =
        i64::try_from(actual_now / 1_000).expect("seconds") + 20;
    capture.source = capture
        .fixture
        .source
        .grant_shared_experience(
            &capture.access,
            &capture.grant,
            capture.source.policy_revision(),
        )
        .await
        .expect("current bounded Replay grant");
    let owner = capture.fixture.owner.take().expect("sole runtime owner");
    let prepared = owner
        .prepare_native_terminal(
            capture.source.policy_id().clone(),
            capture.observation.clone(),
            capture.original.clone(),
            &capture.fixture.state,
            &capture.fixture.cancellation,
        )
        .await
        .expect("actual source and original Decision preparation");
    // The real source read completes before the competing writer owns the lock.
    let source = owner
        .replay
        .read_source(capture.source.policy_id())
        .await
        .expect("live Replay source");
    let signed = capture.signed(
        prepared.binding(),
        /*censored*/ false,
        actual_now + 30_000,
    );
    let before = capture.records();
    let expiry_ms =
        u64::try_from(source.expires_at_unix_seconds()).expect("positive expiry") * 1_000;
    let resumed_now = match advance {
        ClockAdvance::BeforeExpiry => expiry_ms - 1,
        ClockAdvance::AtExpiry => expiry_ms,
    };
    let clock = Arc::new(AtomicU64::new(actual_now));
    let reads = Arc::new(AtomicUsize::new(/*v*/ 0));
    let sampled = Arc::new(AtomicU64::new(/*v*/ 0));
    let blocker_owns_writer = Arc::new(AtomicBool::new(/*v*/ false));
    let (locked_tx, locked_rx) = mpsc::sync_channel(/*bound*/ 1);
    let (release_tx, release_rx) = mpsc::sync_channel(/*bound*/ 1);
    let learning = Arc::clone(&capture.fixture.learning);
    let blocker_flag = Arc::clone(&blocker_owns_writer);
    let blocker = std::thread::spawn(move || {
        learning
            .with_writer(|_| {
                blocker_flag.store(/*val*/ true, Ordering::SeqCst);
                locked_tx.send(()).expect("lock acquired signal");
                release_rx
                    .recv_timeout(Duration::from_secs(/*secs*/ 5))
                    .expect("controlled writer release");
                blocker_flag.store(/*val*/ false, Ordering::SeqCst);
            })
            .expect("actual writer lock")
    });
    locked_rx
        .recv_timeout(Duration::from_secs(/*secs*/ 5))
        .expect("writer is held before commit starts");

    let (started_tx, started_rx) = mpsc::sync_channel(/*bound*/ 1);
    let state = Arc::clone(&capture.fixture.state);
    let cancellation = capture.fixture.cancellation.clone();
    let operation_clock = Arc::clone(&clock);
    let operation_reads = Arc::clone(&reads);
    let operation_sampled = Arc::clone(&sampled);
    let operation = std::thread::spawn(move || {
        started_tx.send(()).expect("commit starts behind writer");
        owner.append_native_terminal(&source, &prepared, signed, &state, &cancellation, || {
            assert!(
                !blocker_owns_writer.load(Ordering::SeqCst),
                "clock must be sampled after writer acquisition"
            );
            operation_reads.fetch_add(/*val*/ 1, Ordering::SeqCst);
            let now = operation_clock.load(Ordering::SeqCst);
            operation_sampled.store(now, Ordering::SeqCst);
            Ok(now)
        })
    });
    started_rx
        .recv_timeout(Duration::from_secs(/*secs*/ 5))
        .expect("commit invocation started");
    assert_eq!(reads.load(Ordering::SeqCst), 0);
    // Advance without sleeping; the existing writer cannot admit until release.
    clock.store(resumed_now, Ordering::SeqCst);
    release_tx.send(()).expect("release competing writer");
    blocker.join().expect("lock owner joins");
    let result = operation.join().expect("commit joins");
    assert_eq!(reads.load(Ordering::SeqCst), 1);
    assert_eq!(sampled.load(Ordering::SeqCst), resumed_now);
    LockedAppend {
        before,
        after: capture.records(),
        result,
    }
}

#[tokio::test]
async fn native_capture_source_expiry_during_writer_wait_refuses_before_append() {
    let value = append_after_controlled_writer_wait(ClockAdvance::AtExpiry).await;
    let Err(Error::CaptureRefused(reason)) = value.result else {
        panic!("expired source must be refused before append");
    };
    assert!(matches!(
        *reason,
        Error::Cell(SharedTerminalCellError::Source(
            CognitiveStoreError::AccessDenied(_)
        ))
    ));
    assert_eq!(value.after, value.before);
}

#[tokio::test]
async fn native_capture_still_valid_after_writer_wait_appends_once() {
    let value = append_after_controlled_writer_wait(ClockAdvance::BeforeExpiry).await;
    let receipt = value.result.expect("one millisecond before source expiry");
    assert_eq!(value.after.len(), value.before.len() + 1);
    assert_eq!(&value.after[..value.before.len()], value.before.as_slice());
    assert_eq!(
        value
            .after
            .last()
            .expect("actual appended record")
            .event_digest,
        receipt.event_digest
    );
}

#[tokio::test]
async fn native_capture_post_append_revocation_preserves_exact_acknowledgement() {
    let mut capture = Capture::new().await;
    let owner = capture.fixture.owner.take().expect("sole runtime owner");
    let prepared = owner
        .prepare_native_terminal(
            capture.source.policy_id().clone(),
            capture.observation.clone(),
            capture.original.clone(),
            &capture.fixture.state,
            &capture.fixture.cancellation,
        )
        .await
        .expect("capture preparation");
    let source = owner
        .replay
        .read_source(capture.source.policy_id())
        .await
        .expect("current Replay source");
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let signed = capture.signed(prepared.binding(), /*censored*/ false, now + 30_000);
    let append = owner
        .append_native_terminal(
            &source,
            &prepared,
            signed,
            &capture.fixture.state,
            &capture.fixture.cancellation,
            || {
                SharedTerminalClockV1::NativeMilliseconds
                    .now()
                    .map_err(Error::from)
            },
        )
        .expect("actual durable append before revocation");
    let committed = capture.records();
    capture
        .fixture
        .source
        .revoke_shared_experience(&capture.access, &capture.source)
        .await
        .expect("source is genuinely revoked after append");
    let error = owner
        .revalidate_native_capture_ack(&prepared, append.clone())
        .await
        .expect_err("current use ends; historical ACK remains");
    let Some(Recovery::LedgerAcknowledged(recovered)) = error.recovery() else {
        panic!("exact durable acknowledgement must survive");
    };
    assert_eq!(recovered, append);
    assert_eq!(capture.records(), committed);
}
