use super::super::test_support::request;
use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

#[test]
fn exact_original_utf8_and_whitespace_survive_structural_projection() {
    let original = request();
    let padded = format!(" {} ", original.original);
    let projected =
        ObjectiveSenderRequest::from_original(padded.clone(), original.origin.clone()).unwrap();
    assert_eq!(projected.exact_original(), padded.as_bytes());
    assert_eq!(
        projected.identity.signed_body_sha256,
        original.identity.signed_body_sha256
    );
    assert_ne!(
        projected.identity.original_sha256,
        original.identity.original_sha256
    );
    assert!(projected.original.contains("你好"));
}

#[test]
fn duplicate_unknown_truncated_or_out_of_profile_originals_are_rejected() {
    let original = request();
    let mut value: serde_json::Value = serde_json::from_str(&original.original).unwrap();
    value["body"]["unknown_authority"] = serde_json::json!(true);
    for raw in [
        serde_json::to_string(&value).unwrap(),
        original.original.replacen('{', "{\"key_epoch\":3,", 1),
        original.original[..original.original.len() - 1].to_string(),
        format!("{}\n", original.original),
        " ".repeat(MAX_ORIGINAL_BYTES + 1),
    ] {
        assert!(ObjectiveSenderRequest::from_original(raw, original.origin.clone()).is_err());
    }
    let mut wrong_origin = original.origin.clone();
    wrong_origin.spawn_generation += 1;
    assert!(matches!(
        ObjectiveSenderRequest::from_original(original.original, wrong_origin),
        Err(ObjectiveSenderInputError::Identity)
    ));
}

#[test]
fn every_signed_body_field_changes_the_retained_binding() {
    let original = request();
    let initial: serde_json::Value = serde_json::from_str(&original.original).unwrap();
    for key in [
        "run_id",
        "source_envelope_json",
        "runtime_body_digest",
        "preference_state_digest",
        "model_tuple_digest",
        "prompt_registry_digest",
        "artifact_set_digest",
    ] {
        let mut changed = initial.clone();
        changed["body"][key] = serde_json::json!(if key.ends_with("digest") {
            "66".repeat(32)
        } else {
            "changed-original".to_string()
        });
        let changed = ObjectiveSenderRequest::from_original(
            serde_json::to_string(&changed).unwrap(),
            original.origin.clone(),
        )
        .unwrap();
        assert_ne!(
            changed.identity.signed_body_sha256,
            original.identity.signed_body_sha256
        );
        assert_ne!(
            changed.identity.original_sha256,
            original.identity.original_sha256
        );
    }
    for key in ["objective_revision", "authority_epoch"] {
        let mut changed = initial.clone();
        changed["body"][key] = serde_json::json!(999);
        let changed = ObjectiveSenderRequest::from_original(
            serde_json::to_string(&changed).unwrap(),
            original.origin.clone(),
        )
        .unwrap();
        assert_ne!(
            changed.identity.signed_body_sha256,
            original.identity.signed_body_sha256
        );
    }
}

#[test]
fn observations_are_bounded_exact_data_without_an_inferred_anchor() {
    let raw = " {\"status\":\"unknown\",\"original\":\"你好\"} ";
    let observed = ObjectiveSenderObservation::from_original(
        ObjectiveSenderObservationKind::History,
        raw.to_string(),
    )
    .unwrap();
    assert_eq!(observed.exact_original(), raw.as_bytes());
    assert!(
        ObjectiveSenderObservation::from_original(
            ObjectiveSenderObservationKind::History,
            "x".to_string()
        )
        .is_err()
    );
    assert!(
        ObjectiveSenderObservation::from_original(
            ObjectiveSenderObservationKind::History,
            " ".repeat(MAX_OBSERVATION_BYTES + 1)
        )
        .is_err()
    );
}

fn current_credit_ingress() -> (Envelope, ObjectiveSenderOrigin) {
    use codex_hepta_agent_protocol::frozen_credit::FrozenCreditBatchV1;
    use codex_hepta_agent_protocol::frozen_credit::FrozenCreditRow;
    use codex_hepta_agent_protocol::frozen_credit::FrozenCreditSplit;

    let original = request();
    let mut envelope: Envelope = serde_json::from_str(&original.original).unwrap();
    envelope.body.frozen_credit_v1 = Some(FrozenCreditBatchV1 {
        cutoff_sequence: 3,
        global_training_count: 1,
        rows: vec![FrozenCreditRow {
            action_id: "retained-credit-action".to_string(),
            source_receipt_digest: "66".repeat(/*n*/ 32),
            feedback_receipt_digest: "77".repeat(/*n*/ 32),
            action_sequence: 1,
            feedback_sequence: 2,
            split: FrozenCreditSplit::Training,
            signed_drive_q24: [-1_048_576, 2_097_152],
            probability_q24: [4_194_304, 4_194_304],
            observed_group: 2,
        }],
    });
    (envelope, original.origin)
}

#[test]
fn current_typed_frozen_credit_preserves_raw_bytes_and_canonical_body_binding() {
    let legacy = request();
    let typed_legacy: Envelope = serde_json::from_str(&legacy.original).unwrap();
    assert!(typed_legacy.body.frozen_credit_v1.is_none());
    // The original ten-field canonical body remains byte-compatible when absent.
    assert_eq!(
        legacy.identity.signed_body_sha256.as_str(),
        "01f0aaf7c66750d87010117325bdcca643ffba4f462b6ae83afdb9059dc8a25e"
    );

    let (envelope, origin) = current_credit_ingress();
    let canonical_body = serde_json::to_vec(&envelope.body).unwrap();
    let original = format!(" {} ", serde_json::to_string(&envelope).unwrap());
    let retained = ObjectiveSenderRequest::from_original(original.clone(), origin).unwrap();
    assert_eq!(retained.exact_original(), original.as_bytes());
    assert_eq!(
        retained.identity.signed_body_sha256,
        Sha256Digest::for_bytes(&canonical_body)
    );
    assert_ne!(
        retained.identity.signed_body_sha256,
        legacy.identity.signed_body_sha256
    );
    let reread: Envelope = serde_json::from_slice(retained.exact_original()).unwrap();
    assert_eq!(reread, envelope);
    assert_eq!(reread.signature_hex, "ab".repeat(/*n*/ 64));
}

#[test]
fn frozen_credit_fields_remain_bound_and_nested_profile_violations_are_rejected() {
    let (envelope, origin) = current_credit_ingress();
    let raw = serde_json::to_string(&envelope).unwrap();
    let initial: serde_json::Value = serde_json::from_str(&raw).unwrap();
    let retained = ObjectiveSenderRequest::from_original(raw.clone(), origin.clone()).unwrap();
    let changes = [
        (
            "/body/frozen_credit_v1/cutoff_sequence",
            serde_json::json!(4),
        ),
        (
            "/body/frozen_credit_v1/global_training_count",
            serde_json::json!(2),
        ),
        (
            "/body/frozen_credit_v1/rows/0/action_id",
            serde_json::json!("other-action"),
        ),
        (
            "/body/frozen_credit_v1/rows/0/source_receipt_digest",
            serde_json::json!("88".repeat(/*n*/ 32)),
        ),
        (
            "/body/frozen_credit_v1/rows/0/feedback_receipt_digest",
            serde_json::json!("99".repeat(/*n*/ 32)),
        ),
        (
            "/body/frozen_credit_v1/rows/0/action_sequence",
            serde_json::json!(2),
        ),
        (
            "/body/frozen_credit_v1/rows/0/feedback_sequence",
            serde_json::json!(3),
        ),
        (
            "/body/frozen_credit_v1/rows/0/split",
            serde_json::json!("frozen_evaluation"),
        ),
        (
            "/body/frozen_credit_v1/rows/0/signed_drive_q24/0",
            serde_json::json!(-1_048_575),
        ),
        (
            "/body/frozen_credit_v1/rows/0/probability_q24/0",
            serde_json::json!(4_194_305),
        ),
        (
            "/body/frozen_credit_v1/rows/0/observed_group",
            serde_json::json!(1),
        ),
    ];
    for (pointer, value) in changes {
        let mut changed = initial.clone();
        *changed.pointer_mut(pointer).unwrap() = value;
        let observed = ObjectiveSenderRequest::from_original(
            serde_json::to_string(&changed).unwrap(),
            origin.clone(),
        )
        .unwrap();
        assert_ne!(
            observed.identity.signed_body_sha256,
            retained.identity.signed_body_sha256
        );
        assert_ne!(
            observed.identity.original_sha256,
            retained.identity.original_sha256
        );
    }

    let mut unknown_batch = initial.clone();
    unknown_batch["body"]["frozen_credit_v1"]["unknown_authority"] = serde_json::json!(true);
    let mut unknown_row = initial.clone();
    unknown_row["body"]["frozen_credit_v1"]["rows"][0]["unknown_authority"] =
        serde_json::json!(true);
    let mut wrong_shape = initial.clone();
    wrong_shape["body"]["frozen_credit_v1"]["rows"][0]["signed_drive_q24"] = serde_json::json!([1]);
    let mut unknown_split = initial;
    unknown_split["body"]["frozen_credit_v1"]["rows"][0]["split"] = serde_json::json!("unknown");
    let duplicate = raw.replacen(
        "\"cutoff_sequence\":3",
        "\"cutoff_sequence\":3,\"cutoff_sequence\":3",
        /*count*/ 1,
    );
    assert_ne!(duplicate, raw);
    for malformed in [
        serde_json::to_string(&unknown_batch).unwrap(),
        serde_json::to_string(&unknown_row).unwrap(),
        serde_json::to_string(&wrong_shape).unwrap(),
        serde_json::to_string(&unknown_split).unwrap(),
        duplicate,
    ] {
        assert!(matches!(
            ObjectiveSenderRequest::from_original(malformed, origin.clone()),
            Err(ObjectiveSenderInputError::Malformed)
        ));
    }

    let mut over_body_bound = envelope;
    let row = over_body_bound.body.frozen_credit_v1.as_ref().unwrap().rows[0].clone();
    while serde_json::to_vec(&over_body_bound.body).unwrap().len() <= 48 * 1024 {
        over_body_bound
            .body
            .frozen_credit_v1
            .as_mut()
            .unwrap()
            .rows
            .push(row.clone());
    }
    let raw = serde_json::to_string(&over_body_bound).unwrap();
    assert!(raw.len() < MAX_ORIGINAL_BYTES);
    assert!(matches!(
        ObjectiveSenderRequest::from_original(raw, origin.clone()),
        Err(ObjectiveSenderInputError::Bound)
    ));
    assert!(matches!(
        ObjectiveSenderRequest::from_original(" ".repeat(MAX_ORIGINAL_BYTES + 1), origin),
        Err(ObjectiveSenderInputError::Bound)
    ));
}

#[test]
fn absent_notes_reference_preserves_original_origin_bytes_and_hash_input() {
    let origin = request().origin;
    let legacy = format!(
        "{{\"agent_id\":\"{}\",\"spawn_generation\":1,\"request_id\":19,\"expected_peer_uid\":1000,\"expected_peer_pid\":4321,\"endpoint_identity\":\"/test/original-agentd.sock\"}}",
        origin.agent_id
    );
    assert_eq!(serde_json::to_string(&origin).unwrap(), legacy);
    let decoded: ObjectiveSenderOrigin = serde_json::from_str(&legacy).unwrap();
    assert!(decoded.original_notes_thread.is_none());
    assert!(decoded.original_desktop_thread.is_none());
    assert_eq!(serde_json::to_string(&decoded).unwrap(), legacy);
}

#[test]
fn callback_navigation_is_exclusive_and_malformed_references_fail_closed() {
    let original = request();
    let notes = OriginalNotesThreadReference {
        app_server_session_id: "original-session".into(),
        thread_id: "original-thread".into(),
        turn_id: "original-turn".into(),
        call_id: "original-call".into(),
        callback_sha256: "66".repeat(32),
    };
    let desktop = OriginalDesktopThreadReference {
        profile: "organ.desktop.thread-tool.v1".into(),
        tool: "hepta_notes_replace".into(),
        app_server_session_id: notes.app_server_session_id.clone(),
        thread_id: notes.thread_id.clone(),
        turn_id: notes.turn_id.clone(),
        call_id: notes.call_id.clone(),
        callback_sha256: notes.callback_sha256.clone(),
    };
    let mut origin = original.origin.clone();
    origin.original_notes_thread = Some(notes.clone());
    origin.original_desktop_thread = Some(desktop.clone());
    assert!(matches!(
        ObjectiveSenderRequest::from_original(original.original.clone(), origin),
        Err(ObjectiveSenderInputError::Identity)
    ));
    let mut invalid_notes = notes;
    invalid_notes.callback_sha256 = "00".repeat(32);
    let mut origin = original.origin.clone();
    origin.original_notes_thread = Some(invalid_notes);
    assert!(matches!(
        ObjectiveSenderRequest::from_original(original.original.clone(), origin),
        Err(ObjectiveSenderInputError::Identity)
    ));
    let mut invalid_desktop = desktop;
    invalid_desktop.tool = "unregistered-tool".into();
    let mut origin = original.origin.clone();
    origin.original_desktop_thread = Some(invalid_desktop);
    assert!(matches!(
        ObjectiveSenderRequest::from_original(original.original, origin),
        Err(ObjectiveSenderInputError::Identity)
    ));
}

// These are structural storage controls, not issuer authentication or credit execution.
fn ingress_with_frozen_credit(
    original: &ObjectiveSenderRequest,
) -> Result<Envelope, serde_json::Error> {
    use codex_hepta_agent_protocol::frozen_credit::FrozenCreditBatchV1;
    use codex_hepta_agent_protocol::frozen_credit::FrozenCreditRow;
    use codex_hepta_agent_protocol::frozen_credit::FrozenCreditSplit;

    let mut envelope: Envelope = serde_json::from_str(&original.original)?;
    envelope.body.frozen_credit_v1 = Some(FrozenCreditBatchV1 {
        cutoff_sequence: 2,
        global_training_count: 1,
        rows: vec![FrozenCreditRow {
            action_id: "credit.row".to_string(),
            source_receipt_digest: "66".repeat(/*n*/ 32),
            feedback_receipt_digest: "77".repeat(/*n*/ 32),
            action_sequence: 1,
            feedback_sequence: 2,
            split: FrozenCreditSplit::Training,
            signed_drive_q24: [0, 0],
            probability_q24: [0, 0],
            observed_group: 1,
        }],
    });
    Ok(envelope)
}

#[test]
fn current_typed_credit_field_is_retained_and_fully_hashed() {
    let original = request();
    let legacy: Envelope = serde_json::from_str(&original.original).unwrap();
    assert!(legacy.body.frozen_credit_v1.is_none());
    let legacy_body = serde_json::to_vec(&legacy.body).unwrap();
    assert!(
        !String::from_utf8(legacy_body.clone())
            .unwrap()
            .contains(/*pat*/ "frozen_credit_v1")
    );
    assert_eq!(
        Sha256Digest::for_bytes(&legacy_body),
        original.identity.signed_body_sha256
    );

    let envelope = ingress_with_frozen_credit(&original).unwrap();
    let canonical = serde_json::to_vec(&envelope.body).unwrap();
    let raw = serde_json::to_string(&envelope).unwrap();
    let retained =
        ObjectiveSenderRequest::from_original(raw.clone(), original.origin.clone()).unwrap();
    assert_eq!(retained.exact_original(), raw.as_bytes());
    assert_eq!(
        retained.identity.signed_body_sha256,
        Sha256Digest::for_bytes(&canonical)
    );
    assert_ne!(
        retained.identity.signed_body_sha256,
        original.identity.signed_body_sha256
    );

    let mut changed = envelope;
    changed.body.frozen_credit_v1.as_mut().unwrap().rows[0].observed_group = 2;
    let changed_body = serde_json::to_vec(&changed.body).unwrap();
    let changed = ObjectiveSenderRequest::from_original(
        serde_json::to_string(&changed).unwrap(),
        original.origin,
    )
    .unwrap();
    assert_ne!(
        changed.identity.signed_body_sha256,
        retained.identity.signed_body_sha256
    );
    assert_eq!(
        changed.identity.signed_body_sha256,
        Sha256Digest::for_bytes(&changed_body)
    );
}

#[test]
fn current_typed_credit_rejects_unknown_duplicate_and_malformed_nested_fields() {
    let original = request();
    let envelope = ingress_with_frozen_credit(&original).unwrap();
    let valid = serde_json::to_string(&envelope).unwrap();
    assert!(ObjectiveSenderRequest::from_original(valid.clone(), original.origin.clone()).is_ok());
    for changed in [
        valid.replacen(
            /*from*/ "\"cutoff_sequence\":2",
            /*to*/ "\"unknown_credit\":true,\"cutoff_sequence\":2",
            /*count*/ 1,
        ),
        valid.replacen(
            /*from*/ "\"cutoff_sequence\":2",
            /*to*/ "\"cutoff_sequence\":2,\"cutoff_sequence\":2",
            /*count*/ 1,
        ),
        valid.replacen(
            /*from*/ "\"action_id\":\"credit.row\"",
            /*to*/ "\"unknown_row\":true,\"action_id\":\"credit.row\"",
            /*count*/ 1,
        ),
        valid.replacen(
            /*from*/ "\"signed_drive_q24\":[0,0]",
            /*to*/ "\"signed_drive_q24\":[0]",
            /*count*/ 1,
        ),
        valid.replacen(
            /*from*/ "\"split\":\"training\"",
            /*to*/ "\"split\":\"other\"",
            /*count*/ 1,
        ),
        valid.replacen(
            /*from*/ "\"global_training_count\":1,",
            /*to*/ "",
            /*count*/ 1,
        ),
    ] {
        assert_ne!(changed, valid);
        assert!(ObjectiveSenderRequest::from_original(changed, original.origin.clone()).is_err());
    }
}
