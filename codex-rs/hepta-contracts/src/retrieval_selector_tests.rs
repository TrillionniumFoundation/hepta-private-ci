use super::*;
use pretty_assertions::assert_eq;

// Frozen field order and scalar representations of the original AgentProtocol V1 wire.
// Keep this literal independent of the current serializer.
const ORIGINAL_V1_WIRE: &str = concat!(
    r#"{"schema_version":1,"#,
    r#""owner_agent_id":"018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12","#,
    r#""owner_generation":7,"#,
    r#""publication_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","#,
    r#""original_request_id":3,"#,
    r#""ledger_binding_digest":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","#,
    r#""record_id":"retrieval-assignment-v2:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc","#,
    r#""episode_id":"retrieval-episode-v2:3:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","#,
    r#""sequence":1,"#,
    r#""event_digest":"dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd","#,
    r#""predecessor_chain_digest":"0000000000000000000000000000000000000000000000000000000000000000","#,
    r#""chain_digest":"eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee","#,
    r#""context_exposed":true,"#,
    r#""published_context_digest":"ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"}"#,
);

fn original_selector() -> CognitiveRetrievalAssignmentSelectorV1 {
    CognitiveRetrievalAssignmentSelectorV1 {
        schema_version: 1,
        owner_agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("owner"),
        owner_generation: 7,
        publication_id: "a".repeat(64),
        original_request_id: 3,
        ledger_binding_digest: "b".repeat(64),
        record_id: format!("retrieval-assignment-v2:{}", "c".repeat(64)),
        episode_id: format!("retrieval-episode-v2:3:{}", "a".repeat(64)),
        sequence: 1,
        event_digest: "d".repeat(64),
        predecessor_chain_digest: "0".repeat(64),
        chain_digest: "e".repeat(64),
        context_exposed: true,
        published_context_digest: Some("f".repeat(64)),
    }
}

#[test]
fn original_selector_wire_bytes_and_empty_ack_null_are_preserved() {
    let expected = original_selector();
    expected.validate().expect("original valid selector");
    let decoded: CognitiveRetrievalAssignmentSelectorV1 =
        serde_json::from_str(ORIGINAL_V1_WIRE).expect("original wire");
    assert_eq!(decoded, expected);
    assert_eq!(
        serde_json::to_string(&expected).expect("encode"),
        ORIGINAL_V1_WIRE
    );

    let mut empty = expected;
    empty.context_exposed = false;
    empty.published_context_digest = None;
    empty.validate().expect("original empty ACK");
    let expected_wire = ORIGINAL_V1_WIRE.replace(
        &format!(
            r#""context_exposed":true,"published_context_digest":"{}""#,
            "f".repeat(64)
        ),
        r#""context_exposed":false,"published_context_digest":null"#,
    );
    assert_eq!(
        serde_json::to_string(&empty).expect("empty encode"),
        expected_wire
    );
    assert_eq!(
        serde_json::from_str::<CognitiveRetrievalAssignmentSelectorV1>(&expected_wire)
            .expect("empty decode"),
        empty
    );
}

#[test]
fn original_selector_validation_errors_remain_exact() {
    let source = original_selector();
    let mut cases = Vec::new();
    for field in ["schema_version", "owner_generation", "sequence"] {
        let mut value = source.clone();
        match field {
            "schema_version" => value.schema_version = 2,
            "owner_generation" => value.owner_generation = 0,
            "sequence" => value.sequence = 0,
            _ => unreachable!(),
        }
        cases.push((
            value,
            "invalid retrieval selector version, generation or sequence",
        ));
    }
    let mut value = source.clone();
    value.publication_id = "A".repeat(64);
    cases.push((value, "invalid retrieval selector digest"));
    let mut value = source.clone();
    value.predecessor_chain_digest = "a".repeat(64);
    cases.push((
        value,
        "retrieval selector predecessor disagrees with sequence",
    ));
    let mut value = source.clone();
    value.record_id = "another-record".to_string();
    cases.push((value, "invalid retrieval selector record identity"));
    let mut value = source.clone();
    value.original_request_id += 1;
    cases.push((
        value,
        "retrieval selector episode disagrees with original publication",
    ));
    let mut value = source.clone();
    value.context_exposed = false;
    cases.push((
        value,
        "retrieval selector exposure disagrees with context binding",
    ));
    let mut value = source;
    value.published_context_digest = Some("0".repeat(64));
    cases.push((value, "invalid retrieval selector digest"));
    for (value, expected_error) in cases {
        assert_eq!(value.validate(), Err(expected_error.to_string()));
    }
}

#[test]
fn original_selector_decoder_keeps_unknown_field_and_agent_id_checks() {
    let original = serde_json::to_value(original_selector()).expect("original shape");
    let mut unknown = original.clone();
    unknown["reward"] = serde_json::json!(1);
    assert!(serde_json::from_value::<CognitiveRetrievalAssignmentSelectorV1>(unknown).is_err());
    for malformed_owner in [
        "018F4F72-5f8f-7cc1-8f55-df9fb3aa2c12",
        "018f4f72-5f8f-0cc1-8f55-df9fb3aa2c12",
        "018f4f72-5f8f-7cc1-cf55-df9fb3aa2c12",
    ] {
        let mut malformed = original.clone();
        malformed["owner_agent_id"] = serde_json::json!(malformed_owner);
        assert!(
            serde_json::from_value::<CognitiveRetrievalAssignmentSelectorV1>(malformed).is_err()
        );
    }
}

#[test]
fn original_maximum_selector_counters_keep_integer_precision() {
    let mut value = original_selector();
    value.owner_generation = u64::MAX;
    value.original_request_id = u64::MAX;
    value.episode_id = format!("retrieval-episode-v2:{}:{}", u64::MAX, value.publication_id);
    value.sequence = u64::MAX;
    value.predecessor_chain_digest = "1".repeat(64);
    value.validate().expect("maximum original integers");
    let expected_wire = ORIGINAL_V1_WIRE
        .replace(
            r#""owner_generation":7"#,
            r#""owner_generation":18446744073709551615"#,
        )
        .replace(
            r#""original_request_id":3"#,
            r#""original_request_id":18446744073709551615"#,
        )
        .replace(
            "retrieval-episode-v2:3:",
            "retrieval-episode-v2:18446744073709551615:",
        )
        .replace(r#""sequence":1,"#, r#""sequence":18446744073709551615,"#)
        .replace(&"0".repeat(64), &"1".repeat(64));
    assert_eq!(
        serde_json::to_string(&value).expect("maximum encode"),
        expected_wire
    );
    assert_eq!(
        serde_json::from_str::<CognitiveRetrievalAssignmentSelectorV1>(&expected_wire)
            .expect("maximum decode"),
        value
    );
}
