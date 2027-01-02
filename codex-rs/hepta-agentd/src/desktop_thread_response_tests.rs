//! Return-correlation fixtures only. These JSON values are not Root grants,
//! typed application receipts, or evidence of an actual application effect.
use super::*;

#[test]
fn a_later_application_cannot_inherit_the_first_applications_success() {
    for (first_tool, later_tool, destination) in [
        (REPLACE_TOOL, CALCULATOR_EVALUATE_TOOL, "trill.notes:first"),
        (
            CALCULATOR_EVALUATE_TOOL,
            REPLACE_TOOL,
            "trill.calculator:first",
        ),
    ] {
        let reference = json!({"tool":first_tool,"turn_id":"same-original-turn",
            "call_id":"first-original-call","callback_sha256":"1".repeat(64)});
        let original = json!({"source_domain":"original_protected_sender_reference",
            "provenance":reference,"operation_id":"original-operation",
            "original_destination":destination,"original_target":{"incarnation":"first"},
            "state":"Committed","receipt_utf8":"explicit protocol fixture"});
        assert!(response_succeeded(first_tool, &original));
        assert!(!response_succeeded(later_tool, &original));
        let callback = json!({"tool":later_tool,"turn_id":"same-original-turn",
            "call_id":"later-original-call"});
        let refused = fenced_response(callback.clone(), reference.clone(), original.clone());
        assert!(!response_succeeded(later_tool, &refused));
        assert!(!response_succeeded(first_tool, &refused));
        assert_eq!(refused["requested_effect_performed"], false);
        assert_eq!(refused["callback"], callback);
        assert_eq!(refused["original_reference"], reference);
        assert_eq!(refused["original_operation"], original);
        assert!(refused.get("receipt_utf8").is_none());
        assert!(refused.get("state").is_none());
        assert_eq!(
            refused["original_operation"]["original_destination"],
            destination
        );
    }
}

#[test]
fn missing_history_and_current_state_do_not_manufacture_an_effect_success() {
    for tool in [
        REPLACE_TOOL,
        CALCULATOR_EVALUATE_TOOL,
        STATUS_TOOL,
        CALCULATOR_STATUS_TOOL,
    ] {
        for value in [
            json!({"status":"unknown","reason":"original_request_not_observed"}),
            json!({"current_state":{"revision":1,"result":"42"}}),
            json!({"status":"fenced","state":"Committed","receipt_utf8":"nested-success"}),
        ] {
            assert!(!response_succeeded(tool, &value));
        }
    }
    for (tool, other) in [
        (READ_TOOL, CALCULATOR_READ_TOOL),
        (CALCULATOR_READ_TOOL, READ_TOOL),
    ] {
        let state = json!({"provenance":{"tool":tool},"current_state":{"revision":3}});
        assert!(response_succeeded(tool, &state));
        assert!(!response_succeeded(other, &state));
        assert!(!response_succeeded(REPLACE_TOOL, &state));
        assert!(!response_succeeded(CALCULATOR_EVALUATE_TOOL, &state));
    }
}

#[test]
fn bounded_fenced_calculator_response_preserves_the_reviewed_original_receipt() {
    use codex_hepta_memory::CalculatorOperator;
    use codex_hepta_memory::CalculatorTargetIdentity;
    use codex_hepta_memory::CalculatorValueState;
    use codex_hepta_memory::OriginalDesktopThreadReference;
    use std::fmt::Write as _;

    let target = CalculatorTargetIdentity {
        session_instance: "1".repeat(32),
        task_id: 1,
        incarnation: "2".repeat(32),
    };
    target.validate().expect("valid Calculator fixture target");
    let state = CalculatorValueState {
        left: "20".into(),
        operator: Some(CalculatorOperator::Add),
        right: "22".into(),
        result: "42".into(),
    };
    let state_sha256 = state.digest().expect("bounded Calculator fixture state");
    let operation_id = "desktop-calculator-original";
    let receipt_value = json!({
        "schema_version":1, "target":target, "operation_id":operation_id,
        "payload_sha256":"3".repeat(64),
        "result":{"status":"applied", "previous_revision":0, "revision":1,
            "state":state, "state_sha256":state_sha256.as_str()}
    });
    // Unicode escapes and trailing JSON whitespace are valid wire encodings.
    // Preserve the original bytes rather than reserializing this causal receipt.
    let canonical = serde_json::to_string(&receipt_value).expect("Calculator fixture JSON");
    let mut receipt = String::new();
    let mut in_string = false;
    let mut escaped_characters = 0;
    for ch in canonical.chars() {
        if ch == '"' {
            in_string = !in_string;
            receipt.push(ch);
        } else if in_string && ch.is_ascii_alphanumeric() && escaped_characters < 350 {
            write!(&mut receipt, "\\u{:04x}", u32::from(ch)).expect("write to String");
            escaped_characters += 1;
        } else {
            receipt.push(ch);
        }
    }
    assert_eq!(escaped_characters, 350);
    assert!(receipt.len() <= 2_958);
    receipt.push_str(&" ".repeat(2_958 - receipt.len()));
    assert_eq!(receipt.len(), 2_958);
    assert!(receipt.len() <= codex_hepta_memory::CALCULATOR_RESPONSE_MAX_BYTES);
    assert_eq!(
        serde_json::from_str::<Value>(&receipt).expect("valid Unicode-escaped receipt"),
        receipt_value
    );

    let reference = OriginalDesktopThreadReference {
        profile: "organ.desktop.thread-tool.v1".into(),
        tool: CALCULATOR_EVALUATE_TOOL.into(),
        app_server_session_id: "s".repeat(256),
        thread_id: "t".repeat(128),
        turn_id: "u".repeat(128),
        call_id: "c".repeat(128),
        callback_sha256: "4".repeat(64),
    };
    reference
        .validate_shape()
        .expect("bounded original reference");
    let original = json!({
        "source_domain":"original_protected_sender_reference",
        "selection_scope":"retained_original_operation",
        "provenance":reference, "operation_id":operation_id,
        "semantic_sha256":"5".repeat(64), "exact_request_sha256":"3".repeat(64),
        "state":"Committed", "receipt_utf8":receipt,
        "original_target":target, "original_destination":target.destination_id(),
        "current_state_readback_available":true,
        "current_state":{"target":target, "revision":1, "state":state,
            "state_sha256":state_sha256.as_str(), "receipt_pending":false}
    });
    let callback = json!({
        "thread_id":reference.thread_id,
        "app_server_session_id":reference.app_server_session_id,
        "turn_id":reference.turn_id, "call_id":"d".repeat(128), "tool":REPLACE_TOOL
    });
    let mut value = fenced_response(
        callback.clone(),
        serde_json::to_value(&reference).expect("original reference JSON"),
        original,
    );
    value["human_input"] = json!({
        "authbus_client_id":"fixture-client", "principal_id":"fixture-principal",
        "session_id":"fixture-session", "permission_revision":1, "expires_at_ms":42
    });
    value["callback"] = callback;
    let response = bounded_model_response(&value, response_succeeded(REPLACE_TOOL, &value))
        .expect("reviewed bounded Desktop response");
    assert!(!response.success);
    let [DynamicToolCallOutputContentItem::InputText { text }] = response.content_items.as_slice()
    else {
        panic!("exactly one model-visible text item");
    };
    // The repository's approximate token estimator rounds UTF-8 bytes / 4 up.
    // This fixture intentionally exercises the >1k-token manual-review range.
    assert!(text.len() > 4_000);
    assert!(text.len() <= MAX_MODEL_VISIBLE_RESPONSE_BYTES);
    let rendered: Value = serde_json::from_str(text).expect("rendered response JSON");
    assert_eq!(rendered, value);
    assert_eq!(rendered["requested_effect_performed"], false);
    assert_eq!(rendered["original_operation"]["receipt_utf8"], receipt);
    assert_eq!(
        rendered["original_operation"]["provenance"],
        rendered["original_reference"]
    );
    assert!(rendered.get("receipt_utf8").is_none());
}

#[test]
fn model_response_cap_counts_complete_serialized_utf8_and_escaping() {
    let mut value = json!({"status":"fenced", "receipt_utf8":"\"\\\nλ".repeat(200)});
    let initial_bytes = serde_json::to_string(&value)
        .expect("escaped fixture JSON")
        .len();
    let padded = format!(
        "{}{}",
        value["receipt_utf8"].as_str().expect("fixture receipt"),
        "x".repeat(MAX_MODEL_VISIBLE_RESPONSE_BYTES - initial_bytes)
    );
    value["receipt_utf8"] = json!(padded);
    let accepted = bounded_model_response(&value, false).expect("exact output byte cap");
    let [DynamicToolCallOutputContentItem::InputText { text }] = accepted.content_items.as_slice()
    else {
        panic!("exactly one model-visible text item");
    };
    assert_eq!(text.len(), MAX_MODEL_VISIBLE_RESPONSE_BYTES);
    assert!(!accepted.success);
    let oversized = format!(
        "{}x",
        value["receipt_utf8"].as_str().expect("fixture receipt")
    );
    value["receipt_utf8"] = json!(oversized);
    let error = bounded_model_response(&value, false).expect_err("one byte over the output cap");
    assert!(
        error
            .to_string()
            .contains("original Desktop result exceeds bounded Core output")
    );
}
