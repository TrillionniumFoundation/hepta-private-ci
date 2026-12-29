//! Native owner/config tests with actual Fleet, Memory and durable ledger files.
//! Test credentials and readiness notifications do not claim a live user session.

use std::future::Future;
use std::sync::Arc;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use crate::AgentdSharedReplayHostV1;
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1 as Recovery;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

#[path = "shared_terminal_subset_tests.rs"]
mod subset;
#[path = "shared_terminal_runtime_test_support.rs"]
pub(crate) mod support;
use support::Fixture;
use support::WitnessMode;
use support::artifact_owner;
use support::decision;
use support::digest;
use support::id;
use support::learning;

#[tokio::test]
async fn native_reads_the_existing_product_sink_and_appends_ms_signed_outcome() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let request = decision("same-writer");
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request).expect("Decision payload"),
    );
    // This is the same synchronous sink method called by the production
    // intuition host's commit_v3, before the native actor starts.
    let committed = fixture
        .learning
        .append_decision(
            Digest32::ZERO,
            request.clone(),
            evidence,
            crate::authbus_ingress::now_ms().expect("current clock"),
        )
        .expect("production sink append");
    let task = fixture.start();
    let Reply::Snapshot(snapshot) = fixture
        .handle
        .call(Request::Snapshot)
        .await
        .expect("native snapshot")
    else {
        panic!("expected snapshot")
    };
    assert_eq!(snapshot.records().len(), 1);
    assert_eq!(snapshot.records()[0].event_digest, committed.event_digest);
    assert_eq!(snapshot.records()[0].chain_digest, committed.chain_digest);
    let now = fixture.signing.now;
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id("same-writer.outcome-record"),
        outcome_id: id("same-writer.outcome"),
        episode_id: request.episode_id,
        observer: fixture.signing.principals[1].clone(),
        observed_at: Some(now - 20),
        value: Some(FixedQ32::ONE),
        unit_profile_digest: digest("native-reward-units"),
        support_digest: digest("native-observation-support"),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now - 10,
            expected_delay_profile_digest: digest("native-delay-profile"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: None,
            finalized_at: Some(now - 5),
        },
    };
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    let Reply::Append(receipt) = fixture
        .handle
        .call(Request::Outcome {
            predecessor: committed.chain_digest,
            outcome: Box::new(outcome),
            evidence: Box::new(evidence),
        })
        .await
        .expect("native Outcome with Unix-ms evidence")
    else {
        panic!("expected append")
    };
    assert_eq!(receipt.sequence.get(), 2);
    let Reply::Snapshot(native) = fixture
        .handle
        .call(Request::Snapshot)
        .await
        .expect("native readback")
    else {
        panic!("expected snapshot")
    };
    let existing = fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("shared owner")
        .expect("snapshot");
    assert_eq!(native.records(), existing.records());
    assert_eq!(existing.records()[1].event_digest, receipt.event_digest);
    fixture.cancellation.cancel();
    task.await
        .expect("task join")
        .expect("clean owner shutdown");
}

#[tokio::test]
async fn native_queue_is_bounded_and_cancelling_a_waiter_preserves_admitted_work() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let request = decision("cancelled-waiter");
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request).expect("payload"),
    );
    let mut pending = Box::pin(fixture.handle.call(Request::Decision {
        predecessor: Digest32::ZERO,
        decision: Box::new(request),
        evidence: Box::new(evidence),
    }));
    assert!(
        pending
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(pending);
    assert!(matches!(
        fixture.handle.call(Request::Snapshot).await,
        Err(Error::Busy)
    ));
    assert!(
        fixture
            .learning
            .with_writer(|writer| writer.snapshot())
            .expect("owner")
            .expect("snapshot")
            .records()
            .is_empty()
    );
    let task = fixture.start();
    let snapshot = tokio::time::timeout(Duration::from_secs(3), async {
        loop {
            match fixture.handle.call(Request::Snapshot).await {
                Err(Error::Busy) => tokio::task::yield_now().await,
                Ok(Reply::Snapshot(snapshot)) => break snapshot,
                _ => panic!("native snapshot failed"),
            }
        }
    })
    .await
    .expect("admitted operation completes");
    assert_eq!(snapshot.records().len(), 1);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_readiness_and_actual_fleet_generation_fence_every_request() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let task = fixture.start();
    assert!(matches!(
        fixture.handle.call(Request::Snapshot).await,
        Err(Error::NotReady)
    ));
    fixture.state.mark_app_server_ready().expect("ready");
    assert!(matches!(
        fixture.handle.call(Request::Snapshot).await,
        Ok(Reply::Snapshot(_))
    ));
    let running_generation = fixture
        .state
        .current_generation()
        .expect("lifecycle generation");
    fixture
        .registry
        .compare_and_transition(
            &fixture.identity.agent_id,
            running_generation,
            AgentLifecycle::Draining,
        )
        .expect("draining");
    assert!(matches!(
        fixture.handle.call(Request::Snapshot).await,
        Err(Error::NotReady)
    ));
    for next in [
        AgentLifecycle::Stopped,
        AgentLifecycle::Starting,
        AgentLifecycle::Running,
    ] {
        let current = fixture
            .registry
            .load_agent(&fixture.identity.agent_id)
            .expect("current control record")
            .lifecycle
            .generation;
        fixture
            .registry
            .compare_and_transition(&fixture.identity.agent_id, current, next)
            .expect("advance supervisor lifecycle");
    }
    assert!(matches!(
        fixture.handle.call(Request::Snapshot).await,
        Err(Error::Agentd(_))
    ));
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_queued_signature_expiry_is_checked_at_owner_use() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let request = decision("expired-queue");
    let payload = decision_signing_payload_v2(&request).expect("payload");
    let before = crate::authbus_ingress::now_ms().expect("clock");
    let expires_at = before + 50;
    let evidence =
        fixture
            .signing
            .sign_until(LearningEvidenceRoleV1::Generator, &payload, expires_at);
    fixture
        .signing
        .verifier
        .verify(
            LearningEvidenceRoleV1::Generator,
            &evidence,
            &payload,
            before,
        )
        .expect("valid before queue delay");
    let mut pending = Box::pin(fixture.handle.call(Request::Decision {
        predecessor: Digest32::ZERO,
        decision: Box::new(request),
        evidence: Box::new(evidence),
    }));
    assert!(
        pending
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    tokio::time::timeout(Duration::from_secs(2), async {
        while crate::authbus_ingress::now_ms().expect("clock") <= expires_at {
            tokio::time::sleep(Duration::from_millis(2)).await;
        }
    })
    .await
    .expect("real evidence expires");
    // Keep the response future while starting the separate owner field.
    let owner = fixture.owner.take().expect("owner");
    let task = tokio::spawn(owner.run(Arc::clone(&fixture.state), fixture.cancellation.clone()));
    let error = pending.await.err().expect("expired queued evidence");
    assert!(matches!(error, Error::Ledger(_)));
    assert!(error.recovery().is_none());
    let Reply::Snapshot(snapshot) = fixture
        .handle
        .call(Request::Snapshot)
        .await
        .expect("snapshot")
    else {
        panic!("expected snapshot")
    };
    assert!(snapshot.records().is_empty());
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_preserves_committed_but_unacknowledged_receipt_on_real_witness_failure() {
    let mut fixture = Fixture::new(WitnessMode::ReadOnly).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let request = decision("witness-failure");
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request).expect("payload"),
    );
    let error = fixture
        .handle
        .call(Request::Decision {
            predecessor: Digest32::ZERO,
            decision: Box::new(request),
            evidence: Box::new(evidence),
        })
        .await
        .err()
        .expect("read-only witness cannot acknowledge");
    let Some(Recovery::LedgerCommittedUnacknowledged(receipt)) = error.recovery() else {
        panic!("must retain exact committed receipt without promoting it to ACK")
    };
    let Reply::Snapshot(snapshot) = fixture
        .handle
        .call(Request::Snapshot)
        .await
        .expect("ledger readback")
    else {
        panic!("expected snapshot")
    };
    assert_eq!(snapshot.records().len(), 1);
    assert_eq!(snapshot.records()[0].event_digest, receipt.event_digest);
    assert_eq!(snapshot.records()[0].chain_digest, receipt.chain_digest);
    assert!(
        fixture
            .learning
            .with_writer(|writer| writer.witness_frontier())
            .expect("owner")
            .is_err(),
        "poisoned witness does not grant an acknowledged frontier"
    );
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_config_rejects_a_different_writer_with_identical_trust() {
    let fixture = Fixture::new(WitnessMode::Writable).await;
    let (other, other_signing) = learning(
        &fixture.root.path().join("another-ledger"),
        WitnessMode::Writable,
        fixture.signing.now,
    );
    assert_eq!(
        fixture.signing.verifier.trust_digest(),
        other_signing.verifier.trust_digest()
    );
    let replay = AgentdSharedReplayHostV1::new(
        Arc::clone(&fixture.source),
        FederationConsumerAccess::new(
            fixture.identity.agent_id.clone(),
            codex_hepta_memory::workspace_binding_digest(&fixture.identity.workspace),
        ),
        "native.terminal".into(),
        fixture.identity.agent_id.clone(),
    )
    .expect("replay");
    let (bootstrap, _) = SharedTerminalRuntimeBootstrapV1::new(
        fixture.identity.agent_id.clone(),
        1,
        replay,
        other,
        artifact_owner(
            &fixture.root.path().join("another-artifacts"),
            fixture.signing.now,
        ),
        1,
    )
    .expect("separately valid owner");
    let error = fixture
        .config
        .with_shared_terminal_runtime(bootstrap)
        .err()
        .expect("same writer required");
    assert!(matches!(error, crate::AgentdError::Invalid(_)));
}

#[path = "shared_terminal_runtime_training_tests.rs"]
mod training;

#[path = "shared_terminal_runtime_historical_tests.rs"]
mod historical;

#[path = "shared_terminal_credit_runtime_tests.rs"]
mod credit_binding;

#[path = "native_terminal_capture_tests.rs"]
mod capture;

#[path = "cross_owner_terminal_relation_tests.rs"]
mod cross_owner_relation;

#[path = "shared_terminal_runtime_credit_tests.rs"]
mod credit;

#[path = "direct_pair_owner_tests.rs"]
mod direct_pair;
