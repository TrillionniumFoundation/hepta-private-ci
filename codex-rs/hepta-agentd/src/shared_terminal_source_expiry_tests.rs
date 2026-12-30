//! Actual Memory and artifact owners, NativeMilliseconds, and a competing writer.
//! Test identities and two fitted terminal rows are admission fixtures only.

use std::fs::File;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

use crate::PublishedSharedTerminalCandidateV1;
use crate::PublishedSharedTerminalModelV1;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::intuition_policy::shared_terminal_runtime_tests::support::id;
use crate::intuition_policy::shared_terminal_runtime_tests::training::publication_request;
use crate::shared_terminal_clock::SharedTerminalClockV1;
use crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1;

#[path = "shared_terminal_source_expiry_test_support.rs"]
mod support;
use support::SourceWindowFixture;
use support::now_ms;

#[derive(Clone, Copy, Debug)]
enum Stage {
    Publish,
    Load,
    Predict,
}

#[derive(Clone, Copy)]
enum Release {
    WhileValid,
    AtExpiry,
}

enum Prepared {
    Publish(Box<LearningArtifactPublishRequestV1>),
    Load(Box<PublishedSharedTerminalCandidateV1>, File, File),
    Predict(Box<PublishedSharedTerminalModelV1>),
}

async fn prepare(fixture: &mut SourceWindowFixture, stage: Stage) -> Prepared {
    let request = publication_request(&fixture.candidate, now_ms());
    if matches!(stage, Stage::Publish) {
        return Prepared::Publish(Box::new(request));
    }
    let check = |candidate: &SharedTerminalCandidateV1, _| {
        SharedTerminalRuntimeOwnerV1::revalidate_candidate(
            &fixture.capture.fixture.learning,
            candidate,
            &fixture.capture.fixture.state,
            &fixture.capture.fixture.cancellation,
        )
    };
    let published = fixture
        .owner
        .replay
        .publish_with_ledger_check(
            fixture.candidate.clone(),
            &mut fixture.owner.artifacts,
            request,
            SharedTerminalClockV1::NativeMilliseconds,
            check,
        )
        .await
        .expect("real publication before the competing wait");
    let (snapshot, payload) = fixture.files();
    if matches!(stage, Stage::Load) {
        return Prepared::Load(Box::new(published), snapshot, payload);
    }
    let loaded = fixture
        .owner
        .replay
        .load_with_ledger_check(
            published,
            snapshot,
            payload,
            &fixture.owner.artifacts,
            SharedTerminalClockV1::NativeMilliseconds,
            check,
        )
        .await
        .expect("actual published cold load before the competing wait");
    Prepared::Predict(Box::new(loaded))
}

async fn exercise(stage: Stage, release: Release) -> Result<(), SharedTerminalCellError> {
    let mut fixture = SourceWindowFixture::new().await;
    let prepared = prepare(&mut fixture, stage).await;
    let before = fixture.capture.records();
    let registry_before = fixture.owner.artifacts.registry().records().to_vec();
    let expiry = u64::try_from(fixture.capture.source.expires_at_unix_seconds())
        .expect("positive native expiry")
        * 1_000;
    assert!(
        now_ms() < expiry,
        "pre-wait fixture must still have a live grant"
    );
    let target_check = if matches!(stage, Stage::Load) { 2 } else { 1 };
    let reached = Arc::new(AtomicBool::new(/*v*/ false));
    let holding = Arc::new(AtomicBool::new(/*v*/ false));
    let (start_tx, start_rx) = mpsc::sync_channel(/*bound*/ 1);
    let (locked_tx, locked_rx) = mpsc::sync_channel(/*bound*/ 1);
    let (attempt_tx, attempt_rx) = mpsc::sync_channel(/*bound*/ 1);
    let (release_tx, release_rx) = mpsc::sync_channel(/*bound*/ 1);
    let learning = Arc::clone(&fixture.capture.fixture.learning);
    let held = Arc::clone(&holding);
    let blocker = std::thread::spawn(move || {
        start_rx
            .recv_timeout(Duration::from_secs(/*secs*/ 10))
            .expect("source read reaches target boundary");
        learning
            .with_writer(|_| {
                held.store(/*val*/ true, Ordering::SeqCst);
                locked_tx.send(()).expect("real writer acquired");
                release_rx
                    .recv_timeout(Duration::from_secs(/*secs*/ 10))
                    .expect("bounded controlled release");
                held.store(/*val*/ false, Ordering::SeqCst);
            })
            .expect("same production writer lock");
    });
    let controller = std::thread::spawn(move || {
        attempt_rx
            .recv_timeout(Duration::from_secs(/*secs*/ 10))
            .expect("use attempts the held writer");
        if matches!(release, Release::AtExpiry) {
            let limit = Instant::now() + Duration::from_secs(/*secs*/ 10);
            while now_ms() < expiry {
                assert!(Instant::now() < limit, "native expiry wait stays bounded");
                std::thread::sleep(Duration::from_millis(/*millis*/ 1));
            }
        } else {
            assert!(now_ms() < expiry, "positive control releases a live source");
        }
        let released_at = now_ms();
        release_tx.send(()).expect("release real writer");
        released_at
    });
    let mut checks = 0;
    let check = |candidate: &SharedTerminalCandidateV1, _| {
        checks += 1;
        if checks == target_check {
            // This callback is entered only after the real Memory read/equality
            // check. For Load, target its second check after pinned file reads.
            start_tx.send(()).expect("start competing writer");
            locked_rx
                .recv_timeout(Duration::from_secs(/*secs*/ 10))
                .expect("writer is actually held");
            assert!(holding.load(Ordering::SeqCst));
            reached.store(/*val*/ true, Ordering::SeqCst);
            attempt_tx
                .send(())
                .expect("about to wait on the actual writer");
        }
        SharedTerminalRuntimeOwnerV1::revalidate_candidate(
            &fixture.capture.fixture.learning,
            candidate,
            &fixture.capture.fixture.state,
            &fixture.capture.fixture.cancellation,
        )
    };
    let result = match prepared {
        Prepared::Publish(request) => fixture
            .owner
            .replay
            .publish_with_ledger_check(
                fixture.candidate.clone(),
                &mut fixture.owner.artifacts,
                *request,
                SharedTerminalClockV1::NativeMilliseconds,
                check,
            )
            .await
            .map(|_| ()),
        Prepared::Load(published, snapshot, payload) => fixture
            .owner
            .replay
            .load_with_ledger_check(
                *published,
                snapshot,
                payload,
                &fixture.owner.artifacts,
                SharedTerminalClockV1::NativeMilliseconds,
                check,
            )
            .await
            .map(|_| ()),
        Prepared::Predict(mut model) => fixture
            .owner
            .replay
            .predict_with_ledger_check(
                &mut model,
                &fixture.owner.artifacts,
                &id("source-window-state"),
                &id("read"),
                SharedTerminalClockV1::NativeMilliseconds,
                check,
            )
            .await
            .map(|prediction| {
                assert_eq!(prediction.value, FixedQ32::ONE);
                assert_eq!(prediction.authority, AuthorityPosture::DENY_ALL);
            }),
    };
    blocker.join().expect("real writer thread completes");
    let released_at = controller.join().expect("controlled release completes");
    assert!(
        reached.load(Ordering::SeqCst),
        "the tested post-Memory wait actually ran"
    );
    assert_eq!(fixture.capture.records(), before);
    if matches!(release, Release::AtExpiry) {
        assert!(released_at >= expiry);
        assert_eq!(
            fixture.owner.artifacts.registry().records(),
            registry_before.as_slice()
        );
    } else {
        assert!(released_at < expiry);
    }
    result
}

#[tokio::test]
async fn native_source_expiry_during_writer_wait_refuses_publish_load_and_predict() {
    for stage in [Stage::Publish, Stage::Load, Stage::Predict] {
        let result = exercise(stage, Release::AtExpiry).await;
        assert!(
            matches!(
                result,
                Err(SharedTerminalCellError::Source(
                    CognitiveStoreError::AccessDenied(_)
                ))
            ),
            "expired {stage:?} must refuse current use without a new publication acknowledgement"
        );
    }
}

#[tokio::test]
async fn native_source_still_valid_after_writer_wait_allows_publish_load_and_predict() {
    for stage in [Stage::Publish, Stage::Load, Stage::Predict] {
        exercise(stage, Release::WhileValid)
            .await
            .expect("live source survives the same competing owner wait");
    }
}
