//! Typed Credit commands against actual private test directories and the product sink.
//! These signing fixtures do not issue user grants or represent external owners.

use std::future::Future;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::CreditAllocationV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1 as Role;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::credit_batch_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::finalize_credit_batch;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use super::support::Fixture;
use super::support::WitnessMode;
use super::support::decision;
use super::support::digest;
use super::support::id;
use crate::SharedTerminalCreditV1 as Intent;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1 as Recovery;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

async fn append(fixture: &Fixture, command: Request) -> AppendReceipt {
    let Reply::Append(receipt) = fixture.handle.call(command).await.expect("admitted append")
    else {
        panic!("expected append reply")
    };
    *receipt
}

async fn prepare(fixture: &Fixture) -> Intent {
    let request = decision("credit-reconcile");
    let episode_id = request.episode_id.clone();
    let proof = fixture.signing.sign(
        Role::Generator,
        &decision_signing_payload_v2(&request).expect("decision"),
    );
    let decision = append(
        fixture,
        Request::Decision {
            predecessor: Digest32::ZERO,
            decision: Box::new(request),
            evidence: Box::new(proof),
        },
    )
    .await;
    let now = fixture.signing.now;
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id("credit-reconcile.outcome-record"),
        outcome_id: id("credit-reconcile.outcome"),
        episode_id: episode_id.clone(),
        observer: fixture.signing.principals[1].clone(),
        observed_at: Some(now - 20),
        value: Some(FixedQ32::ONE),
        unit_profile_digest: digest("native-reward-units"),
        support_digest: digest("native-credit-observation"),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now - 10,
            expected_delay_profile_digest: digest("native-delay-profile"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: None,
            finalized_at: Some(now - 5),
        },
    };
    let batch = CreditAllocationBatchV1 {
        batch_id: id("credit-reconcile.batch"),
        episode_id,
        outcome_id: outcome.outcome_id.clone(),
        allocator: fixture.signing.principals[3].clone(),
        terminal_outcome: FixedQ32::ONE,
        allocations: ["cell-z", "cell-a"]
            .map(|name| CreditAllocationV1 {
                target_id: id(name),
                credit: FixedQ32::from_raw(FixedQ32::ONE.raw() / 2),
            })
            .to_vec(),
        conservation_residual: FixedQ32::from_raw(0),
        support_digest: digest("native-credit-source"),
        finalized: true,
    };
    let evidence = fixture
        .signing
        .sign(Role::Observer, &outcome_signing_payload_v2(&outcome));
    let reward = append(
        fixture,
        Request::Outcome {
            predecessor: decision.chain_digest,
            outcome: Box::new(outcome),
            evidence: Box::new(evidence),
        },
    )
    .await;
    let identity = finalize_credit_batch(batch.clone(), now).expect("canonical credit");
    let payload = credit_batch_signing_payload_v2(&batch, identity.batch_digest);
    Intent {
        ledger_binding_digest: digest("native-ledger-binding"),
        predecessor: reward.chain_digest,
        batch,
        evidence: fixture.signing.sign(Role::CreditAllocator, &payload),
    }
}

async fn snapshot(fixture: &Fixture) -> LedgerSnapshot {
    tokio::time::timeout(Duration::from_secs(15), async {
        loop {
            match fixture.handle.call(Request::Snapshot).await {
                Err(Error::Busy) => tokio::task::yield_now().await,
                Ok(Reply::Snapshot(s)) => break *s,
                _ => panic!("expected available snapshot"),
            }
        }
    })
    .await
    .expect("drain admitted operations")
}

async fn history(
    fixture: &Fixture,
    intent: &Intent,
    state: HistoricalAppendStateV1,
) -> AppendReceipt {
    let before = snapshot(fixture).await;
    let Reply::HistoricalAppend(Some(old)) = fixture
        .handle
        .call(Request::HistoricalCredit(Box::new(intent.clone())))
        .await
        .expect("reconcile")
    else {
        panic!("missing credit")
    };
    assert_eq!(old.state, state);
    assert_eq!(old.append.disposition, AppendDisposition::IdempotentReplay);
    let existing = fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("shared sink")
        .expect("production snapshot");
    assert_eq!(before, existing);
    assert_eq!(snapshot(fixture).await, before);
    assert_eq!(old.append.chain_digest, before.records()[2].chain_digest);
    assert_eq!(old.append.event_digest, before.records()[2].event_digest);
    old.append
}

#[tokio::test]
async fn credit_uses_existing_terminal_outcome_and_same_learning_owner() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let mut intent = prepare(&fixture).await;
    assert!(matches!(
        fixture
            .handle
            .call(Request::HistoricalCredit(Box::new(intent.clone())))
            .await,
        Ok(Reply::HistoricalAppend(None))
    ));
    let mut receipt = append(&fixture, Request::Credit(Box::new(intent.clone()))).await;
    receipt.disposition = AppendDisposition::IdempotentReplay;
    intent.batch.allocations.reverse();
    assert_eq!(
        history(
            &fixture,
            &intent,
            HistoricalAppendStateV1::WitnessAcknowledged
        )
        .await,
        receipt
    );
    assert_eq!(
        append(&fixture, Request::Credit(Box::new(intent.clone()))).await,
        receipt
    );
    intent.predecessor = Digest32::ZERO;
    assert!(matches!(
        fixture
            .handle
            .call(Request::HistoricalCredit(Box::new(intent)))
            .await,
        Err(Error::Ledger(_))
    ));
    assert_eq!(snapshot(&fixture).await.records().len(), 3);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("clean shutdown");
}

#[tokio::test]
async fn oversized_unbalanced_wrong_role_and_wrong_predecessor_do_not_append() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let intent = prepare(&fixture).await;
    let before = snapshot(&fixture).await;
    for size in [0, 257] {
        let mut malformed = intent.clone();
        malformed
            .batch
            .allocations
            .resize(size, intent.batch.allocations[0].clone());
        for command in [
            Request::Credit(Box::new(malformed.clone())),
            Request::HistoricalCredit(Box::new(malformed.clone())),
        ] {
            assert!(matches!(
                fixture.handle.call(command).await,
                Err(Error::Binding("credit allocation count"))
            ));
        }
    }
    let mut unbalanced = intent.clone();
    unbalanced.batch.conservation_residual = FixedQ32::ONE;
    let mut stale = intent.clone();
    stale.predecessor = Digest32::ZERO;
    let mut other_role = intent.clone();
    let finalized =
        finalize_credit_batch(intent.batch.clone(), fixture.signing.now).expect("batch digest");
    other_role.evidence = fixture.signing.sign(
        Role::Observer,
        &credit_batch_signing_payload_v2(&intent.batch, finalized.batch_digest),
    );
    for request in [unbalanced, stale, other_role] {
        assert!(matches!(
            fixture
                .handle
                .call(Request::Credit(Box::new(request)))
                .await,
            Err(Error::Ledger(_))
        ));
    }
    assert_eq!(snapshot(&fixture).await, before);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("clean shutdown");
}

#[tokio::test]
async fn admitted_credit_survives_cancelled_caller_and_cold_reopen() {
    let (root, issued, intent, committed) = {
        let mut first = Fixture::new(WitnessMode::Writable).await;
        first.state.mark_app_server_ready().expect("ready");
        let task = first.start();
        let intent = prepare(&first).await;
        let mut call = Box::pin(first.handle.call(Request::Credit(Box::new(intent.clone()))));
        assert!(
            call.as_mut()
                .poll(&mut Context::from_waker(Waker::noop()))
                .is_pending()
        );
        drop(call);
        let committed = snapshot(&first).await;
        assert_eq!(committed.records().len(), 3);
        first.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
        assert!(matches!(
            first
                .handle
                .call(Request::HistoricalCredit(Box::new(intent.clone())))
                .await,
            Err(Error::Closed)
        ));
        (first.root, first.signing.now, intent, committed)
    };
    let path = root.path().join("learning");
    let mut second = Fixture::recovered(&path, issued, WitnessMode::Writable).await;
    let task = second.start();
    assert!(matches!(
        second
            .handle
            .call(Request::HistoricalCredit(Box::new(intent.clone())))
            .await,
        Err(Error::NotReady)
    ));
    second.state.mark_app_server_ready().expect("ready");
    assert_eq!(snapshot(&second).await, committed);
    let receipt = history(
        &second,
        &intent,
        HistoricalAppendStateV1::WitnessAcknowledged,
    )
    .await;
    assert_eq!(receipt.sequence, committed.records()[2].sequence);
    second.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn credit_recovery_keeps_witness_failure_distinct_from_acknowledgement() {
    let (root, issued, intent) = {
        let mut first = Fixture::new(WitnessMode::Writable).await;
        first.state.mark_app_server_ready().expect("ready");
        let task = first.start();
        let intent = prepare(&first).await;
        first.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
        (first.root, first.signing.now, intent)
    };
    let path = root.path().join("learning");
    let before = std::fs::read(path.join("witness")).expect("witness");
    let mut pending = {
        let mut second = Fixture::recovered(&path, issued, WitnessMode::ReadOnly).await;
        second.state.mark_app_server_ready().expect("ready");
        let task = second.start();
        let Err(error) = second
            .handle
            .call(Request::Credit(Box::new(intent.clone())))
            .await
        else {
            panic!("read-only witness cannot acknowledge");
        };
        let Some(Recovery::LedgerCommittedUnacknowledged(receipt)) = error.recovery() else {
            panic!("ledger receipt required")
        };
        assert!(matches!(
            second
                .handle
                .call(Request::HistoricalCredit(Box::new(intent.clone())))
                .await,
            Err(Error::Ledger(_))
        ));
        second.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
        receipt
    };
    let mut third = Fixture::recovered(&path, issued, WitnessMode::Writable).await;
    third.state.mark_app_server_ready().expect("ready");
    let task = third.start();
    pending.disposition = AppendDisposition::IdempotentReplay;
    assert_eq!(
        history(
            &third,
            &intent,
            HistoricalAppendStateV1::LedgerCommittedUnacknowledged
        )
        .await,
        pending
    );
    third.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    drop(third);
    assert_eq!(
        std::fs::read(path.join("witness")).expect("witness"),
        before
    );
}

#[tokio::test]
async fn credit_queue_time_consumes_authority_without_committing() {
    let (root, issued, mut intent) = {
        let mut first = Fixture::new(WitnessMode::Writable).await;
        first.state.mark_app_server_ready().expect("ready");
        let task = first.start();
        let intent = prepare(&first).await;
        first.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
        (first.root, first.signing.now, intent)
    };
    let path = root.path().join("learning");
    let mut owner = Fixture::recovered(&path, issued, WitnessMode::Writable).await;
    owner.state.mark_app_server_ready().expect("ready");
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let expires = now + 150;
    let identity = finalize_credit_batch(intent.batch.clone(), now).expect("canonical");
    let payload = credit_batch_signing_payload_v2(&intent.batch, identity.batch_digest);
    intent.evidence = owner
        .signing
        .sign_until(Role::CreditAllocator, &payload, expires);
    owner
        .signing
        .verifier
        .verify(Role::CreditAllocator, &intent.evidence, &payload, now)
        .expect("valid before queueing");
    let producer = owner.handle.clone();
    let mut call = Box::pin(producer.call(Request::Credit(Box::new(intent.clone()))));
    assert!(
        call.as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    assert!(matches!(
        owner
            .handle
            .call(Request::HistoricalCredit(Box::new(intent.clone())))
            .await,
        Err(Error::Busy)
    ));
    tokio::time::timeout(Duration::from_secs(5), async {
        while crate::authbus_ingress::now_ms().expect("clock") <= expires {
            tokio::time::sleep(Duration::from_millis(5)).await;
        }
    })
    .await
    .expect("lease expiry");
    let task = owner.start();
    assert!(matches!(call.await, Err(Error::Ledger(_))));
    assert!(matches!(
        owner
            .handle
            .call(Request::HistoricalCredit(Box::new(intent)))
            .await,
        Ok(Reply::HistoricalAppend(None))
    ));
    assert_eq!(snapshot(&owner).await.records().len(), 2);
    owner.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn ledger_binding_is_required_even_for_absence_and_exact_replay() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let intent = prepare(&fixture).await;
    for committed in [false, true] {
        if committed {
            append(&fixture, Request::Credit(Box::new(intent.clone()))).await;
        }
        let before = snapshot(&fixture).await;
        for owner in [Digest32::ZERO, digest("other.ledger")] {
            let mut other = intent.clone();
            other.ledger_binding_digest = owner;
            for command in [
                Request::Credit(Box::new(other.clone())),
                Request::HistoricalCredit(Box::new(other)),
            ] {
                assert!(matches!(
                    fixture.handle.call(command).await,
                    Err(Error::Binding("credit ledger owner"))
                ));
            }
        }
        assert_eq!(snapshot(&fixture).await, before);
    }
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[path = "shared_terminal_credit_journal_tests.rs"]
mod journal;
