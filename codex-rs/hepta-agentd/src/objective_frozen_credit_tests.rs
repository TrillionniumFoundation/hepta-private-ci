use super::*;
use codex_hepta_agent_protocol::frozen_credit::FrozenCreditRow;

fn batch() -> FrozenCreditBatchV1 {
    FrozenCreditBatchV1 {
        cutoff_sequence: 2,
        global_training_count: 1,
        rows: vec![FrozenCreditRow {
            action_id: "action.1".to_string(),
            source_receipt_digest: Digest32::of_bytes(b"document-token").to_string(),
            feedback_receipt_digest: Digest32::of_bytes(b"label").to_string(),
            action_sequence: 1,
            feedback_sequence: 2,
            split: FrozenCreditSplit::Training,
            signed_drive_q24: [Q, -Q],
            probability_q24: [Q / 4, Q / 4],
            observed_group: 1,
        }],
    }
}

fn calculate(b: &FrozenCreditBatchV1, body: &[u8]) -> Result<FrozenCreditPreviewV1, String> {
    propose(
        b,
        Digest32::of_bytes(b"owner"),
        Digest32::of_bytes(b"objective"),
        Digest32::of_bytes(b"model"),
        Digest32::of_bytes(body),
        3,
    )
}

#[test]
fn routes_signed_drives_and_label_into_two_no_authority_deltas() {
    let b = batch();
    let first = calculate(&b, b"body").expect("preview");
    assert_eq!(first.delta_q24, [3 * Q / 8, Q / 8]);
    assert_eq!(first, calculate(&b, b"body").expect("same signed input"));
    let changed = calculate(&b, b"different").expect("new signed input");
    assert_ne!(first.causal_training_digest, changed.causal_training_digest);
}

#[test]
fn rejects_future_held_invalid_probability_and_duplicate_inputs() {
    let mut future = batch();
    future.rows[0].feedback_sequence += 1;
    assert_eq!(
        calculate(&future, b"b").expect_err("future"),
        "FutureFeedback"
    );
    let mut held = batch();
    held.rows[0].split = FrozenCreditSplit::FrozenEvaluation;
    assert_eq!(
        calculate(&held, b"b").expect_err("held"),
        "FrozenEvaluationLeak"
    );
    let mut outside = batch();
    outside.rows[0].probability_q24 = [Q, 1];
    assert_eq!(
        calculate(&outside, b"b").expect_err("probability"),
        "invalid label or group probabilities"
    );
    let mut dup = batch();
    dup.global_training_count = 2;
    dup.rows.push(dup.rows[0].clone());
    assert_eq!(
        calculate(&dup, b"b").expect_err("duplicate"),
        "DuplicateAction"
    );
}
