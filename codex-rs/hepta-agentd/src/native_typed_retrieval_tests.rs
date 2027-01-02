//! Typed owner admission tests; physical claims here are explicit fixture values.
use crate::cognitive_retrieval_learning::RetrievalCommitProgressV2;
use crate::cognitive_retrieval_learning::RetrievalCommitQueryV2;
use crate::cognitive_retrieval_learning::tests::observation;
use crate::cognitive_retrieval_learning::wire;
use crate::*;
use codex_hepta_agent_protocol::cognitive_learning::RetrievalCommitEvidenceV2;
use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

#[path = "native_typed_retrieval_test_support.rs"]
mod support;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use support::TypedCapture;
use support::digest;

#[tokio::test]
async fn typed_prepare_preserves_original_assignment_and_separate_ledgers_without_writes() {
    let mut f = TypedCapture::new().await;
    let task = f.capture.fixture.start();
    let before = f.bytes();
    let prepared = f.prepare().await;
    let binding = prepared.binding();
    assert_eq!(binding.input, f.input);
    assert_ne!(
        binding.input.native_use.turn_payload_digest,
        binding
            .terminal
            .observation
            .codex_request_digest
            .to_string()
    );
    assert_ne!(
        binding.learning_ledger_binding_digest.to_string(),
        binding.input.retrieval.key.ledger_binding_digest
    );
    assert_ne!(
        binding.terminal.observation.run_id.as_str(),
        binding.input.retrieval.key.episode_id
    );
    let encoded = native_typed_retrieval_capture_payload_v3(binding).expect("canonical capture");
    assert_eq!(
        decode_native_typed_retrieval_capture_payload_v3(&encoded).expect("decode"),
        *binding
    );
    assert!(decode_native_retrieval_terminal_capture_payload_v2(&encoded).is_err());
    let mut trailing = encoded.clone();
    trailing.push(0);
    assert!(decode_native_typed_retrieval_capture_payload_v3(&trailing).is_err());
    assert_eq!(f.bytes(), before);
    f.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn typed_other_request_assignment_history_and_unknown_states_cannot_prepare() {
    let mut f = TypedCapture::new().await;
    let task = f.capture.fixture.start();
    let before = f.bytes();
    for case in 0..8 {
        let mut input = f.input.clone();
        match case {
            0 => input.retrieval.key.request_digest = digest("other-query").to_string(),
            1 => {
                let RetrievalCommitEvidenceV2::Committed {
                    assignment: Some(a),
                    ..
                } = &mut input.retrieval.evidence
                else {
                    panic!("original assignment")
                };
                a.cue_digest = digest("other-assignment").to_string();
            }
            2 => input.native_use.native_request_id = "other-native-request".into(),
            3 => input.retrieval.evidence = RetrievalCommitEvidenceV2::Unavailable,
            4 => {
                input.retrieval.evidence = RetrievalCommitEvidenceV2::Unresolved {
                    prepared_assignment: None,
                }
            }
            5 => input.retrieval.evidence = RetrievalCommitEvidenceV2::NotObserved,
            6 => {
                let key = &input.retrieval.key;
                let query = RetrievalCommitQueryV2::new(
                    key.owner_agent_id.clone(),
                    key.original_body_generation,
                    StableId::new(key.operation_id.clone()).expect("operation"),
                    key.ledger_binding_digest.parse().expect("ledger"),
                    key.request_digest.parse().expect("request"),
                )
                .expect("key");
                let row = f
                    .sink
                    .recover_retrieval_commit(&query)
                    .expect("history")
                    .expect("original row");
                input.retrieval.evidence =
                    wire::observed(&row, /*prepared_assignment_matched*/ true);
            }
            _ => input.native_use.started_revision = input.native_use.dispatch_revision,
        }
        assert!(
            f.capture
                .fixture
                .handle
                .call(f.request(input))
                .await
                .is_err(),
            "case {case}"
        );
        assert_eq!(f.bytes(), before);
    }
    f.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn typed_signed_claim_changes_and_actual_source_revocation_refuse_append() {
    let mut f = TypedCapture::new().await;
    let task = f.capture.fixture.start();
    let prepared = f.prepare().await;
    let before = f.bytes();
    let mut foreign = prepared.binding().clone();
    foreign.input.native_use.exchange_reply_digest = digest("different-original-reply").to_string();
    assert!(
        f.capture
            .fixture
            .handle
            .call(Request::CommitNativeTypedRetrievalTerminal {
                prepared: prepared.clone(),
                signed: Box::new(f.signed(&foreign)),
            })
            .await
            .is_err()
    );
    assert_eq!(f.bytes(), before);
    let signed = f.signed(prepared.binding());
    f.capture
        .fixture
        .source
        .revoke_shared_experience(&f.capture.access, &f.capture.source)
        .await
        .expect("actual source owner revocation");
    assert!(
        f.capture
            .fixture
            .handle
            .call(Request::CommitNativeTypedRetrievalTerminal {
                prepared,
                signed: Box::new(signed),
            })
            .await
            .is_err()
    );
    assert_eq!(f.bytes(), before);
    f.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn typed_real_retrieval_witness_failure_after_prepare_cannot_append_outcome() {
    let mut f = TypedCapture::new().await;
    let task = f.capture.fixture.start();
    let prepared = f.prepare().await;
    let signed = f.signed(prepared.binding());
    f.sink.truncate_witness_for_test(/*length*/ 0);
    let key = &f.input.retrieval.key;
    let query = RetrievalCommitQueryV2::for_request(
        key.owner_agent_id.clone(),
        key.original_body_generation,
        StableId::new("another-original-operation").expect("id"),
        key.ledger_binding_digest.parse().expect("ledger"),
        "second query",
        /*limit*/ 4,
    )
    .expect("key");
    let mut progress = RetrievalCommitProgressV2::new(query, /*rpc_request_id*/ 8);
    let value = observation("poison-original-witness");
    assert!(
        f.sink
            .record_retrieval_once(
                &mut progress,
                &value,
                &[],
                /*context_exposed*/ false,
                /*published_context_digest*/ None,
                /*downstream_policy_digest*/ None,
                ProbabilityQ32::ONE,
            )
            .await
            .is_err()
    );
    let after_fault = f.bytes();
    assert!(
        f.capture
            .fixture
            .handle
            .call(Request::CommitNativeTypedRetrievalTerminal {
                prepared,
                signed: Box::new(signed),
            })
            .await
            .is_err()
    );
    assert_eq!(f.bytes(), after_fault);
    assert_eq!(f.capture.records().len(), 1);
    f.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn typed_one_outcome_and_exact_history_do_not_invent_usefulness_or_reappend() {
    let mut f = TypedCapture::new().await;
    let task = f.capture.fixture.start();
    let prepared = f.prepare().await;
    let signed = f.signed(prepared.binding());
    let predecessor = prepared.expected_predecessor();
    let retrieval_before = f.bytes()[..2].to_vec();
    let Reply::Append(append) = f
        .capture
        .fixture
        .handle
        .call(Request::CommitNativeTypedRetrievalTerminal {
            prepared,
            signed: Box::new(signed.clone()),
        })
        .await
        .expect("original append")
    else {
        panic!("append reply")
    };
    let after = f.bytes();
    let records = f.capture.records();
    assert_eq!(records.len(), 2);
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &records[1].event else {
        panic!("Outcome")
    };
    assert_eq!(outcome.value, None);
    for _ in 0..2 {
        let Reply::HistoricalAppend(Some(history)) = f
            .capture
            .fixture
            .handle
            .call(Request::HistoricalOutcome {
                predecessor,
                outcome: Box::new(signed.outcome.clone()),
                evidence: Box::new(signed.outcome_evidence.clone()),
            })
            .await
            .expect("historical observation")
        else {
            panic!("history reply")
        };
        assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(
            history.append,
            AppendReceipt {
                disposition: AppendDisposition::IdempotentReplay,
                ..(*append).clone()
            }
        );
        assert_eq!(f.bytes(), after);
    }
    assert_eq!(f.bytes()[..2].to_vec(), retrieval_before);
    f.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn typed_cancellation_after_prepare_does_not_train() {
    let mut f = TypedCapture::new().await;
    let task = f.capture.fixture.start();
    let prepared = f.prepare().await;
    let signed = f.signed(prepared.binding());
    let before = f.bytes();
    f.capture.fixture.cancellation.cancel();
    assert!(
        f.capture
            .fixture
            .handle
            .call(Request::CommitNativeTypedRetrievalTerminal {
                prepared,
                signed: Box::new(signed),
            })
            .await
            .is_err()
    );
    task.await.expect("join").expect("shutdown");
    assert_eq!(f.bytes(), before);
}
