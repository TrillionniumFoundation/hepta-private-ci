//! Read-only two-event recovery through the real bounded native owner queue.

use std::future::Future;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use codex_hepta_intelligence::ObservedOutcomeRequestV2;
use codex_hepta_intelligence::OutcomeCreditClosureRequestV2;
use codex_hepta_intelligence::OutcomeCreditHistoryStateV1 as History;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use super::support::decision;
use super::support::digest;
use super::support::id;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

#[path = "shared_terminal_runtime_credit_history_support.rs"]
mod support;
use support::DurableCase;
use support::RuntimeCase;
use support::WitnessAccess;
use support::now;

struct Original {
    decision: ProductionDecisionV2,
    decision_evidence: SignedLearningEvidenceV1,
    closure: OutcomeCreditClosureRequestV2,
}

impl Original {
    async fn decision_only(case: &DurableCase, runtime: &RuntimeCase, expires_at: u64) -> Self {
        let decision = decision("credit-runtime");
        let decision_evidence = case.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&decision).expect("Decision payload"),
            expires_at,
        );
        let Reply::Append(committed) = runtime
            .handle
            .call(Request::Decision {
                predecessor: Digest32::ZERO,
                decision: Box::new(decision.clone()),
                evidence: Box::new(decision_evidence.clone()),
            })
            .await
            .expect("normal Decision append")
        else {
            panic!("Decision receipt")
        };
        let time = now();
        let outcome = AuthenticatedOutcomeV1 {
            record_id: id("credit-runtime.outcome-record"),
            outcome_id: id("credit-runtime.outcome"),
            episode_id: decision.episode_id.clone(),
            observer: case.principals[1].clone(),
            observed_at: Some(time - 20),
            value: Some(FixedQ32::ONE),
            unit_profile_digest: digest("native-reward-units"),
            support_digest: digest("native-observation-support"),
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: time - 10,
                expected_delay_profile_digest: digest("native-delay-profile"),
                terminality: OutcomeTerminalityV1::Terminal,
                censoring_reason: None,
                correction_predecessor: None,
                finalized_at: Some(time - 5),
            },
        };
        let evidence = case.sign(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&outcome),
            expires_at,
        );
        let credit = CreditAllocationBatchV1 {
            batch_id: id("credit-runtime.batch"),
            episode_id: decision.episode_id.clone(),
            outcome_id: outcome.outcome_id.clone(),
            allocator: case.principals[2].clone(),
            terminal_outcome: FixedQ32::ONE,
            allocations: vec![CreditAllocationV1 {
                target_id: id("read"),
                credit: FixedQ32::ONE,
            }],
            conservation_residual: FixedQ32::ZERO,
            support_digest: digest("credit-runtime-support"),
            finalized: true,
        };
        let canonical =
            finalize_credit_batch(credit.clone(), now()).expect("normal credit structure");
        let credit_evidence = case.sign(
            LearningEvidenceRoleV1::CreditAllocator,
            &credit_batch_signing_payload_v2(&credit, canonical.batch_digest),
            expires_at,
        );
        Self {
            decision: decision.clone(),
            decision_evidence,
            closure: OutcomeCreditClosureRequestV2 {
                outcome: ObservedOutcomeRequestV2 {
                    run_id: decision.record_id,
                    expected_ledger_head: committed.chain_digest,
                    outcome,
                    evidence,
                },
                credit,
                credit_evidence,
            },
        }
    }

    async fn append_outcome(&self, runtime: &RuntimeCase) -> AppendReceipt {
        let original = &self.closure.outcome;
        match runtime
            .handle
            .call(Request::Outcome {
                predecessor: original.expected_ledger_head,
                outcome: Box::new(original.outcome.clone()),
                evidence: Box::new(original.evidence.clone()),
            })
            .await
            .expect("normal independent Outcome")
        {
            Reply::Append(receipt) => *receipt,
            _ => panic!("Outcome receipt"),
        }
    }

    fn append_credit(
        &self,
        runtime: &RuntimeCase,
        head: Digest32,
    ) -> Result<AppendReceipt, ProductionLedgerError> {
        runtime
            .learning
            .with_writer(|writer| {
                writer.append_credit_batch(
                    head,
                    self.closure.credit.clone(),
                    &self.closure.credit_evidence,
                    now(),
                )
            })
            .expect("existing owner lock")
    }
}

#[tokio::test]
async fn native_credit_history_reopens_after_expiry_and_preserves_lost_reply() {
    let case = DurableCase::new();
    let runtime = case.start(WitnessAccess::Writable, "first-artifacts").await;
    runtime.ready();
    let expires_at = now() + 2_000;
    let original = Original::decision_only(&case, &runtime, expires_at).await;
    let outcome = original.append_outcome(&runtime).await;
    let credit = original
        .append_credit(&runtime, outcome.chain_digest)
        .expect("normal signed credit");
    let before = runtime.bytes();
    let first = runtime
        .history(
            &original.decision,
            &original.decision_evidence,
            &original.closure,
        )
        .await
        .expect("native closure read");
    assert_eq!(first.authority, AuthorityPosture::DENY_ALL);
    let History::OutcomeAndCredit {
        decision,
        outcome: observed,
        credit: recorded,
    } = &first.state
    else {
        panic!("three exact facts")
    };
    assert_eq!(decision.append.sequence.get(), 1);
    assert_eq!(observed.append.chain_digest, outcome.chain_digest);
    let mut replay = credit;
    replay.disposition = AppendDisposition::IdempotentReplay;
    assert_eq!(recorded.append, replay);
    assert_eq!(recorded.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(recorded.witness, first.observed_witness);
    let mut lost = Box::pin(runtime.history(
        &original.decision,
        &original.decision_evidence,
        &original.closure,
    ));
    assert!(
        lost.as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(lost);
    tokio::time::timeout(Duration::from_secs(3), async {
        loop {
            match runtime.handle.call(Request::Snapshot).await {
                Err(Error::Busy) => tokio::task::yield_now().await,
                Ok(Reply::Snapshot(snapshot)) => {
                    assert_eq!(snapshot.records().len(), 3);
                    break;
                }
                _ => panic!("read queue fence"),
            }
        }
    })
    .await
    .expect("read admitted despite lost response");
    assert_eq!(runtime.bytes(), before);
    runtime.stop().await;
    tokio::time::timeout(Duration::from_secs(5), async {
        while now() <= expires_at {
            tokio::time::sleep(Duration::from_millis(5)).await;
        }
    })
    .await
    .expect("actual original evidence expiry");
    let reopened = case
        .start(WitnessAccess::Writable, "reopen-artifacts")
        .await;
    assert!(matches!(
        reopened
            .history(
                &original.decision,
                &original.decision_evidence,
                &original.closure
            )
            .await,
        Err(Error::NotReady)
    ));
    reopened.ready();
    assert!(matches!(
        original.append_credit(&reopened, outcome.chain_digest),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert_eq!(
        reopened
            .history(
                &original.decision,
                &original.decision_evidence,
                &original.closure
            )
            .await
            .expect("cold read"),
        first
    );
    assert_eq!(reopened.bytes(), before);
    reopened.stop().await;
}

#[tokio::test]
async fn native_credit_history_preserves_partial_batch_scope_and_current_gates() {
    let case = DurableCase::new();
    let runtime = case.start(WitnessAccess::Writable, "artifacts").await;
    assert!(matches!(
        runtime.handle.call(Request::Snapshot).await,
        Err(Error::NotReady)
    ));
    runtime.ready();
    let original = Original::decision_only(&case, &runtime, now() + 30_000).await;
    let before = runtime.bytes();
    let partial = runtime
        .history(
            &original.decision,
            &original.decision_evidence,
            &original.closure,
        )
        .await
        .expect("Decision only");
    assert!(matches!(
        partial.state,
        History::OutcomeAbsentCreditUnknown { .. }
    ));
    assert_eq!(partial.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(runtime.bytes(), before);
    let outcome = original.append_outcome(&runtime).await;
    let partial = runtime
        .history(
            &original.decision,
            &original.decision_evidence,
            &original.closure,
        )
        .await
        .expect("Outcome only");
    assert!(matches!(
        partial.state,
        History::OutcomeFoundRequestedCreditAbsent { .. }
    ));
    original
        .append_credit(&runtime, outcome.chain_digest)
        .expect("one normal batch");
    let before = runtime.bytes();
    let mut other = original.closure.clone();
    other.credit.batch_id = id("different-requested-batch");
    let canonical =
        finalize_credit_batch(other.credit.clone(), now()).expect("new requested identity");
    other.credit_evidence = case.sign(
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&other.credit, canonical.batch_digest),
        now() + 20_000,
    );
    let missing = runtime
        .history(&original.decision, &original.decision_evidence, &other)
        .await
        .expect("specified batch absent");
    assert!(matches!(
        missing.state,
        History::OutcomeFoundRequestedCreditAbsent { .. }
    ));
    let mut conflict = original.closure.clone();
    conflict.outcome.expected_ledger_head = digest("different-original-head");
    assert!(
        runtime
            .history(&original.decision, &original.decision_evidence, &conflict)
            .await
            .is_err()
    );
    let mut oversized = original.decision.clone();
    oversized.candidate_ids.resize(129, id("bounded-candidate"));
    assert!(matches!(
        runtime
            .history(&oversized, &original.decision_evidence, &original.closure)
            .await,
        Err(Error::Binding(_))
    ));
    let mut oversized = original.closure.clone();
    let allocation = oversized.credit.allocations[0].clone();
    oversized.credit.allocations.resize(257, allocation);
    assert!(matches!(
        runtime
            .history(&original.decision, &original.decision_evidence, &oversized)
            .await,
        Err(Error::Binding(_))
    ));
    assert_eq!(runtime.bytes(), before);
    let handle = runtime.handle.clone();
    runtime.stop().await;
    assert!(matches!(
        handle
            .call(Request::HistoricalOutcomeCredit {
                decision_predecessor: Digest32::ZERO,
                decision: Box::new(original.decision.clone()),
                decision_evidence: Box::new(original.decision_evidence.clone()),
                closure: Box::new(original.closure.clone()),
            })
            .await,
        Err(Error::Closed)
    ));
}

#[cfg(unix)]
#[tokio::test]
async fn native_credit_history_reopens_committed_unacknowledged_witness_failure() {
    let case = DurableCase::new();
    let runtime = case.start(WitnessAccess::Writable, "first-artifacts").await;
    runtime.ready();
    let original = Original::decision_only(&case, &runtime, now() + 30_000).await;
    let outcome = original.append_outcome(&runtime).await;
    runtime.stop().await;
    let readonly = case
        .start(WitnessAccess::ReadOnly, "readonly-artifacts")
        .await;
    readonly.ready();
    let Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) =
        original.append_credit(&readonly, outcome.chain_digest)
    else {
        panic!("real read-only witness failure after credit commit")
    };
    let before = readonly.bytes();
    readonly.stop().await;
    let reopened = case
        .start(WitnessAccess::ReadOnly, "recovery-artifacts")
        .await;
    reopened.ready();
    let history = reopened
        .history(
            &original.decision,
            &original.decision_evidence,
            &original.closure,
        )
        .await
        .expect("cold unacknowledged history");
    let History::OutcomeAndCredit { credit, .. } = history.state else {
        panic!("credit remains committed")
    };
    let mut expected = receipt;
    expected.disposition = AppendDisposition::IdempotentReplay;
    assert_eq!(credit.append, expected);
    assert_eq!(
        credit.state,
        HistoricalAppendStateV1::LedgerCommittedUnacknowledged
    );
    assert_eq!(credit.witness.anchor.sequence, 2);
    assert_eq!(history.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(reopened.bytes(), before);
    reopened.stop().await;
}
