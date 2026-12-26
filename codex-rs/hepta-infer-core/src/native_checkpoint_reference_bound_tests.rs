//! The current verified authority path remains valid under reference replay.
use super::*;
use pretty_assertions::assert_eq;
use std::path::Path;

fn assert_exact_reference_roundtrip(mut control: DurableInferenceControl, journal: &Path) {
    let records = control.native.records.clone();
    let ndu = control.native.ndu_final_use.clone();
    let maximum = control.native.maximum_in_flight;
    let in_flight = control.native.in_flight_count;
    let headroom = control.native.pending_headroom_bytes;
    let receipt = control.compact_native_journal().unwrap();
    let wal = read_native_private_handle(&mut control.file, MAX_CHECKPOINT_BYTES).unwrap();
    drop(control);
    let mut reopened = DurableInferenceControl::open(journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native.records, records);
    assert_eq!(reopened.native.ndu_final_use, ndu);
    assert_eq!(reopened.native.maximum_in_flight, maximum);
    assert_eq!(reopened.native.in_flight_count, in_flight);
    assert_eq!(reopened.native.pending_headroom_bytes, headroom);
    assert_eq!(reopened.native.checkpoint_generation, receipt.generation);
    assert_eq!(
        read_native_private_handle(&mut reopened.file, MAX_CHECKPOINT_BYTES).unwrap(),
        wal
    );
}

#[test]
fn modern_reference_roundtrips_bound_protected_terminal_and_correlation() {
    let paths = TestPaths::new("reference-protected-terminal");
    let fixture = authority_fixture("request-1");
    let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
    let settled = control
        .settle_native_authorized(
            "request-1",
            &fixture.plan,
            NOW,
            terminal_output("thread-1", "turn-1", "protected original output"),
            /*protected_output*/ None,
        )
        .unwrap();
    assert_eq!(settled.state, NativeReservationState::Released);
    assert!(settled.execution_binding.is_some());
    assert!(settled.protected_output.is_some());
    assert_eq!(
        settled
            .observation
            .as_ref()
            .unwrap()
            .codex_terminal_correlation_digest,
        Some("d".repeat(/*n*/ 64))
    );
    assert_exact_reference_roundtrip(control, &paths.journal);
}

#[test]
fn modern_reference_roundtrips_bound_signed_reconciliation() {
    let paths = TestPaths::new("reference-signed-reconciliation");
    let fixture = authority_fixture("request-1");
    let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
    let mut observed = indeterminate_output("thread-1", "turn-1");
    observed.output = "protected partial output before signed resolution".into();
    let held = control
        .settle_native_authorized(
            "request-1",
            &fixture.plan,
            NOW,
            observed,
            /*protected_output*/ None,
        )
        .unwrap();
    assert!(held.protected_output.is_some());
    let dispatch_digest = native_dispatch_digest(
        control
            .native_record("request-1")
            .unwrap()
            .dispatch
            .as_ref()
            .unwrap(),
    )
    .unwrap();
    let receipt = ReconciliationReceipt {
        schema_version: 1,
        issuer_id: "provider-reconciler".to_string(),
        authority_epoch: 3,
        request_id: "request-1".to_string(),
        principal_id: "principal-1".to_string(),
        execution_binding_digest: fixture.plan.execution_binding_digest().to_string(),
        dispatch_digest,
        thread_id: "thread-1".to_string(),
        turn_id: "turn-1".to_string(),
        provider_id: "provider-1".to_string(),
        model_digest: fixture.plan.manifest().model_digest.clone(),
        terminal_sequence: 9,
        terminal_status: ReconciledTerminalStatus::Completed,
        output_digest: Some("b".repeat(/*n*/ 64)),
        encrypted_output_reference: None,
        observed_output_tokens: Some(17),
        usage_microunits: Some(23),
        issued_at_unix_ms: NOW - 1,
        expires_at_unix_ms: NOW + 100,
    };
    let signed = SignedReconciliationReceipt {
        signature: signature(
            "reconciliation-key",
            "provider-reconciler",
            &fixture.reconciliation_key,
            &receipt.signing_bytes().unwrap(),
        ),
        receipt,
    };
    let verified =
        verify_reconciliation_receipt(NOW, &fixture.trust, &fixture.plan, &signed).unwrap();
    let settled = control
        .reconcile_native("request-1", &fixture.plan, NOW, &verified)
        .unwrap();
    assert_eq!(settled.state, NativeReservationState::Released);
    assert_eq!(settled.reconciliation.unwrap().terminal_sequence, 9);
    assert_exact_reference_roundtrip(control, &paths.journal);
}

#[test]
fn modern_reference_roundtrips_bound_dual_controlled_retirement() {
    let paths = TestPaths::new("reference-dual-retirement");
    let fixture = authority_fixture("request-1");
    let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    start_bound(&mut control, &fixture, "request-1", "thread-1", "turn-1");
    let held = control
        .settle_native_authorized(
            "request-1",
            &fixture.plan,
            NOW,
            indeterminate_output("thread-1", "turn-1"),
            /*protected_output*/ None,
        )
        .unwrap();
    let dispatch_digest = native_dispatch_digest(held.dispatch.as_ref().unwrap()).unwrap();
    let retirement = IndeterminateRetirement {
        schema_version: 1,
        authority_epoch: 3,
        request_id: "request-1".to_string(),
        principal_id: "principal-1".to_string(),
        execution_binding_digest: fixture.plan.execution_binding_digest().to_string(),
        dispatch_digest,
        record_revision: held.revision,
        reason_code: "provider_unrecoverable".to_string(),
        reason: "provider has no independently recoverable terminal record".to_string(),
        issued_at_unix_ms: NOW - 1,
        expires_at_unix_ms: NOW + 100,
    };
    let message = retirement.signing_bytes().unwrap();
    let signed = SignedIndeterminateRetirement {
        retirement,
        approvals: vec![
            signature(
                "operator-key-a",
                "operator-a",
                &fixture.operator_a,
                &message,
            ),
            signature(
                "operator-key-b",
                "operator-b",
                &fixture.operator_b,
                &message,
            ),
        ],
    };
    let verified =
        verify_indeterminate_retirement(NOW, &fixture.trust, &fixture.plan, &signed).unwrap();
    let retired = control
        .retire_native_indeterminate("request-1", &fixture.plan, NOW, &verified)
        .unwrap();
    assert_eq!(retired.state, NativeReservationState::Released);
    assert_eq!(
        retired.retirement.unwrap().operator_ids,
        ["operator-a".to_string(), "operator-b".to_string()]
    );
    assert_exact_reference_roundtrip(control, &paths.journal);
}
