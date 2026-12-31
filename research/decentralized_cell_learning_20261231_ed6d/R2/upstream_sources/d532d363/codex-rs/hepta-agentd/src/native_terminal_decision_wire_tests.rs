//! Synthetic original credentials; the actual historical owner remains decisive.
use super::*;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;
use crate::intuition_policy::shared_terminal_runtime_tests::support::decision;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use serde_json::json;

#[tokio::test]
async fn original_intent_round_trip_matches_signed_payload_and_exact_history() {
    let f = Fixture::new(WitnessMode::Writable).await;
    let decision = decision("wire-original");
    let payload = decision_signing_payload_v2(&decision).expect("original payload");
    let evidence = f.signing.sign(LearningEvidenceRoleV1::Generator, &payload);
    let original = NativeTerminalDecisionV1 {
        predecessor: Digest32::ZERO,
        decision,
        evidence,
    };
    let appended = f
        .learning
        .with_writer(|writer| {
            writer.append_decision(
                original.predecessor,
                original.decision.clone(),
                &original.evidence,
                f.signing.now,
            )
        })
        .expect("sink")
        .expect("original acknowledgement");
    let bytes = encode_native_terminal_decision_v1(&original).expect("encode");
    let decoded = decode_native_terminal_decision_v1(&bytes).expect("decode");
    assert_eq!(decoded, original);
    assert_eq!(
        decision_signing_payload_v2(&decoded.decision).expect("decoded payload"),
        payload
    );
    let history = f
        .learning
        .with_writer(|writer| {
            writer.historical_decision_receipt(
                decoded.predecessor,
                &decoded.decision,
                &decoded.evidence,
            )
        })
        .expect("sink")
        .expect("historical check")
        .expect("original receipt");
    assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(history.append.chain_digest, appended.chain_digest);
    let mut substituted = decoded;
    substituted.evidence.signature[0] ^= 1;
    // Shape decoding creates no authority: the historical owner rejects changed evidence.
    let substituted = decode_native_terminal_decision_v1(
        &encode_native_terminal_decision_v1(&substituted).expect("shape encode"),
    )
    .expect("shape decode");
    assert!(
        f.learning
            .with_writer(|writer| writer.historical_decision_receipt(
                substituted.predecessor,
                &substituted.decision,
                &substituted.evidence
            ))
            .expect("sink")
            .is_err()
    );
}

#[tokio::test]
async fn malformed_or_incomplete_original_claims_are_rejected() {
    let f = Fixture::new(WitnessMode::Writable).await;
    let decision = decision("wire-invalid");
    let evidence = f.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision).expect("payload"),
    );
    let original = NativeTerminalDecisionV1 {
        predecessor: Digest32::ZERO,
        decision,
        evidence,
    };
    let value: serde_json::Value =
        serde_json::from_slice(&encode_native_terminal_decision_v1(&original).expect("encode"))
            .expect("JSON");
    for variant in 0..6 {
        let mut invalid = value.clone();
        match variant {
            0 => invalid["original"]["evidence"]["role"] = json!("observer"),
            1 => invalid["original"]["evidence"]["signature"] = json!([1, 2]),
            2 => invalid["original"]["decision"]["selected_propensity"] = json!(4_294_967_297_u64),
            3 => {
                invalid["original"]["decision"]["completeness"]["complete_for_generator"] =
                    json!(false)
            }
            4 => invalid["original"]["decision"]["extra_authority"] = json!(true),
            5 => invalid["original"]["decision"]["candidate_ids"] = json!(vec!["x"; 129]),
            _ => unreachable!(),
        }
        assert!(
            decode_native_terminal_decision_v1(&serde_json::to_vec(&invalid).expect("JSON"))
                .is_err()
        );
    }
    assert!(decode_native_terminal_decision_v1(&vec![b' '; MAX_BYTES + 1]).is_err());
}
