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

mod conservation_tests {
    //! Actual native owner, ledger and witness; distinct synthetic test credentials.
    //! These fixtures qualify wiring, not an independently observed external task.
    
    use std::future::Future;
    use std::task::Context;
    use std::task::Waker;
    use std::time::Duration;
    
    use codex_hepta_learning_ledger::AppendDisposition;
    use codex_hepta_learning_ledger::AppendReceipt;
    use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
    use codex_hepta_learning_ledger::CausalV2Error;
    use codex_hepta_learning_ledger::CreditAllocationBatchV1;
    use codex_hepta_learning_ledger::CreditAllocationV1;
    use codex_hepta_learning_ledger::HistoricalAppendStateV1;
    use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
    use codex_hepta_learning_ledger::OutcomeTerminalityV1;
    use codex_hepta_learning_ledger::OutcomeWatermarkV1;
    use codex_hepta_learning_ledger::ProductionLedgerError;
    use codex_hepta_learning_ledger::credit_batch_signing_payload_v2;
    use codex_hepta_learning_ledger::decision_signing_payload_v2;
    use codex_hepta_learning_ledger::finalize_credit_batch;
    use codex_hepta_learning_ledger::outcome_signing_payload_v2;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::FixedQ32;
    
    use crate::SharedTerminalRuntimeErrorV1 as Error;
    use crate::SharedTerminalRuntimeReplyV1 as Reply;
    use crate::SharedTerminalRuntimeRequestV1 as Request;
    
    use super::super::support::Fixture;
    use super::super::support::WitnessMode;
    use super::super::support::decision;
    use super::super::support::digest;
    use super::super::support::id;
    
    async fn episode(fixture: &Fixture) -> (CreditAllocationBatchV1, Digest32) {
        let decision = decision("native-credit");
        let evidence = fixture.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&decision).expect("Decision payload"),
        );
        let Reply::Append(decided) = fixture
            .handle
            .call(Request::Decision {
                predecessor: Digest32::ZERO,
                decision: Box::new(decision.clone()),
                evidence: Box::new(evidence),
            })
            .await
            .expect("original Decision")
        else {
            panic!("expected Decision receipt")
        };
        let now = fixture.signing.now;
        let outcome = AuthenticatedOutcomeV1 {
            record_id: id("native-credit.outcome-record"),
            outcome_id: id("native-credit.outcome"),
            episode_id: decision.episode_id.clone(),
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
        let Reply::Append(observed) = fixture
            .handle
            .call(Request::Outcome {
                predecessor: decided.chain_digest,
                outcome: Box::new(outcome.clone()),
                evidence: Box::new(evidence),
            })
            .await
            .expect("distinct Observer")
        else {
            panic!("expected Outcome receipt")
        };
        (
            CreditAllocationBatchV1 {
                batch_id: id("native-credit.batch"),
                episode_id: decision.episode_id,
                outcome_id: outcome.outcome_id,
                allocator: fixture.signing.principals[3].clone(),
                terminal_outcome: FixedQ32::ONE,
                allocations: vec![CreditAllocationV1 {
                    target_id: id("native-artifact"),
                    credit: FixedQ32::ONE,
                }],
                conservation_residual: FixedQ32::ZERO,
                support_digest: digest("native-credit-support"),
                finalized: true,
            },
            observed.chain_digest,
        )
    }
    
    fn credit_payload(batch: &CreditAllocationBatchV1, now: u64) -> Vec<u8> {
        let finalized = finalize_credit_batch(batch.clone(), now).expect("conserved batch");
        credit_batch_signing_payload_v2(batch, finalized.batch_digest)
    }
    
    #[tokio::test]
    async fn native_credit_uses_one_writer_and_preserves_conservation_role_and_replay_checks() {
        let mut fixture = Fixture::new(WitnessMode::Writable).await;
        fixture.state.mark_app_server_ready().expect("ready");
        let task = fixture.start();
        let (batch, predecessor) = episode(&fixture).await;
        let payload = credit_payload(&batch, fixture.signing.now);
        let evidence = fixture
            .signing
            .sign(LearningEvidenceRoleV1::CreditAllocator, &payload);
        let mut broken = batch.clone();
        broken.conservation_residual = FixedQ32::ONE;
        assert!(matches!(
            fixture
                .handle
                .call(Request::Credit {
                    predecessor,
                    batch: Box::new(broken),
                    evidence: Box::new(evidence.clone()),
                })
                .await,
            Err(Error::Ledger(ProductionLedgerError::Causal(
                CausalV2Error::CreditConservation
            )))
        ));
        let observer = fixture
            .signing
            .sign(LearningEvidenceRoleV1::Observer, &payload);
        assert!(matches!(
            fixture
                .handle
                .call(Request::Credit {
                    predecessor,
                    batch: Box::new(batch.clone()),
                    evidence: Box::new(observer),
                })
                .await,
            Err(Error::Ledger(ProductionLedgerError::Evidence(_)))
        ));
        let Reply::Append(receipt) = fixture
            .handle
            .call(Request::Credit {
                predecessor,
                batch: Box::new(batch.clone()),
                evidence: Box::new(evidence.clone()),
            })
            .await
            .expect("independent allocator commit")
        else {
            panic!("expected Credit receipt")
        };
        let Reply::Append(repeated) = fixture
            .handle
            .call(Request::Credit {
                predecessor,
                batch: Box::new(batch),
                evidence: Box::new(evidence),
            })
            .await
            .expect("exact native replay")
        else {
            panic!("expected repeated receipt")
        };
        let mut expected = *receipt;
        expected.disposition = AppendDisposition::IdempotentReplay;
        assert_eq!(*repeated, expected);
        let Reply::Snapshot(native) = fixture
            .handle
            .call(Request::Snapshot)
            .await
            .expect("readback")
        else {
            panic!("expected snapshot")
        };
        let same = fixture
            .learning
            .with_writer(|writer| writer.snapshot())
            .expect("same owner")
            .expect("snapshot");
        assert_eq!(*native, same);
        assert_eq!(same.records().len(), 3);
        assert_eq!(same.head_digest, expected.chain_digest);
        fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
    
    #[tokio::test]
    async fn native_credit_lost_reply_reconciles_exact_expired_intent_without_writes() {
        let mut fixture = Fixture::new(WitnessMode::Writable).await;
        fixture.state.mark_app_server_ready().expect("ready");
        let task = fixture.start();
        let (batch, predecessor) = episode(&fixture).await;
        let expires_at = crate::authbus_ingress::now_ms().expect("clock") + 1_000;
        let evidence = fixture.signing.sign_until(
            LearningEvidenceRoleV1::CreditAllocator,
            &credit_payload(&batch, fixture.signing.now),
            expires_at,
        );
        let mut lost = Box::pin(fixture.handle.call(Request::Credit {
            predecessor,
            batch: Box::new(batch.clone()),
            evidence: Box::new(evidence.clone()),
        }));
        assert!(
            lost.as_mut()
                .poll(&mut Context::from_waker(Waker::noop()))
                .is_pending()
        );
        drop(lost);
        let before = tokio::time::timeout(Duration::from_secs(3), async {
            loop {
                match fixture.handle.call(Request::Snapshot).await {
                    Err(Error::Busy) => tokio::task::yield_now().await,
                    Ok(Reply::Snapshot(snapshot)) => break snapshot,
                    _ => panic!("snapshot failed"),
                }
            }
        })
        .await
        .expect("admitted Credit survives lost reply");
        assert_eq!(before.records().len(), 3);
        let record = &before.records()[2];
        let expected = AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            sequence: record.sequence,
            event_digest: record.event_digest,
            chain_digest: record.chain_digest,
        };
        let owner_bytes = || {
            fixture
                .learning
                .with_writer(codex_hepta_learning_ledger::LedgerWriter::durable_bytes_for_qualification)
                .expect("same original learning writer")
                .expect("complete original durable bytes")
        };
        let durable_before = owner_bytes();
        tokio::time::timeout(Duration::from_secs(3), async {
            while crate::authbus_ingress::now_ms().expect("clock") <= expires_at {
                tokio::time::sleep(Duration::from_millis(5)).await;
            }
        })
        .await
        .expect("original evidence expires");
        assert!(matches!(
            fixture
                .handle
                .call(Request::Credit {
                    predecessor,
                    batch: Box::new(batch.clone()),
                    evidence: Box::new(evidence.clone()),
                })
                .await,
            Err(Error::Ledger(_))
        ));
        let Reply::HistoricalAppend(Some(history)) = fixture
            .handle
            .call(Request::HistoricalCredit {
                predecessor,
                batch: Box::new(batch.clone()),
                evidence: Box::new(evidence.clone()),
            })
            .await
            .expect("historical reconciliation")
        else {
            panic!("expected historical receipt")
        };
        assert_eq!(history.append, expected);
        assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(history.witness.anchor.chain_digest, expected.chain_digest);
        for wrong_predecessor in [Digest32::ZERO, digest("different-predecessor")] {
            assert!(
                fixture
                    .handle
                    .call(Request::HistoricalCredit {
                        predecessor: wrong_predecessor,
                        batch: Box::new(batch.clone()),
                        evidence: Box::new(evidence.clone()),
                    })
                    .await
                    .is_err()
            );
        }
        let mut forged = evidence.clone();
        forged.signature[0] ^= 1;
        assert!(
            fixture
                .handle
                .call(Request::HistoricalCredit {
                    predecessor,
                    batch: Box::new(batch.clone()),
                    evidence: Box::new(forged),
                })
                .await
                .is_err()
        );
        let mut absent = batch;
        absent.batch_id = id("never-committed-credit");
        assert!(matches!(
            fixture
                .handle
                .call(Request::HistoricalCredit {
                    predecessor,
                    batch: Box::new(absent),
                    evidence: Box::new(evidence),
                })
                .await
                .expect("absence query"),
            Reply::HistoricalAppend(None)
        ));
        let Reply::Snapshot(after) = fixture
            .handle
            .call(Request::Snapshot)
            .await
            .expect("readback")
        else {
            panic!("expected snapshot")
        };
        assert_eq!(after, before);
        assert_eq!(owner_bytes(), durable_before);
        fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
    
    #[tokio::test]
    async fn native_credit_bounds_are_checked_before_queue_admission() {
        let mut fixture = Fixture::new(WitnessMode::Writable).await;
        fixture.state.mark_app_server_ready().expect("ready");
        let task = fixture.start();
        let (batch, predecessor) = episode(&fixture).await;
        fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
        let evidence = fixture.signing.sign(
            LearningEvidenceRoleV1::CreditAllocator,
            &credit_payload(&batch, fixture.signing.now),
        );
        for count in [0, 257] {
            let mut invalid = batch.clone();
            invalid
                .allocations
                .resize(count, batch.allocations[0].clone());
            for request in [
                Request::Credit {
                    predecessor,
                    batch: Box::new(invalid.clone()),
                    evidence: Box::new(evidence.clone()),
                },
                Request::HistoricalCredit {
                    predecessor,
                    batch: Box::new(invalid),
                    evidence: Box::new(evidence.clone()),
                },
            ] {
                assert!(matches!(
                    fixture.handle.call(request).await,
                    Err(Error::Binding("credit allocation bounds"))
                ));
            }
        }
    }
}
