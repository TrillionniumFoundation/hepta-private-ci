use super::*;

use pretty_assertions::assert_eq;

fn ordinary_pair(
    turn: &str,
    attempt: &str,
) -> (
    PromptRuntimeAttachmentV1,
    PromptRuntimeDispatchRecordV1,
    PromptRuntimeTerminalRecordV1,
) {
    let attachment = PromptRuntimeAttachmentV1::new(
        StableId::new("compilation:settlement").expect("valid compilation"),
        Digest32::of_bytes(b"settlement attachment"),
        Digest32::of_bytes(b"settlement payload"),
        "ordinary-model-fixture",
        /*deadline_ms*/ 10_000,
        vec![
            PromptRuntimeDeveloperFragmentV1::new("Preserve exact evidence.")
                .expect("ordinary fragment"),
        ],
    )
    .expect("ordinary attachment");
    let request_digest = Digest32::of_bytes(attempt.as_bytes());
    let dispatch = PromptRuntimeDispatchRecordV1 {
        compilation_id: attachment.compilation_id.clone(),
        context_attachment_digest: attachment.context_attachment_digest,
        context_payload_digest: attachment.context_payload_digest,
        source_binding_digest: attachment.source_binding_digest,
        thread_id: "thread:settlement".to_owned(),
        turn_id: turn.to_owned(),
        attempt_id: attempt.to_owned(),
        request_binding_id: format!("binding:{attempt}"),
        provider_request_digest: request_digest,
        dispatched_unix_ms: 5,
    };
    let terminal = PromptRuntimeTerminalRecordV1 {
        compilation_id: dispatch.compilation_id.clone(),
        context_attachment_digest: dispatch.context_attachment_digest,
        context_payload_digest: dispatch.context_payload_digest,
        source_binding_digest: dispatch.source_binding_digest,
        thread_id: dispatch.thread_id.clone(),
        turn_id: dispatch.turn_id.clone(),
        attempt_id: dispatch.attempt_id.clone(),
        request_binding_id: dispatch.request_binding_id.clone(),
        provider_request_digest: request_digest,
        outcome: PromptRuntimeTerminalOutcomeV1::Delivered,
        end_turn: Some(true),
        terminal_reason_code: None,
        delivery_observation: Some(PromptDeliveryObservationV1 {
            compilation_id: dispatch.compilation_id.clone(),
            provider_request_digest: request_digest,
            delivered: true,
            rejected_reason: None,
            observed_token_positions: None,
            truncation_observed: false,
        }),
        completed_output: None,
        observed_unix_ms: 10,
    };
    (attachment, dispatch, terminal)
}

fn completed_history(count: usize) -> PromptRuntimeState {
    let mut state = PromptRuntimeState::default();
    for index in 0..count {
        let turn = if index < 2 {
            "turn:first".to_owned()
        } else {
            format!("turn:{index}")
        };
        let (_, dispatch, mut terminal) = ordinary_pair(&turn, &format!("attempt:{index}"));
        if index == 0 {
            terminal.end_turn = Some(false);
        }
        state.dispatch_order.push_back(dispatch.attempt_id.clone());
        state.terminal_order.push_back(terminal.attempt_id.clone());
        state
            .dispatch_records
            .insert(dispatch.attempt_id.clone(), dispatch);
        state
            .terminal_records
            .insert(terminal.attempt_id.clone(), terminal);
    }
    validate_state(&state).expect("all ordinary turns completed");
    state
}

#[test]
fn completed_turn_window_keeps_recent_receipts_and_recovers_compacted_identity() {
    let temporary = tempfile::tempdir().expect("ordinary private fixture");
    let root = temporary.path().join("prompt-runtime");
    let history = completed_history(MAX_DISPATCH_RECORDS - 1);
    let recent = history
        .terminal_records
        .get(&format!("attempt:{}", MAX_DISPATCH_RECORDS - 2))
        .expect("recent terminal")
        .clone();
    let (pending_attachment, pending_dispatch, pending_terminal) =
        ordinary_pair("turn:pending", "attempt:pending");
    let (attachment, dispatch, terminal) = ordinary_pair("turn:next", "attempt:next");
    {
        let owner = AgentdPromptRuntimeOwner::open_state_dir(&root).expect("open owner");
        owner
            .commit_state(|state| {
                *state = history;
                Ok(())
            })
            .expect("persist complete ordinary history");
        owner.record(recent.clone()).expect("exact recent retry");
        owner
            .commit_state(|state| {
                state
                    .staged
                    .insert(dispatch_key(&pending_dispatch), pending_attachment);
                Ok(())
            })
            .expect("ordinary in-flight turn");
        owner
            .record_dispatch(pending_dispatch.clone())
            .expect("retain ordinary in-flight dispatch");
        owner
            .commit_state(|state| {
                state.staged.insert(dispatch_key(&dispatch), attachment);
                Ok(())
            })
            .expect("ordinary next turn");
        owner
            .record_dispatch(dispatch.clone())
            .expect("next dispatch makes room from the complete first turn");
        owner.record(terminal.clone()).expect("next final terminal");
        assert_eq!(
            owner
                .dispatch_record(&dispatch.attempt_id)
                .expect("new dispatch"),
            Some(dispatch.clone())
        );
        assert_eq!(
            owner
                .terminal_record(&recent.attempt_id)
                .expect("recent terminal"),
            Some(recent.clone())
        );
        let state = owner.state.lock().expect("read ordinary state");
        // Both attempts of the first completed turn leave together.
        assert_eq!(state.dispatch_records.len(), MAX_DISPATCH_RECORDS - 1);
        assert_eq!(state.terminal_records.len(), MAX_TERMINAL_RECORDS - 2);
    }

    let reopened = AgentdPromptRuntimeOwner::open_state_dir(&root).expect("normal reopen");
    for attempt in ["attempt:0", "attempt:1"] {
        // This is the explicit result of successful normal compaction, not a
        // missing receipt or a refusal fixture sent to a real provider.
        assert!(matches!(
            reopened.dispatch_record(attempt),
            Err(AgentdPromptRuntimeError::HistoryCompacted)
        ));
        assert!(matches!(
            reopened.terminal_record(attempt),
            Err(AgentdPromptRuntimeError::HistoryCompacted)
        ));
    }
    assert_eq!(
        reopened
            .dispatch_record(&dispatch.attempt_id)
            .expect("new dispatch after reopen"),
        Some(dispatch)
    );
    assert_eq!(
        reopened
            .terminal_record(&terminal.attempt_id)
            .expect("new terminal after reopen"),
        Some(terminal.clone())
    );
    assert_eq!(
        reopened
            .terminal_record(&recent.attempt_id)
            .expect("recent terminal after reopen"),
        Some(recent)
    );
    reopened
        .record(terminal)
        .expect("normal exact terminal retry");
    assert_eq!(
        reopened
            .dispatch_record(&pending_dispatch.attempt_id)
            .expect("in-flight dispatch survives the window and reopen"),
        Some(pending_dispatch.clone())
    );
    assert_eq!(
        reopened
            .terminal_record(&pending_dispatch.attempt_id)
            .expect("ordinary in-flight terminal remains unobserved"),
        None
    );
    reopened
        .record(pending_terminal)
        .expect("normally complete the retained in-flight dispatch");
}

#[test]
fn schema_one_receipts_migrate_without_retiring_history() {
    let state = completed_history(/*count*/ 8);
    let mut old = serde_json::to_value(stored_state(&state)).expect("ordinary snapshot");
    let fields = old.as_object_mut().expect("snapshot object");
    fields.insert("schema".to_owned(), serde_json::json!(1));
    fields.remove("compacted");

    let stored = serde_json::from_value(old).expect("original schema one shape");
    let restored = restore_state(stored).expect("lossless original-state migration");
    assert_eq!(restored, state);
    let new = stored_state(&restored);
    assert_eq!(new.schema, PROMPT_RUNTIME_SCHEMA);
    assert_eq!(
        restore_state(new).expect("current schema round trip"),
        state
    );
}

#[test]
fn both_legacy_schema_two_shapes_preserve_their_distinct_history() {
    for (schema, flags) in [
        (1, (false, false, false, false)),
        (2, (true, false, false, false)),
        (3, (true, false, false, false)),
        (4, (false, true, false, false)),
        (5, (true, true, false, false)),
        (6, (true, false, true, false)),
        (7, (true, true, true, false)),
        (8, (true, true, true, true)),
    ] {
        let old = serde_json::json!({
            "schema": schema, "staged": [], "dispatches": [], "terminals": []
        });
        let restored = restore_state(serde_json::from_value(old).expect("main legacy shape"))
            .expect("main legacy schema");
        assert_eq!(
            (
                restored.canonical_schema,
                restored.completed_output_schema,
                restored.policy_ack_schema,
                restored.learning_intent_schema,
            ),
            flags,
        );
        assert!(!restored.compaction_schema);
        let next = stored_state(&restored);
        assert_eq!(next.schema, if schema == 2 { 3 } else { schema });
        assert!(next.compacted.is_none());
        assert_eq!(restore_state(next).expect("main round trip"), restored);
    }

    let mut original = completed_history(4);
    settlement::compact_oldest_complete_turn(&mut original).expect("complete ordinary turn");
    let mut old = serde_json::to_value(stored_state(&original)).expect("source history");
    old["schema"] = serde_json::json!(2);
    let restored = restore_state(serde_json::from_value(old).expect("source schema two"))
        .expect("source compacted history");
    assert_eq!(restored, original);
    assert!(restored.compacted.contains_attempt("attempt:0"));
    assert!(restored.compacted.contains_attempt("attempt:1"));
    assert!(!restored.canonical_schema);
    let next = stored_state(&restored);
    assert_eq!(next.schema, 9);
    assert!(next.compacted.is_some());
    assert_eq!(restore_state(next).expect("combined round trip"), original);
}

#[test]
fn combined_formats_require_compacted_history_and_reject_cross_format_payloads() {
    for (schema, compacted) in [
        (0, false),
        (1, true),
        (3, true),
        (4, true),
        (5, true),
        (6, true),
        (7, true),
        (8, true),
        (9, false),
        (10, false),
        (11, false),
        (12, false),
        (13, false),
        (14, false),
        (15, false),
        (16, false),
        (17, true),
    ] {
        let mut value = serde_json::json!({
            "schema": schema, "staged": [], "dispatches": [], "terminals": []
        });
        if compacted {
            value["compacted"] = serde_json::json!([]);
        }
        let stored = serde_json::from_value(value).expect("bounded format fixture");
        assert!(matches!(
            restore_state(stored),
            Err(AgentdPromptRuntimeError::CorruptState)
        ));
    }

    let mut history = completed_history(4);
    history.completed_output_schema = true;
    history
        .terminal_records
        .get_mut("attempt:1")
        .expect("terminal")
        .completed_output = Some(PromptRuntimeCompletedOutputV1 {
        response_id_digest: Digest32::of_bytes(b"actual-response-id"),
        response_items_digest: Digest32::of_bytes(b"actual-response-items"),
        token_usage_digest: Digest32::of_bytes(b"actual-token-usage"),
    });
    validate_state(&history).expect("valid physical output history");
    let mut mixed = serde_json::to_value(stored_state(&history)).expect("physical evidence");
    mixed["schema"] = serde_json::json!(2);
    mixed["compacted"] = serde_json::json!([]);
    assert!(matches!(
        restore_state(serde_json::from_value(mixed).expect("mixed legacy payload")),
        Err(AgentdPromptRuntimeError::CorruptState)
    ));
}

#[test]
fn ordinary_compaction_keeps_complete_physical_output_and_its_original_turn() {
    let mut history = completed_history(4);
    history.completed_output_schema = true;
    history
        .terminal_records
        .get_mut("attempt:1")
        .expect("terminal")
        .completed_output = Some(PromptRuntimeCompletedOutputV1 {
        response_id_digest: Digest32::of_bytes(b"physical-response-id"),
        response_items_digest: Digest32::of_bytes(b"physical-response-items"),
        token_usage_digest: Digest32::of_bytes(b"physical-token-usage"),
    });
    validate_state(&history).expect("original physical output history");
    let original = history.terminal_records["attempt:1"].clone();
    settlement::compact_oldest_complete_turn(&mut history)
        .expect("next complete ordinary turn can be compacted");
    assert_eq!(history.terminal_records["attempt:1"], original);
    assert!(history.dispatch_records.contains_key("attempt:0"));
    assert!(history.dispatch_records.contains_key("attempt:1"));
    assert!(history.compacted.contains_attempt("attempt:2"));
    assert!(!history.compacted.contains_attempt("attempt:0"));
    assert!(!history.compacted.contains_attempt("attempt:1"));
    validate_state(&history).expect("retained original links");
    let stored = stored_state(&history);
    assert_eq!(stored.schema, 12);
    assert_eq!(
        restore_state(stored).expect("physical output and compacted history"),
        history
    );
}
