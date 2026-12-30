#![allow(clippy::expect_used, reason = "fixed cap witness counterexamples")]

use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;

fn retained() -> Value {
    json!({"terminal":"incomplete", "terminal_consistent":true, "reason":"max_output_tokens",
        "usage_status":"observed", "usage":{"input_tokens":7,"output_tokens":32,"total_tokens":39},
        "reservation_settlement":"retained_indeterminate",
        "retained_reservation":{"provider_input_tokens":8192,"output_tokens":32,"provider_calls":1},
        "echoed_max_output_tokens":32})
}

#[test]
fn only_original_incomplete_with_actual_usage_and_settled_owner_witness_qualifies() {
    let valid = retained();
    let result = decide(
        Some(&valid),
        /*input_reservation*/ 8192,
        /*requested_cap*/ 32,
        /*transport_invoked*/ true,
        /*original_terminal_acks*/ true,
        /*expected_incomplete_failure*/ true,
        /*unexpected_tool*/ false,
    );
    assert!(result.qualified);
    assert_eq!(result.status, "cap_witness_observed_for_this_exact_request");
    assert!(
        !decide(
            Some(&valid),
            /*input_reservation*/ 8192,
            /*requested_cap*/ 32,
            /*transport_invoked*/ false,
            /*original_terminal_acks*/ true,
            /*expected_incomplete_failure*/ true,
            /*unexpected_tool*/ false
        )
        .qualified
    );
    assert!(
        !decide(
            Some(&valid),
            /*input_reservation*/ 8192,
            /*requested_cap*/ 32,
            /*transport_invoked*/ true,
            /*original_terminal_acks*/ false,
            /*expected_incomplete_failure*/ true,
            /*unexpected_tool*/ false
        )
        .qualified
    );
    assert!(
        !decide(
            Some(&valid),
            /*input_reservation*/ 8192,
            /*requested_cap*/ 32,
            /*transport_invoked*/ true,
            /*original_terminal_acks*/ true,
            /*expected_incomplete_failure*/ false,
            /*unexpected_tool*/ false
        )
        .qualified
    );
    assert!(
        !decide(
            Some(&valid),
            /*input_reservation*/ 8192,
            /*requested_cap*/ 32,
            /*transport_invoked*/ true,
            /*original_terminal_acks*/ true,
            /*expected_incomplete_failure*/ true,
            /*unexpected_tool*/ true
        )
        .qualified
    );
}

#[test]
fn ordinary_completion_missing_usage_refusal_and_exceeded_cap_never_become_support() {
    assert!(
        !decide(
            /*retained*/ None, /*input_reservation*/ 8192, /*requested_cap*/ 32,
            /*transport_invoked*/ true, /*original_terminal_acks*/ true,
            /*expected_incomplete_failure*/ false, /*unexpected_tool*/ false
        )
        .qualified
    );
    let ordinary = json!({"usage":{"input_tokens":7,"output_tokens":2,"total_tokens":9}});
    assert_eq!(
        decide(
            Some(&ordinary),
            /*input_reservation*/ 8192,
            /*requested_cap*/ 32,
            /*transport_invoked*/ true,
            /*original_terminal_acks*/ true,
            /*expected_incomplete_failure*/ false,
            /*unexpected_tool*/ false
        )
        .status,
        "inconclusive_completed_response"
    );
    for (path, changed) in [
        ("/reason", json!("content_filter")),
        ("/terminal_consistent", json!(false)),
        ("/usage_status", json!("missing")),
        ("/usage/output_tokens", json!(33)),
        ("/retained_reservation/output_tokens", json!(64)),
        ("/echoed_max_output_tokens", json!(64)),
        ("/reservation_settlement", json!("released")),
    ] {
        let mut invalid = retained();
        *invalid.pointer_mut(path).expect("fixture field") = changed;
        assert!(
            !decide(
                Some(&invalid),
                /*input_reservation*/ 8192,
                /*requested_cap*/ 32,
                /*transport_invoked*/ true,
                /*original_terminal_acks*/ true,
                /*expected_incomplete_failure*/ true,
                /*unexpected_tool*/ false
            )
            .qualified,
            "counterexample: {path}"
        );
    }
}
