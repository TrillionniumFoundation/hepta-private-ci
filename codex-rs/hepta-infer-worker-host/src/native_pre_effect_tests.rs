use super::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use pretty_assertions::assert_eq;

fn owner(directory: &std::path::Path) -> AgentdClient {
    AgentdClient::new(
        directory.join("not-an-owner.sock"),
        AgentId::parse("00000000-0000-4000-8000-000000000001").unwrap(),
        /*spawn_generation*/ 1,
    )
    .unwrap()
}

fn request(id: &str) -> NativeRequest {
    NativeRequest {
        request_id: id.to_string(),
        principal_id: "00000000-0000-4000-8000-000000000001".to_string(),
        worker_generation: 1,
        model: "model".to_string(),
        payload_digest: "1".repeat(/*n*/ 64),
    }
}

fn binding() -> NativeOwnerBinding {
    NativeOwnerBinding {
        run_id: "owner.run".to_string(),
        generation: 2,
        expected_revision: 2,
        request_digest: "c".repeat(/*n*/ 64),
        context_digest: "7".repeat(/*n*/ 64),
        compilation_receipt_digest: "8".repeat(/*n*/ 64),
    }
}

fn dispatch() -> NativeDispatch {
    NativeDispatch {
        thread_id: "thread".to_string(),
        model_provider: "provider".to_string(),
        context_digest: "b".repeat(/*n*/ 64),
        owner_context_digest: None,
        codex_payload_digest: Some("e".repeat(/*n*/ 64)),
        codex_request_digest: Some(binding().request_digest),
        app_server_version: Some("1.2.3".to_string()),
        protocol_id: Some("codex.app-server.v2".to_string()),
        codex_source_admission_digest: Some(request("one").payload_digest),
        codex_home_digest: Some("1".repeat(/*n*/ 64)),
        codex_connection_id: Some(7),
        codex_session_id: Some("session".to_string()),
        codex_deadline_ms: Some(10_000),
        codex_authority_epoch: Some(9),
        codex_revocation_revision: Some(3),
        codex_revocation_head_sha256: Some("3".repeat(/*n*/ 64)),
        codex_authority_witness_sha256: Some("2".repeat(/*n*/ 64)),
    }
}

#[tokio::test]
async fn possible_enter_cannot_be_reinterpreted_as_a_local_abort() {
    let directory = tempfile::tempdir().unwrap();
    let journal = directory.path().join("native.journal");
    let mut durable = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    durable
        .reserve_native(request("one"), /*maximum_in_flight*/ 1)
        .unwrap();
    durable.bind_native_owner("one", binding()).unwrap();
    let (dispatched, proof) = durable
        .dispatch_native_with_pre_effect_abort("one", dispatch())
        .unwrap();
    drop(proof);
    // Release the exclusive writer before pathname reads on Windows. Reopen
    // replays the same durable dispatch and must preserve the complete record.
    drop(durable);
    let before = std::fs::read(&journal).unwrap();
    let mut durable = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(durable.native_record("one"), Some(&dispatched));
    for reason in [
        "Enter reply lost",
        "duplicate Enter acknowledgement",
        "FinalUse denied",
    ] {
        {
            let mut control = NativeRunControl::Direct(&mut durable);
            assert!(
                abort(
                    &mut control,
                    "one",
                    &owner(directory.path()),
                    /*proof*/ None,
                    reason.to_string(),
                )
                .await
                .is_err()
            );
            assert_eq!(
                control.native_record("one").await.unwrap(),
                Some(dispatched.clone())
            );
        }
        drop(durable);
        assert_eq!(std::fs::read(&journal).unwrap(), before);
        durable = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
        assert_eq!(durable.native_record("one"), Some(&dispatched));
    }
    let mut control = NativeRunControl::Direct(&mut durable);
    assert!(
        control
            .reserve_native(request("two"), /*maximum_in_flight*/ 1)
            .await
            .is_err()
    );
}

#[tokio::test]
async fn unavailable_owner_keeps_the_durable_abort_outbox_and_unknown_capacity() {
    let directory = tempfile::tempdir().unwrap();
    let journal = directory.path().join("native.journal");
    let mut durable = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    durable
        .reserve_native(request("one"), /*maximum_in_flight*/ 1)
        .unwrap();
    let owner = owner(directory.path());
    let pending = {
        let mut control = NativeRunControl::Direct(&mut durable);
        assert!(
            stop_before_dispatch(&mut control, "one", &owner, binding(), "preflight denied",)
                .await
                .is_err()
        );
        control.native_record("one").await.unwrap().unwrap()
    };
    assert_eq!(pending.state, NativeReservationState::AbortPendingOwner);
    assert!(pending.observation.is_none());
    assert!(
        pending
            .owner_abort
            .as_ref()
            .unwrap()
            .acknowledged_revision
            .is_none()
    );
    drop(durable);
    let before = std::fs::read(&journal).unwrap();
    let mut durable = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(durable.native_record("one"), Some(&pending));
    {
        let mut control = NativeRunControl::Direct(&mut durable);
        assert!(reconcile_abort(&mut control, "one", &owner).await.is_err());
        assert_eq!(
            control.native_record("one").await.unwrap(),
            Some(pending.clone())
        );
    }
    drop(durable);
    assert_eq!(std::fs::read(&journal).unwrap(), before);
    let mut durable = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(durable.native_record("one"), Some(&pending));
    let mut control = NativeRunControl::Direct(&mut durable);
    assert!(
        control
            .reserve_native(request("two"), /*maximum_in_flight*/ 1)
            .await
            .is_err()
    );
}

#[test]
fn owner_binding_translation_is_exact_and_denial_reason_is_byte_bounded() {
    let native = codex_hepta_infer_core::durable_control::native::NativeOwnerBinding {
        run_id: "run.1".to_string(),
        generation: 7,
        expected_revision: 4,
        request_digest: "1".repeat(/*n*/ 64),
        context_digest: "2".repeat(/*n*/ 64),
        compilation_receipt_digest: "3".repeat(/*n*/ 64),
    };
    assert_eq!(
        serde_json::to_value(&native).unwrap(),
        serde_json::to_value(wire_binding(&native)).unwrap()
    );
    let bounded = bounded_reason(&"超时".repeat(/*n*/ 400));
    assert!(bounded.len() <= 512);
    assert!(std::str::from_utf8(bounded.as_bytes()).is_ok());
    assert_eq!(bounded_reason("\0"), "pre-effect stop");
}
