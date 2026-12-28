//! Real three-family capacity pressure through the current native owner.
use super::*;
use crate::durable_control::generation::GenerationBindingV1;
use crate::durable_control::generation::MAX_GENERATION_RESULT_BYTES;

#[test]
fn generation_capture_and_material_keep_each_others_completion_space() {
    use crate::durable_control::capture::MAX_CAPTURE_RESPONSE_BYTES_V1;
    use crate::durable_control::capture::native_capture_request_v1;

    let path = path("generation-material-capture-capacity");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 6).unwrap();
    control.append(&"\n".repeat(/*n*/ 16 * 1024)).unwrap();
    let (input, _permit) = material_input_with_slots(&mut control, /*maximum_in_flight*/ 4);
    control
        .begin_native_turn_material("r1", input, /*teacher_profile_digest*/ None)
        .unwrap();
    material_terminal(&mut control);
    let capture = native_capture_request_v1(
        control.native_record("r1").unwrap(),
        Digest32::of_bytes(b"ledger"),
        Digest32::of_bytes(b"observer"),
        Digest32::of_bytes(b"predecessor"),
        "{}".to_string(),
    )
    .unwrap();
    control.begin_native_capture(capture.clone()).unwrap();
    control
        .reserve_native(request("filler"), /*maximum_in_flight*/ 4)
        .unwrap();
    control.dispatch_native("filler", dispatch()).unwrap();
    control
        .native_started("filler", "turn-1".to_string())
        .unwrap();
    control
        .settle_native("filler", output(NativeRunStatus::Indeterminate, Some(0)))
        .unwrap();

    let payload = b"same-owner generation";
    let binding = GenerationBindingV1 {
        request_id: "generation".to_string(),
        principal_id: "fixture-user".to_string(),
        worker_generation: 1,
        manifest_digest: Digest32::of_bytes(b"manifest").into_array(),
        request_digest: Digest32::of_bytes(b"request").into_array(),
        predecessor_digest: Digest32::of_bytes(b"predecessor").into_array(),
        payload_digest: Digest32::of_bytes(payload).into_array(),
        payload_bytes: payload.len() as u32,
        result_limit_bytes: MAX_GENERATION_RESULT_BYTES as u32,
        deadline_micros: 100,
    };
    let (_, mut token) = control
        .admit_generation(/*now_micros*/ 10, binding.clone(), payload)
        .unwrap();
    let response_space = control.capture.pending_response_bytes();
    let material_space = control.material.pending_completion_bytes();
    let generation_space = control.generation.reserved_bytes().unwrap();
    let native_space = control.native.required_headroom_bytes().unwrap();
    assert!(response_space > 0 && material_space > 0 && generation_space > 0);
    assert!(native_space > 0);
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        response_space + material_space + generation_space + native_space,
    );
    let original = owned_journal_bytes(&mut control.file).unwrap();
    let dependency_prefix = crate::durable_control::material::JOURNAL_PREFIX;
    let offset = original
        .windows(dependency_prefix.len())
        .position(|bytes| bytes == dependency_prefix.as_bytes())
        .expect("original material dependency");
    let receipt = control.compact_journal().unwrap();
    assert!(receipt.after_bytes < receipt.before_bytes);
    assert_eq!(
        receipt.reserved_headroom_bytes,
        response_space + material_space + generation_space + native_space,
    );
    assert!(
        owned_journal_bytes(&mut control.file)
            .unwrap()
            .ends_with(&original[offset..])
    );
    assert_eq!(control.capture.pending_response_bytes(), response_space);
    assert_eq!(control.material.pending_completion_bytes(), material_space);
    assert_eq!(
        control.generation.reserved_bytes().unwrap(),
        generation_space
    );
    assert_eq!(
        control.native.required_headroom_bytes().unwrap(),
        native_space
    );
    let before = control.file.metadata().unwrap().len();
    assert_eq!(
        control.compact_native_journal(),
        Err(Error::InvalidTransition)
    );
    assert_eq!(control.file.metadata().unwrap().len(), before);
    assert!(!control.poisoned);

    fill_with_native_observations(
        &mut control,
        MAX_JOURNAL_BYTES - native_space - response_space - material_space - generation_space,
    );
    assert_native_append_keeps_optional_reservations(&mut control);
    control
        .dispatch_generation(/*now_micros*/ 11, &mut token)
        .unwrap();
    control.cancel_generation(&binding).unwrap();
    let generation = control
        .settle_generation(&binding, vec![255; MAX_GENERATION_RESULT_BYTES])
        .unwrap();
    assert_eq!(control.generation.reserved_bytes().unwrap(), 0);
    assert_eq!(control.capture.pending_response_bytes(), response_space);
    assert_eq!(control.material.pending_completion_bytes(), material_space);

    fill_with_native_observations(
        &mut control,
        MAX_JOURNAL_BYTES - native_space - response_space - material_space,
    );
    assert_native_append_keeps_optional_reservations(&mut control);
    let response_json = serde_json::json!({
        "response": "x".repeat(MAX_CAPTURE_RESPONSE_BYTES_V1 - 32),
    })
    .to_string();
    let response = control
        .record_native_capture_response(
            "r1",
            &capture.attempt_id,
            &capture.request_digest,
            response_json,
        )
        .unwrap();
    assert!(response.response.is_some());
    assert_eq!(control.capture.pending_response_bytes(), 0);
    assert_eq!(control.material.pending_completion_bytes(), material_space);

    fill_with_native_observations(
        &mut control,
        MAX_JOURNAL_BYTES - native_space - material_space,
    );
    assert_native_append_keeps_optional_reservations(&mut control);
    let material = control
        .complete_native_turn_material("r1", /*observed*/ None)
        .unwrap();
    // Optional completions release only their own liability. The unresolved
    // native filler and unknown terminal usage must retain their original space.
    assert_eq!(control.material.pending_completion_bytes(), 0);
    assert_eq!(control.generation.reserved_bytes().unwrap(), 0);
    assert_eq!(control.capture.pending_response_bytes(), 0);
    assert_eq!(
        control.native.required_headroom_bytes().unwrap(),
        native_space
    );
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        native_space
    );
    assert!(control.file.metadata().unwrap().len() <= MAX_JOURNAL_BYTES);
    drop(control);

    let control = DurableInferenceControl::open(&path, /*capacity*/ 6).unwrap();
    assert_eq!(
        control.journal_capacity_status().reserved_headroom_bytes,
        native_space
    );
    assert_eq!(
        control.generation_record(&binding).unwrap(),
        Some(&generation)
    );
    assert_eq!(
        control.native_capture_record("r1").unwrap(),
        Some(&response)
    );
    assert_eq!(control.native_turn_material("r1").unwrap(), Some(&material));
    assert_eq!(material.authority(), AuthorityPosture::DENY_ALL);
    drop(control);
    std::fs::remove_file(path).unwrap();
}
