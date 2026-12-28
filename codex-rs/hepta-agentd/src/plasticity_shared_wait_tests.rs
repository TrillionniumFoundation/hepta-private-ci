//! Waiting for the sole learning writer cannot extend time or lifecycle authority.

use std::future::Future;
use std::sync::Arc;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use codex_hepta_intelligence::TopologyPlasticityProductErrorV1;
use codex_hepta_intelligence::topology_admission_signing_payload_v1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_types::Digest32;

use crate::AgentdTopologyHostErrorV1;
use crate::PlasticityRuntimeCallErrorV1;

use super::support::Fixture;
use super::support::topology_request;
use super::terminal::WitnessMode;

#[derive(Clone, Copy)]
enum DuringWait {
    EvidenceExpires,
    GenerationFenced,
    OwnerCancelled,
}

async fn rejects_after_wait(change: DuringWait) {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let head = fixture.append_decision("shared-plasticity-wait", Digest32::ZERO);
    let mut request = topology_request(&fixture, head);
    let valid_at = crate::authbus_ingress::now_ms().expect("native clock");
    let expires_at = valid_at + 3_000;
    if matches!(change, DuringWait::EvidenceExpires) {
        let payload = topology_admission_signing_payload_v1(&request.admission);
        request.observer_attestation =
            fixture
                .signing
                .sign_until(LearningEvidenceRoleV1::Observer, &payload, expires_at);
        fixture
            .signing
            .verifier
            .verify(
                LearningEvidenceRoleV1::Observer,
                &request.observer_attestation,
                &payload,
                valid_at,
            )
            .expect("evidence is current before entering the queue");
    }
    let proposal_before = fixture.proposal_bytes();
    let ledger_path = fixture.root.path().join("learning/ledger");
    let witness_path = fixture.root.path().join("learning/witness");
    let ledger_before = std::fs::read(&ledger_path).expect("ledger bytes");
    let witness_before = std::fs::read(&witness_path).expect("witness bytes");
    let task = fixture.start();
    let learning = Arc::clone(&fixture.learning);
    let (entered, entered_rx) = tokio::sync::oneshot::channel();
    let (release, release_rx) = std::sync::mpsc::channel();
    let writer = tokio::task::spawn_blocking(move || {
        learning
            .with_writer(|_writer| {
                entered.send(()).expect("writer acquired");
                release_rx.recv_timeout(Duration::from_secs(/*secs*/ 10))
            })
            .expect("same writer lock")
            .expect("bounded writer release")
    });
    entered_rx
        .await
        .expect("lock held before the real producer");
    let mut pending = Box::pin(
        fixture
            .state
            .submit_topology_plasticity_v1(request, valid_at),
    );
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

    match change {
        DuringWait::EvidenceExpires => {
            assert!(crate::authbus_ingress::now_ms().expect("clock") <= expires_at);
            tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
                while crate::authbus_ingress::now_ms().expect("clock") <= expires_at {
                    tokio::time::sleep(Duration::from_millis(/*millis*/ 5)).await;
                }
            })
            .await
            .expect("evidence expires while the writer remains locked");
        }
        DuringWait::GenerationFenced => fixture.state.mark_fenced(),
        DuringWait::OwnerCancelled => fixture.cancellation.cancel(),
    }
    release
        .send(())
        .expect("release the same writer without appending");
    writer.await.expect("writer completion");
    let error = pending
        .await
        .expect_err("no stale queued authority can commit");
    match change {
        DuringWait::EvidenceExpires => assert!(matches!(
            error,
            PlasticityRuntimeCallErrorV1::Topology(AgentdTopologyHostErrorV1::Product(
                TopologyPlasticityProductErrorV1::ObserverEvidence(
                    SignedEvidenceError::ValidityWindow
                )
            ))
        )),
        DuringWait::GenerationFenced | DuringWait::OwnerCancelled => {
            assert!(matches!(error, PlasticityRuntimeCallErrorV1::Unavailable))
        }
    }
    assert_eq!(fixture.proposal_bytes(), proposal_before);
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

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn shared_plasticity_uses_native_time_after_waiting_for_the_owner() {
    rejects_after_wait(DuringWait::EvidenceExpires).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn shared_plasticity_rechecks_generation_fence_after_waiting_for_the_owner() {
    rejects_after_wait(DuringWait::GenerationFenced).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn shared_plasticity_rechecks_cancellation_after_waiting_for_the_owner() {
    rejects_after_wait(DuringWait::OwnerCancelled).await;
}
