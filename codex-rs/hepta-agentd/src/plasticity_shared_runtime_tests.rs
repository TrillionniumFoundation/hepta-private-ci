//! The production sink, bounded queue and actual proposal files share one owner.

use std::future::Future;
use std::sync::Arc;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::DurableLedgerError;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerRecovery;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_plasticity::AppendDisposition;
use codex_hepta_types::Digest32;

use super::PlasticityRuntimeCallErrorV1;
use crate::AgentdTopologyHostErrorV1;

#[path = "plasticity_shared_runtime_test_support.rs"]
mod support;
use crate::intuition_policy::shared_terminal_runtime_tests::support as terminal;

use support::Fixture;
use support::topology_request;
use terminal::WitnessMode;
use terminal::digest;

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn shared_plasticity_rechecks_the_locked_owner_head_and_commits_exact_retry_once() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let first_head = fixture.append_decision("shared-plasticity-first", Digest32::ZERO);
    let stale = topology_request(&fixture, first_head);
    let proposal_before = fixture.proposal_bytes();
    let task = fixture.start();

    let next = terminal::decision("shared-plasticity-next");
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&next).expect("Decision payload"),
    );
    let learning = Arc::clone(&fixture.learning);
    let (entered, entered_rx) = tokio::sync::oneshot::channel();
    let (release, release_rx) = std::sync::mpsc::channel();
    let writer = tokio::task::spawn_blocking(move || {
        learning
            .with_writer(|writer| {
                entered.send(()).expect("writer acquired");
                release_rx
                    .recv_timeout(Duration::from_secs(/*secs*/ 5))
                    .expect("bounded release");
                writer.append_decision(
                    first_head,
                    next,
                    &evidence,
                    crate::authbus_ingress::now_ms().expect("native clock"),
                )
            })
            .expect("same writer lock")
            .expect("concurrent actual Decision")
    });
    entered_rx.await.expect("lock held before proposal");
    let mut pending = Box::pin(fixture.handle.propose_topology(stale, /*now*/ 0));
    assert!(
        pending
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        while fixture.handle.sender.capacity() != fixture.handle.sender.max_capacity() {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("owner dequeued and is waiting for the held writer");
    release.send(()).expect("append then release same writer");
    let next_append = writer.await.expect("writer completion");
    assert!(matches!(
        pending.await,
        Err(PlasticityRuntimeCallErrorV1::Topology(
            AgentdTopologyHostErrorV1::AdmissionDrift
        ))
    ));
    assert_eq!(fixture.proposal_bytes(), proposal_before);

    let ledger_path = fixture.root.path().join("learning/ledger");
    let witness_path = fixture.root.path().join("learning/witness");
    let ledger_before = std::fs::read(&ledger_path).expect("ledger bytes");
    let witness_before = std::fs::read(&witness_path).expect("witness bytes");
    let witness = fixture
        .learning
        .with_writer(|writer| writer.witness_frontier())
        .expect("same writer")
        .expect("actual witness");
    let second_writer = DurableLedger::recover(
        std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .open(&ledger_path)
            .expect("existing ledger"),
        digest("native-ledger-binding"),
        /*max_records*/ 64,
        LedgerRecovery::Acknowledged(witness.anchor),
    );
    assert!(matches!(second_writer, Err(DurableLedgerError::Busy)));
    let request = topology_request(&fixture, next_append.chain_digest);
    let (first, second) = tokio::join!(
        fixture
            .state
            .submit_topology_plasticity_v1(request.clone(), /*now*/ 0),
        fixture
            .state
            .submit_topology_plasticity_v1(request, /*now*/ 0),
    );
    let mut first = first.expect("first real producer result");
    let mut second = second.expect("second real producer result");
    assert!(matches!(
        (first.durable.disposition, second.durable.disposition),
        (AppendDisposition::Inserted, AppendDisposition::Unchanged)
            | (AppendDisposition::Unchanged, AppendDisposition::Inserted)
    ));
    assert_eq!(first.durable.sequence, 1);
    first.durable.disposition = AppendDisposition::Unchanged;
    second.durable.disposition = AppendDisposition::Unchanged;
    assert_eq!(first, second);
    assert_eq!(
        std::fs::read(ledger_path).expect("ledger bytes"),
        ledger_before
    );
    assert_eq!(
        std::fs::read(witness_path).expect("witness bytes"),
        witness_before
    );
    fixture.cancellation.cancel();
    task.await.expect("owner task").expect("owner shutdown");
}

#[path = "plasticity_shared_wait_tests.rs"]
mod wait_tests;
