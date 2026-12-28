//! Public process output for existing typed history, without a fresh commit ACK.

use codex_hepta_agentd::SharedTerminalRuntimeRecoveryV1;
use codex_hepta_infer_worker_host::native_app_server::NativeDurableCaptureV1;
use codex_hepta_intelligence::OutcomeCreditHistoryReceiptV1;
use codex_hepta_intelligence::OutcomeCreditHistoryStateV1;
use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerWitnessFrontier;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::LogicalSequence;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use serde_json::json;

#[test]
fn historical_credit_status_preserves_partial_and_unacknowledged_facts() {
    let witness = LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence: 2,
            chain_digest: Digest32::of_bytes(b"outcome-chain"),
        },
        segment: Some(0),
        sealed: false,
    };
    let binding = Digest32::of_bytes(b"original-ledger-binding");
    let decision = HistoricalAppendReceiptV1 {
        state: HistoricalAppendStateV1::WitnessAcknowledged,
        ledger_binding_digest: binding,
        append: AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            sequence: LogicalSequence::new(/*value*/ 1).expect("Decision sequence"),
            event_digest: Digest32::of_bytes(b"decision-event"),
            chain_digest: Digest32::of_bytes(b"decision-chain"),
        },
        witness,
    };
    let outcome = HistoricalAppendReceiptV1 {
        state: HistoricalAppendStateV1::WitnessAcknowledged,
        ledger_binding_digest: binding,
        append: AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            sequence: LogicalSequence::new(/*value*/ 2).expect("Outcome sequence"),
            event_digest: Digest32::of_bytes(b"outcome-event"),
            chain_digest: witness.anchor.chain_digest,
        },
        witness,
    };
    let credit = HistoricalAppendReceiptV1 {
        // The ledger is ahead of the independent witness. Process output must
        // retain this fact even when it has all three historical records.
        state: HistoricalAppendStateV1::LedgerCommittedUnacknowledged,
        ledger_binding_digest: binding,
        append: AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            sequence: LogicalSequence::new(/*value*/ 3).expect("Credit sequence"),
            event_digest: Digest32::of_bytes(b"credit-event"),
            chain_digest: Digest32::of_bytes(b"credit-chain"),
        },
        witness,
    };
    let expected_partial = format!("OutcomeAbsentCreditUnknown {{ decision: {decision:?} }}");
    let expected_missing = format!(
        "OutcomeFoundRequestedCreditAbsent {{ decision: {decision:?}, outcome: {outcome:?} }}"
    );
    let expected_complete = format!(
        "OutcomeAndCredit {{ decision: {decision:?}, outcome: {outcome:?}, credit: {credit:?} }}"
    );
    let cases = [
        (
            OutcomeCreditHistoryStateV1::DecisionAbsentRemainderUnknown,
            "DecisionAbsentRemainderUnknown".to_string(),
        ),
        (
            OutcomeCreditHistoryStateV1::OutcomeAbsentCreditUnknown {
                decision: decision.clone(),
            },
            expected_partial,
        ),
        (
            OutcomeCreditHistoryStateV1::OutcomeFoundRequestedCreditAbsent {
                decision: decision.clone(),
                outcome: outcome.clone(),
            },
            expected_missing,
        ),
        (
            OutcomeCreditHistoryStateV1::OutcomeAndCredit {
                decision,
                outcome,
                credit,
            },
            expected_complete,
        ),
    ];
    for (index, (state, historical_state)) in cases.into_iter().enumerate() {
        let attempt_id = format!("history-attempt-{index}");
        let run_id = format!("history-run-{index}");
        let episode_id = format!("history-episode-{index}");
        let receipt = OutcomeCreditHistoryReceiptV1 {
            run_id: StableId::new(run_id.clone()).expect("run"),
            episode_id: StableId::new(episode_id.clone()).expect("episode"),
            observed_witness: witness,
            state,
            authority: AuthorityPosture::DENY_ALL,
        };
        let capture = NativeDurableCaptureV1::HistoricalOutcomeReceipt {
            attempt_id: attempt_id.clone(),
            recovery: Box::new(SharedTerminalRuntimeRecoveryV1::HistoricalOutcomeCredit(
                Box::new(receipt),
            )),
        };
        assert_eq!(
            capture.process_status(),
            json!({
                "state":"historical_outcome_receipt",
                "attempt_id":attempt_id,
                "receipt":{
                    "state":"historical_outcome_credit",
                    "run_id":run_id,
                    "episode_id":episode_id,
                    "historical_state":historical_state,
                    "witness_sequence":2,
                },
            })
        );
    }
}
