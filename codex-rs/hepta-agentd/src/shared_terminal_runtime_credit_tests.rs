//! Real Agentd test bootstrap and durable owners. All inputs are qualification data.
use std::fs::File;
use std::fs::OpenOptions;
use std::future::Future;
use std::sync::Arc;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use ed25519_dalek::SigningKey;
use tokio::task::JoinHandle;

use super::SharedTerminalRuntimeErrorV1 as Error;
use super::SharedTerminalRuntimeRecoveryV1 as Recovery;
use super::SharedTerminalRuntimeReplyV1 as Reply;
use super::SharedTerminalRuntimeRequestV1 as Request;
use crate::IntuitionPolicyLearningSink;
use crate::NativeTerminalDecisionV1;
use crate::SignedNativeTerminalOutcomeV1;
use crate::intuition_policy::shared_terminal_runtime_tests::Capture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::*;

type Task = JoinHandle<Result<(), crate::AgentdError>>;

#[path = "shared_terminal_runtime_credit_process_tests.rs"]
mod process;

struct Case {
    files: tempfile::TempDir,
    trust: ActivatedLearningTrustV1,
    public: owners::QualificationTrust,
    original: NativeTerminalDecisionV1,
    outcome_parent: Digest32,
    signed: SignedNativeTerminalOutcomeV1,
    predecessor: Digest32,
    batch: CreditAllocationBatchV1,
    evidence: SignedLearningEvidenceV1,
}

async fn fixture(writer: LedgerWriter, signing: Signing) -> Fixture {
    Fixture::with_learning(|_, _| (Arc::new(IntuitionPolicyLearningSink::new(writer)), signing))
        .await
}

async fn setup() -> (Case, Fixture, Task) {
    let files = tempfile::tempdir().expect("isolated files");
    let (writer, signing, trust, public) = owners::learning_with_allocator(
        &files.path().join("learning"),
        WitnessMode::Writable,
        owners::now_ms().expect("clock"),
        Some(SigningKey::from_bytes(&[44; 32])),
    )
    .expect("qualification roles");
    let mut capture = Capture::with_fixture(fixture(writer, Signing(signing)).await).await;
    let task = capture.fixture.start();
    let prepared = capture.prepare().await;
    let outcome_parent = prepared.expected_predecessor();
    let signed = capture.signed(
        prepared.binding(),
        /*censored*/ false,
        capture.fixture.signing.now + 30_000,
    );
    let f = capture.fixture;
    let Reply::Append(ack) = f
        .handle
        .call(Request::CommitNativeTerminal {
            prepared,
            signed: Box::new(signed.clone()),
        })
        .await
        .expect("native Outcome")
    else {
        panic!("expected Outcome ACK")
    };
    assert_eq!(ack.disposition, AppendDisposition::Appended);
    let credit = signed
        .outcome
        .value
        .expect("already observed terminal value");
    let batch = CreditAllocationBatchV1 {
        batch_id: id("qualification-credit"),
        episode_id: signed.outcome.episode_id.clone(),
        outcome_id: signed.outcome.outcome_id.clone(),
        allocator: f.signing.principals[3].clone(),
        terminal_outcome: credit,
        allocations: vec![CreditAllocationV1 {
            target_id: capture.original.decision.selected_candidate_id.clone(),
            credit,
        }],
        conservation_residual: FixedQ32::ZERO,
        support_digest: signed.outcome.support_digest,
        finalized: true,
    };
    let canonical =
        finalize_credit_batch(batch.clone(), owners::now_ms().expect("clock")).expect("batch");
    assert!(!canonical.authority.grants_any());
    let evidence = f.signing.sign(
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&batch, canonical.batch_digest),
    );
    let case = Case {
        files,
        trust,
        public,
        original: capture.original,
        outcome_parent,
        signed,
        predecessor: ack.chain_digest,
        batch,
        evidence,
    };
    (case, f, task)
}

async fn stop(f: Fixture, task: Task) -> Signing {
    f.cancellation.cancel();
    task.await.expect("join").expect("stop");
    let old = Arc::downgrade(&f.learning);
    let signing = take_signing(f);
    assert!(old.upgrade().is_none());
    signing
}

fn take_signing(f: Fixture) -> Signing {
    f.signing
}

impl Case {
    fn bytes(&self) -> [Vec<u8>; 2] {
        ["ledger", "witness"].map(|name| {
            std::fs::read(self.files.path().join("learning").join(name)).expect("test bytes")
        })
    }

    async fn reopen(&self, signing: Signing, mode: WitnessMode) -> Fixture {
        let path = self.files.path().join("learning");
        let writable = |name: &str| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(path.join(name))
                .expect("open")
        };
        let binding = digest("native-ledger-binding");
        let file = match mode {
            WitnessMode::Writable => writable("witness"),
            WitnessMode::ReadOnly => File::open(path.join("witness")).expect("read only"),
        };
        let witness = LedgerWitnessStore::recover(file, binding).expect("witness");
        let frontier = witness.frontier().expect("frontier");
        let ledger = DurableLedger::recover(
            writable("ledger"),
            binding,
            /*max_records*/ 64,
            LedgerRecovery::Acknowledged(frontier.anchor),
        )
        .expect("ledger");
        let directory = owners::open_directory(&path).expect("directory");
        let writer =
            LedgerWriter::from_durable(ledger, witness, self.trust.clone(), &directory, &directory)
                .expect("recovered owner");
        let f = fixture(writer, signing).await;
        f.state.mark_app_server_ready().expect("ready");
        f
    }

    fn credit(&self) -> Request {
        Request::Credit {
            predecessor: self.predecessor,
            batch: Box::new(self.batch.clone()),
            evidence: Box::new(self.evidence.clone()),
        }
    }

    fn history(&self) -> Request {
        Request::HistoricalCredit {
            predecessor: self.predecessor,
            batch: Box::new(self.batch.clone()),
            evidence: Box::new(self.evidence.clone()),
        }
    }
}

async fn historical(f: &Fixture, request: Request) -> HistoricalAppendReceiptV1 {
    let Reply::HistoricalAppend(Some(receipt)) = f.handle.call(request).await.expect("history")
    else {
        panic!("original acknowledgement unavailable")
    };
    *receipt
}

fn drain(f: &Fixture) {
    let generation = f.state.current_generation().expect("generation");
    f.registry
        .compare_and_transition(&f.identity.agent_id, generation, AgentLifecycle::Draining)
        .expect("drain");
}

#[tokio::test]
async fn credit_uses_existing_terminal_outcome_and_same_learning_owner() {
    let (case, f, task) = setup().await;
    assert!(matches!(
        f.handle.call(case.history()).await,
        Ok(Reply::HistoricalAppend(None))
    ));
    let Reply::Append(ack) = f.handle.call(case.credit()).await.expect("Credit") else {
        panic!("ACK")
    };
    assert_eq!(ack.disposition, AppendDisposition::Appended);
    let Reply::Snapshot(snapshot) = f.handle.call(Request::Snapshot).await.expect("snapshot")
    else {
        panic!("expected snapshot")
    };
    let same = f
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("sink")
        .expect("ledger");
    assert_eq!(*snapshot, same);
    assert_eq!(snapshot.records().len(), 3);
    assert_eq!(snapshot.records()[2].chain_digest, ack.chain_digest);
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("credit-dataset"),
        objective_digest: case.original.decision.objective_digest,
        inclusion_policy_digest: digest("native-qualified-terminal-episodes"),
    };
    let evidence = f.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan).expect("freeze payload"),
    );
    let Reply::Dataset(dataset) = f
        .handle
        .call(Request::Freeze {
            plan,
            evidence: Box::new(evidence),
        })
        .await
        .expect("freeze")
    else {
        panic!("dataset")
    };
    let mut events: Vec<_> = snapshot.records().iter().map(|r| r.event_digest).collect();
    events.sort_unstable();
    assert_eq!(dataset.snapshot.source_record_digests, events);
    stop(f, task).await;
}

#[tokio::test]
async fn rejected_credit_preserves_ledger_and_witness_bytes() {
    let (mut case, f, task) = setup().await;
    let before = case.bytes();
    case.predecessor = case.outcome_parent;
    assert!(matches!(
        f.handle.call(case.credit()).await,
        Err(Error::Ledger(_))
    ));
    case.batch.allocations.clear();
    for request in [case.credit(), case.history()] {
        assert!(matches!(
            f.handle.call(request).await,
            Err(Error::Binding(_))
        ));
    }
    stop(f, task).await;
    assert_eq!(case.bytes(), before);
}

async fn drop_credit_response(case: &Case, f: &Fixture) -> Box<LedgerSnapshot> {
    let mut response = Box::pin(f.handle.call(case.credit()));
    assert!(
        response
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(response);
    tokio::time::timeout(Duration::from_secs(3), async {
        loop {
            match f.handle.call(Request::Snapshot).await {
                Err(Error::Busy) => tokio::task::yield_now().await,
                Ok(Reply::Snapshot(value)) => break value,
                _ => panic!("snapshot failed"),
            }
        }
    })
    .await
    .expect("queue drained")
}

#[tokio::test]
async fn lost_credit_reply_reconciles_original_after_owner_restart() {
    let (case, f, task) = setup().await;
    let snapshot = drop_credit_response(&case, &f).await;
    let records = snapshot.records();
    assert_eq!(records.len(), 3);
    let before = case.bytes();
    let signing = stop(f, task).await;
    let mut f = case.reopen(signing, WitnessMode::Writable).await;
    let task = f.start();
    for _ in 0..2 {
        let requests = [
            Request::HistoricalDecision {
                predecessor: case.original.predecessor,
                decision: Box::new(case.original.decision.clone()),
                evidence: Box::new(case.original.evidence.clone()),
            },
            Request::HistoricalOutcome {
                predecessor: case.outcome_parent,
                outcome: Box::new(case.signed.outcome.clone()),
                evidence: Box::new(case.signed.outcome_evidence.clone()),
            },
            case.history(),
        ];
        for (record, request) in records.iter().zip(requests) {
            let found = historical(&f, request).await;
            assert_eq!(found.state, HistoricalAppendStateV1::WitnessAcknowledged);
            assert_eq!(found.ledger_binding_digest, digest("native-ledger-binding"));
            assert_eq!(found.witness.anchor.chain_digest, records[2].chain_digest);
            assert_eq!(found.witness.anchor.sequence, records[2].sequence.get());
            assert_eq!(
                found.append,
                AppendReceipt {
                    disposition: AppendDisposition::IdempotentReplay,
                    sequence: record.sequence,
                    event_digest: record.event_digest,
                    chain_digest: record.chain_digest,
                }
            );
        }
        assert_eq!(case.bytes(), before);
    }
    stop(f, task).await;
    assert_eq!(case.bytes(), before);
}

#[tokio::test]
async fn post_commit_admission_change_retains_actual_credit_receipt() {
    let (case, f, task) = setup().await;
    let signing = stop(f, task).await;
    let mut f = case.reopen(signing, WitnessMode::Writable).await;
    let mut owner = f.owner.take().expect("single owner");
    let reply = owner
        .execute(case.credit(), &f.state, &f.cancellation)
        .await
        .expect("credit");
    let Reply::Append(ack) = &reply else {
        panic!("append")
    };
    let expected = ack.as_ref().clone();
    drain(&f);
    let error = owner
        .finish_reply(reply, &f.state, &f.cancellation)
        .err()
        .expect("postcheck");
    let Some(Recovery::LedgerAcknowledged(actual)) = error.recovery() else {
        panic!("recovery")
    };
    assert_eq!(actual, expected);
}

#[tokio::test]
async fn closed_runtime_prerequisite_rejects_credit_before_writer() {
    let (case, f, task) = setup().await;
    let before = case.bytes();
    drain(&f);
    for request in [case.credit(), case.history()] {
        assert!(matches!(f.handle.call(request).await, Err(Error::NotReady)));
    }
    stop(f, task).await;
    assert_eq!(case.bytes(), before);
}

#[tokio::test]
async fn committed_credit_does_not_acknowledge_its_own_witness_after_reopen() {
    let (case, f, task) = setup().await;
    let signing = stop(f, task).await;
    let mut f = case.reopen(signing, WitnessMode::ReadOnly).await;
    let task = f.start();
    let err = f
        .handle
        .call(case.credit())
        .await
        .err()
        .expect("unacknowledged");
    let Some(Recovery::LedgerCommittedUnacknowledged(mut original)) = err.recovery() else {
        panic!("missing committed receipt")
    };
    let before = case.bytes();
    let signing = stop(f, task).await;
    let mut f = case.reopen(signing, WitnessMode::Writable).await;
    let task = f.start();
    let found = historical(&f, case.history()).await;
    assert_eq!(
        found.state,
        HistoricalAppendStateV1::LedgerCommittedUnacknowledged
    );
    assert_eq!(found.witness.anchor.chain_digest, case.predecessor);
    original.disposition = AppendDisposition::IdempotentReplay;
    assert_eq!(found.append, original);
    stop(f, task).await;
    assert_eq!(case.bytes(), before);
}
