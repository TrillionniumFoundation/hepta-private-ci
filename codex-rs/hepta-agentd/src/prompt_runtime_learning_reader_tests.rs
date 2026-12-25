//! Reader1..8 and lossless pending/acknowledged history in both actual feature builds.
use super::*;
use crate::prompt_runtime::StoredCanonicalLearningIntent;
use codex_hepta_codex_adapter::PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

#[path = "prompt_runtime_learning_reader_fixture.rs"]
mod format_fixture;

#[tokio::test]
async fn schema8_cold_reader_preserves_full_signed_intent_and_real_phase_switch() {
    let (fixture, binding, original) = format_fixture::original_state().await;
    let before = fixture.state_bytes();
    let value: serde_json::Value = serde_json::from_slice(&before).expect("actual state");
    assert_eq!(value["schema"], 8);
    let owner = Arc::new(fixture.open());
    let read = owner
        .canonical_learning_intent(
            &binding.output.snapshot.run_id,
            &binding.output.dispatch.attempt_id,
        )
        .expect("same writer read")
        .expect("original pending history");
    assert_eq!(read, original);
    assert_eq!(
        read.bind_output(binding.output.clone())
            .expect("full reconstruction"),
        binding
    );
    assert_eq!(
        serde_json::to_vec(&read).expect("round trip"),
        serde_json::to_vec(&original).expect("original DTO")
    );
    assert!(read.acknowledgement().expect("pending").is_none());
    let result = owner.persist_canonical_learning_intent(original.clone());
    assert_eq!(
        result.is_ok(),
        PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1,
        "Phase A truly rejects producer requests; Phase B idempotently retains the original"
    );
    assert_eq!(
        fixture.state_bytes(),
        before,
        "reader and idempotent repeat never renew time"
    );
    assert_eq!(read.verified_unix_ms(), format_fixture::VERIFIED_UNIX_MS);
    let mut changed = binding.output.clone();
    changed.dispatch.attempt_id = "different.nonce".into();
    assert!(read.bind_output(changed).is_err());
}

#[tokio::test]
async fn schema8_reader_rejects_downgrade_key_ack_and_signed_payload_corruption() {
    let (fixture, _, original) = format_fixture::original_state().await;
    let raw: serde_json::Value = serde_json::from_slice(&fixture.state_bytes()).expect("state");
    for schema in 1..=7 {
        let mut altered = raw.clone();
        altered["schema"] = serde_json::json!(schema);
        assert!(
            restore_state(serde_json::from_value(altered).expect("same field types")).is_err(),
            "schema {schema} cannot adopt or silently drop an original signed learning intent"
        );
    }
    for field in [
        "run_id",
        "host_attempt_id",
        "capture_payload",
        "verified_unix_ms",
        "decision",
        "outcome",
        "outcome_evidence",
        "relation_evidence",
        "append",
    ] {
        let mut altered = raw.clone();
        let row = &mut altered["canonical_learning"][0];
        match field {
            "run_id" | "host_attempt_id" => row[field] = serde_json::json!("another.identity"),
            "capture_payload" => row[field][0] = serde_json::json!(0),
            "verified_unix_ms" => row[field] = serde_json::json!(10),
            "decision" => row[field]["selected_candidate_id"] = serde_json::json!("another.action"),
            "outcome" => row[field]["value_raw"] = serde_json::json!(0),
            "outcome_evidence" => row[field]["signature"] = serde_json::json!([1, 2]),
            "relation_evidence" => {
                row[field]["payload_digest"] =
                    serde_json::to_value([0_u8; 32]).expect("zero digest")
            }
            "append" => {
                row[field] = serde_json::json!({
                    "disposition": 2, "sequence": 1,
                    "event_digest": vec![1_u8; 32], "chain_digest": vec![2_u8; 32],
                })
            }
            _ => unreachable!("fixed test fields"),
        }
        assert_ne!(altered, raw);
        assert!(
            serde_json::from_value::<StoredPromptRuntimeState>(altered)
                .map(|stored| restore_state(stored).is_err())
                .unwrap_or(true),
            "corrupted original field {field}"
        );
    }
    assert_eq!(
        original.verified_unix_ms(),
        format_fixture::VERIFIED_UNIX_MS
    );
}

#[tokio::test]
async fn schema8_original_ack_is_monotone_and_cannot_be_replaced_by_equal_value() {
    let (fixture, binding, original) = format_fixture::original_state().await;
    let append = AppendReceipt {
        disposition: AppendDisposition::Appended,
        sequence: LogicalSequence::new(8).expect("next sequence"),
        event_digest: digest("explicit format-only Outcome event"),
        chain_digest: digest("explicit format-only Outcome chain"),
    };
    let mut serialized = serde_json::to_value(&original).expect("original");
    serialized["append"] = serde_json::json!({
        "disposition": 0, "sequence": append.sequence.get(),
        "event_digest": append.event_digest.into_array(),
        "chain_digest": append.chain_digest.into_array(),
    });
    let acknowledged: StoredCanonicalLearningIntent =
        serde_json::from_value(serialized).expect("explicit historical format fixture");
    let owner = fixture.open();
    owner
        .commit_state(|state| {
            state
                .canonical_learning
                .insert(original.attempt_id().into(), acknowledged.clone());
            Ok(())
        })
        .expect("same atomic writer for the acknowledgement format");
    let before = fixture.state_bytes();
    drop(owner);
    let cold = fixture.open();
    let read = cold
        .canonical_learning_intent(&binding.output.snapshot.run_id, original.attempt_id())
        .expect("cold read")
        .expect("history");
    assert_eq!(
        read.acknowledgement().expect("full retained ACK"),
        Some(append.clone())
    );
    let mut other = append;
    other.chain_digest = digest("different actual append");
    assert!(
        cold.acknowledge_canonical_learning_intent(&read, &other)
            .is_err(),
        "Phase A disables all new writes; Phase B rejects replacement of original identity"
    );
    assert_eq!(fixture.state_bytes(), before);
}
