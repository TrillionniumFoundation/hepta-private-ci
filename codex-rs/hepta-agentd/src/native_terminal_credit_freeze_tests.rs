//! Native terminal observation to dataset through one live owner. All identities
//! and grants are test fixtures. A dataset is not an authorization to train.
use std::fs::OpenOptions;

use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::CreditAllocationV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::HistoricalAppendStateV1 as AppendState;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1 as Role;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::credit_batch_signing_payload_v2;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_learning_ledger::finalize_credit_batch;
use codex_hepta_types::FixedQ32;

use super::super::support::Fixture;
use super::super::support::WitnessMode;
use super::super::support::digest;
use super::super::support::id;
use super::super::support::open_directory;
use super::Capture;
use crate::SharedTerminalCreditJournalErrorV1 as JournalError;
use crate::SharedTerminalCreditJournalV1 as Journal;
use crate::SharedTerminalCreditV1 as Intent;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

async fn observation(capture: &Capture, censored: bool) -> Intent {
    let prepared = capture.prepare().await;
    let ledger_binding_digest = prepared.ledger_binding_digest();
    let signed = capture.signed(
        prepared.binding(),
        censored,
        capture.fixture.signing.now + 30_000,
    );
    // Deliberately claim a value even in the negative, censored case. Only
    // terminal evidence with that actual outcome can back the allocation.
    let batch = CreditAllocationBatchV1 {
        batch_id: id("capture.credit"),
        episode_id: signed.outcome.episode_id.clone(),
        outcome_id: signed.outcome.outcome_id.clone(),
        allocator: capture.fixture.signing.principals[3].clone(),
        terminal_outcome: FixedQ32::ONE,
        allocations: vec![CreditAllocationV1 {
            target_id: capture.original.decision.selected_candidate_id.clone(),
            credit: FixedQ32::ONE,
        }],
        conservation_residual: FixedQ32::ZERO,
        support_digest: signed.outcome.support_digest,
        finalized: true,
    };
    let Reply::Append(outcome) = capture
        .fixture
        .handle
        .call(Request::CommitNativeTerminal {
            prepared,
            signed: Box::new(signed),
        })
        .await
        .expect("one native observation")
    else {
        panic!("expected outcome")
    };
    let identity = finalize_credit_batch(batch.clone(), capture.fixture.signing.now)
        .expect("canonical allocation");
    let payload = credit_batch_signing_payload_v2(&batch, identity.batch_digest);
    Intent {
        ledger_binding_digest,
        predecessor: outcome.chain_digest,
        batch,
        evidence: capture
            .fixture
            .signing
            .sign(Role::CreditAllocator, &payload),
    }
}

async fn freeze_command(capture: &Capture, role: Role) -> Request {
    let Reply::Snapshot(snapshot) = capture
        .fixture
        .handle
        .call(Request::Snapshot)
        .await
        .expect("same live owner")
    else {
        panic!("expected snapshot");
    };
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("capture.dataset"),
        objective_digest: capture.original.decision.objective_digest,
        inclusion_policy_digest: digest("capture.inclusion"),
    };
    let payload = dataset_freeze_signing_payload_v2(&snapshot, &plan).expect("freeze payload");
    Request::Freeze {
        plan,
        evidence: Box::new(capture.fixture.signing.sign(role, &payload)),
    }
}

#[tokio::test]
async fn native_credit_freeze_requires_fresh_evaluator_and_reopens_exact_three_events()
-> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let operation = digest("native.first.delivery");
    let (root, issued, dataset, records, journal_id) = {
        let mut capture = Capture::new().await;
        let task = capture.fixture.start();
        let intent = observation(&capture, false).await;
        let old = freeze_command(&capture, Role::Evaluator).await;
        let handle = &capture.fixture.handle;
        let parent = capture.fixture.root.path();
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(parent.join("credit.native"))?;
        let mut journal =
            Journal::prepare(file, &open_directory(parent)?, operation, intent.clone())?;
        let journal_id = journal.intent_digest();
        let credit = journal.submit(handle).await?;
        journal.persist_receipt()?;
        drop(journal);
        let records = capture.records();
        assert_eq!(records.len(), 3);
        assert!(matches!(
            records[0].event,
            LedgerEvent::AuthenticatedDecisionV2(_)
        ));
        assert!(matches!(
            records[1].event,
            LedgerEvent::AuthenticatedOutcomeV2(_)
        ));
        let LedgerEvent::CreditBatchV2(batch) = &records[2].event else {
            panic!("expected credit")
        };
        assert_eq!(batch.episode_id, intent.batch.episode_id);
        assert_eq!(batch.outcome_id, intent.batch.outcome_id);
        assert_eq!(batch.allocations.len(), 1);
        assert_eq!(
            batch.allocations[0].target_artifact_id,
            capture.original.decision.selected_candidate_id
        );
        assert_eq!(batch.allocations[0].credit, FixedQ32::ONE);
        assert_eq!(credit.event_digest, records[2].event_digest);
        for rejected in [old, freeze_command(&capture, Role::CreditAllocator).await] {
            assert!(matches!(handle.call(rejected).await, Err(Error::Ledger(_))));
        }
        let cmd = freeze_command(&capture, Role::Evaluator).await;
        let Reply::Dataset(dataset) = handle.call(cmd).await.expect("dataset") else {
            panic!("expected frozen receipt");
        };
        let mut ids: Vec<_> = records.iter().map(|record| record.event_digest).collect();
        ids.sort_unstable();
        assert_eq!(dataset.snapshot.source_record_digests, ids);
        assert_eq!(dataset.snapshot.ledger_head_digest, credit.chain_digest);
        assert_eq!(dataset.snapshot.pending_outcomes, 0);
        assert_eq!(dataset.snapshot.censored_outcomes, 0);
        assert_eq!(capture.records(), records);
        capture.fixture.cancellation.cancel();
        task.await.expect("join").expect("clean shutdown");
        (
            capture.fixture.root,
            capture.fixture.signing.now,
            dataset,
            records,
            journal_id,
        )
    };
    let path = root.path().join("learning");
    let mut recovered = Fixture::recovered(&path, issued, WitnessMode::Writable).await;
    recovered.state.mark_app_server_ready()?;
    let task = recovered.start();
    let journal_path = root.path().join("credit.native");
    let before = std::fs::read(&journal_path)?;
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&journal_path)?;
    let mut query = Journal::reopen(file, operation, journal_id)?;
    assert!(matches!(
        query.submit(&recovered.handle).await,
        Err(JournalError::HistoricalOnly)
    ));
    let found = query
        .inspect(&recovered.handle)
        .await?
        .ok_or("credit absent on cold read")?;
    assert_eq!(found.state, AppendState::WitnessAcknowledged);
    assert_eq!(
        found.append.chain_digest,
        dataset.snapshot.ledger_head_digest
    );
    assert_eq!(found.append.event_digest, records[2].event_digest);
    query.persist_receipt()?;
    drop(query);
    assert_eq!(std::fs::read(&journal_path)?, before);
    recovered.cancellation.cancel();
    task.await??;
    recovered
        .learning
        .with_writer(|writer| {
            let now = crate::authbus_ingress::now_ms().expect("clock");
            let current = writer
                .read_dataset_records(&dataset, now)
                .expect("active dataset");
            assert_eq!(current, records.iter().collect::<Vec<_>>());
            let mut changed = dataset.as_ref().clone();
            changed.snapshot.source_record_digests.pop();
            assert!(writer.read_dataset_records(&changed, now).is_err());
        })
        .expect("sole reopened owner");
    Ok(())
}

#[tokio::test]
async fn censored_native_capture_cannot_back_credit_or_gain_a_training_label() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let intent = observation(&capture, true).await;
    let before = capture.records();
    assert_eq!(before.len(), 2);
    let handle = &capture.fixture.handle;
    assert!(matches!(
        handle.call(Request::Credit(Box::new(intent.clone()))).await,
        Err(Error::Ledger(_))
    ));
    assert!(matches!(
        handle
            .call(Request::HistoricalCredit(Box::new(intent)))
            .await,
        Ok(Reply::HistoricalAppend(None))
    ));
    let cmd = freeze_command(&capture, Role::Evaluator).await;
    let Reply::Dataset(dataset) = handle.call(cmd).await.expect("keep censored record") else {
        panic!("expected dataset")
    };
    assert_eq!(dataset.snapshot.censored_outcomes, 1);
    assert_eq!(dataset.snapshot.pending_outcomes, 0);
    assert_eq!(dataset.snapshot.source_record_digests.len(), 2);
    assert_eq!(capture.records(), before);
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("clean shutdown");
}
