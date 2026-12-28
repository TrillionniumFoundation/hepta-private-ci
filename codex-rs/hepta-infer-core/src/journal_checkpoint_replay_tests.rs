use super::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::io::Cursor;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Family {
    Legacy,
    Native,
    Neuron,
    Generation,
}

const FAMILIES: [Family; 4] = [
    Family::Legacy,
    Family::Native,
    Family::Neuron,
    Family::Generation,
];

fn json_frame(prefix: &str, value: serde_json::Value) -> String {
    format!("{prefix}{value}\n")
}

fn legacy_request(id: &str) -> InferenceRequest {
    InferenceRequest {
        request_id: id.to_string(),
        principal_id: "principal".to_string(),
        model_digest: "1".repeat(/*n*/ 64),
        payload_digest: "2".repeat(/*n*/ 64),
        maximum_tokens: 16,
        deadline_ms: 10_000,
        semantic_digest: "3".repeat(/*n*/ 64),
    }
}

fn neuron_binding(id: &str, reservation_id: &str) -> neuron::NeuronFeatureBindingV1 {
    let request = crate::NeuronFeatureRequestV1 {
        request_id: StableId::new(id).unwrap(),
        generation: Generation::new(/*value*/ 1).unwrap(),
        model_id: StableId::new("model").unwrap(),
        encoder_digest: Digest32::of_bytes(b"encoder"),
        head_digest: Digest32::of_bytes(b"head"),
        weights_digest: Digest32::of_bytes(b"weights"),
        input_digest: Digest32::of_bytes(b"input"),
        feature_vector_q24: vec![0, 1],
        expected_output_width: 2,
    };
    let runtime = crate::NeuronModelRuntimeTupleV1 {
        model_id: request.model_id.clone(),
        model_manifest_digest: Digest32::of_bytes(b"manifest"),
        weights_digest: request.weights_digest,
        tokenizer_digest: Digest32::of_bytes(b"tokenizer"),
        preprocessor_digest: Digest32::of_bytes(b"preprocessor"),
        quantization_digest: Digest32::of_bytes(b"quantization"),
        runtime_digest: Digest32::of_bytes(b"runtime"),
        device_digest: Digest32::of_bytes(b"device"),
    };
    let context = neuron::NeuronFeatureOwnerContextV1 {
        reservation_id: reservation_id.to_string(),
        principal_id: "principal".to_string(),
        owner_revision: 1,
        worker_id: "worker".to_string(),
        worker_generation: 1,
        scope_digest: "4".repeat(/*n*/ 64),
        ndu_snapshot_digest: "5".repeat(/*n*/ 64),
        authority_epoch: 1,
        maximum_tokens: 16,
        quota_units: 100,
        deadline_ms: 10_000,
        reservation_valid_until_ms: 10_000,
    };
    neuron::NeuronFeatureBindingV1::new(&request, &runtime, context).unwrap()
}

fn primary_frame(family: Family, id: &str, reservation_id: &str) -> String {
    match family {
        Family::Legacy => format!("{}\n", encode_event(&Event::Submit(legacy_request(id)))),
        Family::Native => json_frame(
            native::JOURNAL_PREFIX,
            serde_json::json!({
                "Reserve": {
                    "request": native::NativeRequest {
                        request_id: id.to_string(),
                        principal_id: "principal".to_string(),
                        worker_generation: 1,
                        model: "model".to_string(),
                        payload_digest: "2".repeat(/*n*/ 64),
                    },
                    "maximum_in_flight": 256,
                }
            }),
        ),
        Family::Neuron => json_frame(
            neuron::JOURNAL_PREFIX,
            serde_json::json!({"Admit": {"binding": neuron_binding(id, reservation_id)}}),
        ),
        Family::Generation => json_frame(
            generation::JOURNAL_PREFIX,
            serde_json::json!({
                "Admit": {
                    "binding": generation::GenerationBindingV1 {
                        request_id: id.to_string(),
                        principal_id: "principal".to_string(),
                        worker_generation: 1,
                        manifest_digest: [1; 32],
                        request_digest: [2; 32],
                        predecessor_digest: [3; 32],
                        payload_digest: [4; 32],
                        payload_bytes: 1,
                        result_limit_bytes: 16,
                        deadline_micros: 10_000,
                    },
                    "observed_at_micros": 1,
                }
            }),
        ),
    }
}

fn legacy_reserve(id: &str, reservation_id: &str) -> String {
    format!(
        "{}\n",
        encode_event(&Event::Reserve {
            request_id: id.to_string(),
            expected_revision: 1,
            reservation: Reservation {
                reservation_id: reservation_id.to_string(),
                quota_units: 100,
                maximum_tokens: 16,
                authority_epoch: 1,
                valid_until_ms: 10_000,
            },
        })
    )
}

fn replay(text: &str) -> ReplayState {
    read(
        Cursor::new(text.as_bytes()),
        MAX_RECORDS,
        /*capture_dependency_cut*/ false,
    )
    .unwrap()
}

fn assert_rejected(text: &str, expected: Error) {
    let Err(actual) = read(
        Cursor::new(text.as_bytes()),
        MAX_RECORDS,
        /*capture_dependency_cut*/ false,
    ) else {
        panic!("conflicting history was accepted");
    };
    assert_eq!(actual, expected);
}

// Construct the original historical inline input only in this fixture. The
// current production writer continues to publish its content-bound native
// checkpoint. Every native source frame above explicitly uses the same limit.
fn checkpoint(text: &str) -> String {
    let state = replay(text);
    let count = state.records.len() + state.native.records.len() + state.generation.records.len();
    let mut image = format!("{}{count}\n", checkpoint_frame::HEADER).into_bytes();
    for record in state.records.values() {
        push_image_line(
            &mut image,
            LEGACY_CHECKPOINT_PREFIX,
            &serde_json::to_string(record).unwrap(),
        )
        .unwrap();
    }
    for record in state.native.records.values() {
        let json = serde_json::json!({"maximum_in_flight": 256, "record": record});
        push_image_line(&mut image, native::CHECKPOINT_PREFIX, &json.to_string()).unwrap();
    }
    state
        .generation
        .append_checkpoint_lines(&mut image)
        .unwrap();
    push_image_line(&mut image, checkpoint_frame::END, "").unwrap();
    String::from_utf8(image).unwrap()
}

fn assert_same_state(left: &ReplayState, right: &ReplayState) {
    assert_eq!(left.records, right.records);
    assert_eq!(left.native, right.native);
    assert_eq!(left.capture.records, right.capture.records);
    assert_eq!(
        left.capture.pending_response_bytes(),
        right.capture.pending_response_bytes()
    );
    assert_eq!(left.material.records, right.material.records);
    assert_eq!(
        left.material.pending_completion_bytes(),
        right.material.pending_completion_bytes()
    );
    assert_eq!(left.neuron_dispatch.records, right.neuron_dispatch.records);
    assert_eq!(
        left.neuron_dispatch.reservation_owners,
        right.neuron_dispatch.reservation_owners
    );
    assert_eq!(
        left.neuron_dispatch.pending_completion_bytes(),
        right.neuron_dispatch.pending_completion_bytes()
    );
    assert_eq!(left.generation.records, right.generation.records);
    assert_eq!(
        left.generation.reserved_bytes().unwrap(),
        right.generation.reserved_bytes().unwrap()
    );
}

// Independent whole-state oracle retained from the previous replay checks.
// It deliberately scans every record instead of using the incremental index.
fn assert_whole_state_disjoint(state: &ReplayState) {
    assert!(
        !state
            .records
            .keys()
            .any(|id| state.native.records.contains_key(id))
    );
    assert!(
        !state
            .neuron_dispatch
            .records
            .keys()
            .any(|id| { state.records.contains_key(id) || state.native.records.contains_key(id) })
    );
    assert!(!state.generation.records.keys().any(|id| {
        state.records.contains_key(id)
            || state.native.records.contains_key(id)
            || state.neuron_dispatch.records.contains_key(id)
    }));
    assert!(!state.records.values().any(|record| {
        record.reservation.as_ref().is_some_and(|reservation| {
            state
                .neuron_dispatch
                .reservation_owners
                .contains_key(&reservation.reservation_id)
        })
    }));
}

#[test]
fn every_primary_family_collision_is_rejected_in_both_orders() {
    for first in FAMILIES {
        let prefix = primary_frame(first, "shared", "neuron-reservation");
        replay(&prefix);
        for second in FAMILIES {
            if first == second {
                continue;
            }
            let suffix = primary_frame(second, "shared", "neuron-reservation");
            replay(&suffix);
            let expected = if second == Family::Neuron {
                Error::Conflict
            } else {
                Error::CapacityExceeded
            };
            assert_rejected(&(prefix.clone() + &suffix), expected);
        }
    }
}

#[test]
fn checkpoint_families_keep_collision_checks_including_legacy_native_format() {
    for first in [Family::Legacy, Family::Native, Family::Generation] {
        let image = checkpoint(&primary_frame(first, "shared", "unused"));
        let mut images = vec![image.clone()];
        if first == Family::Native {
            images.push(image.replace(native::CHECKPOINT_PREFIX, native::LEGACY_CHECKPOINT_PREFIX));
        }
        for image in images {
            replay(&image);
            for second in FAMILIES {
                if first != second {
                    assert_rejected(
                        &(image.clone() + &primary_frame(second, "shared", "neuron-reservation")),
                        if second == Family::Neuron {
                            Error::Conflict
                        } else {
                            Error::CapacityExceeded
                        },
                    );
                }
            }
        }
    }
}

#[test]
fn legacy_neuron_reservation_overlap_survives_terminal_states_and_checkpoints() {
    for terminal in [false, true] {
        let mut legacy = primary_frame(Family::Legacy, "legacy", "unused");
        legacy.push_str(&legacy_reserve("legacy", "shared-reservation"));
        let mut neuron = primary_frame(Family::Neuron, "neuron", "shared-reservation");
        if terminal {
            legacy.push_str(&format!(
                "{}\n",
                encode_event(&Event::Cancel {
                    request_id: "legacy".to_string(),
                    expected_revision: 2,
                })
            ));
            neuron.push_str(&json_frame(
                neuron::JOURNAL_PREFIX,
                serde_json::json!({
                    "CancelBeforeDispatch": {"request_id": "neuron", "expected_revision": 1}
                }),
            ));
        }
        replay(&legacy);
        replay(&neuron);
        for text in [
            legacy.clone() + &neuron,
            neuron.clone() + &legacy,
            checkpoint(&legacy) + &neuron,
        ] {
            assert_rejected(&text, Error::CapacityExceeded);
        }
    }
}

#[test]
fn legacy_only_reservation_reuse_is_not_a_new_rejection() {
    let mut text = String::new();
    for id in ["legacy-one", "legacy-two"] {
        text.push_str(&primary_frame(Family::Legacy, id, "unused"));
        text.push_str(&legacy_reserve(id, "legacy-shared"));
    }
    let state = replay(&text);
    assert_eq!(state.records.len(), 2);
    assert_whole_state_disjoint(&state);
    let reopened = replay(&checkpoint(&text));
    assert_same_state(&state, &reopened);
}

#[test]
fn valid_mixed_prefixes_keep_state_and_bounded_identity_work() {
    let mut text = String::new();
    let mut frames = 0;
    for index in 0..16 {
        for (number, family) in FAMILIES.into_iter().enumerate() {
            let id = format!("request-{index}-{number}");
            let reservation = format!("reservation-{index}-{number}");
            text.push_str(&primary_frame(family, &id, &reservation));
            frames += 1;
            if family == Family::Legacy {
                text.push_str(&legacy_reserve(&id, &reservation));
                frames += 1;
            }
            let state = replay(&text);
            assert_whole_state_disjoint(&state);
            assert!(
                state.identity_work <= 6 * frames,
                "frames={frames}, identity_work={}",
                state.identity_work
            );
        }
    }
    let state = replay(&text);
    assert_eq!(state.records.len(), 16);
    assert_eq!(state.native.records.len(), 16);
    assert_eq!(state.neuron_dispatch.records.len(), 16);
    assert_eq!(state.generation.records.len(), 16);
    assert_eq!(state.journal_bytes as usize, text.len());
}

#[test]
fn identity_validation_does_not_rescan_prior_legacy_records() {
    for count in [32, 128, 512] {
        let mut text = String::new();
        for index in 0..count {
            text.push_str(&primary_frame(
                Family::Legacy,
                &format!("legacy-{index}"),
                "unused",
            ));
        }
        let state = replay(&text);
        assert_eq!(state.records.len(), count);
        assert!(
            state.identity_work <= 6 * count,
            "records={count}, identity_work={}",
            state.identity_work
        );
        let image = checkpoint(&text);
        let reopened = replay(&image);
        assert!(
            reopened.identity_work <= 6 * count,
            "checkpoint_records={count}, identity_work={}",
            reopened.identity_work
        );
        assert_same_state(&state, &reopened);
    }
}

#[test]
fn secondary_families_share_native_identity_and_keep_dependency_replay() {
    let id = "native";
    let mut text = primary_frame(Family::Legacy, "legacy", "unused");
    text.push_str(&legacy_reserve("legacy", "legacy-reservation"));
    text.push_str(&primary_frame(Family::Generation, "generation", "unused"));
    let first_dependency_offset = text.len();
    text.push_str(&primary_frame(
        Family::Neuron,
        "neuron",
        "neuron-reservation",
    ));
    text.push_str(&primary_frame(Family::Native, id, "unused"));
    let input = serde_json::json!({
        "threadId": "thread",
        "clientUserMessageId": id,
        "input": [{"type": "text", "text": "original input"}],
    })
    .to_string();
    let dispatch: native::NativeDispatch = serde_json::from_value(serde_json::json!({
        "thread_id": "thread",
        "model_provider": "provider",
        "context_digest": "6".repeat(/*n*/ 64),
        "codex_payload_digest": Digest32::of_bytes(input.as_bytes()).to_string(),
        "codex_request_digest": "7".repeat(/*n*/ 64),
        "app_server_version": "fixture-version",
        "protocol_id": "codex.app-server.v2",
    }))
    .unwrap();
    text.push_str(&json_frame(
        native::JOURNAL_PREFIX,
        serde_json::json!({"Dispatch": {"request_id": id, "dispatch": dispatch}}),
    ));
    let material_input = material::NativeTurnMaterialInputV1 {
        request_id: id.to_string(),
        source_payload_digest: "2".repeat(/*n*/ 64),
        codex_request_digest: "7".repeat(/*n*/ 64),
        teacher_profile_digest: None,
        request_json: input,
    };
    let material_frame = json_frame(
        material::JOURNAL_PREFIX,
        serde_json::json!({"kind": "input", "input": material_input}),
    );
    let mut wrong_material: serde_json::Value = serde_json::from_str(
        material_frame
            .trim_end()
            .strip_prefix(material::JOURNAL_PREFIX)
            .unwrap(),
    )
    .unwrap();
    wrong_material["input"]["source_payload_digest"] = serde_json::json!("8".repeat(/*n*/ 64));
    assert_rejected(
        &(text.clone() + &json_frame(material::JOURNAL_PREFIX, wrong_material)),
        Error::Conflict,
    );
    text.push_str(&material_frame);
    text.push_str(&json_frame(
        native::JOURNAL_PREFIX,
        serde_json::json!({"Started": {"request_id": id, "turn_id": "turn"}}),
    ));
    let output = native::NativeRunOutput {
        thread_id: "thread".to_string(),
        turn_id: "turn".to_string(),
        model: "model".to_string(),
        model_provider: "provider".to_string(),
        status: native::NativeRunStatus::Completed,
        boundary_status: native::NativeBoundaryStatus::Succeeded,
        output: "observed output".to_string(),
        observed_output_tokens: None,
        terminal_observed: true,
        stop_reason: None,
        owner_authority: native::NativeOwnerAuthority::ObservedReady,
        codex_terminal_correlation_digest: Some("9".repeat(/*n*/ 64)),
    };
    text.push_str(&json_frame(
        native::JOURNAL_PREFIX,
        serde_json::json!({"Observe": {"request_id": id, "output": output}}),
    ));
    let physical = replay(&text);
    let request = capture::native_capture_request_v1(
        physical.native.records.get(id).unwrap(),
        Digest32::of_bytes(b"ledger"),
        Digest32::of_bytes(b"observer"),
        Digest32::of_bytes(b"predecessor"),
        "{}".to_string(),
    )
    .unwrap();
    let capture_frame = json_frame(
        capture::JOURNAL_PREFIX,
        serde_json::json!({"kind": "begin", "request": request}),
    );
    let mut wrong_capture: serde_json::Value = serde_json::from_str(
        capture_frame
            .trim_end()
            .strip_prefix(capture::JOURNAL_PREFIX)
            .unwrap(),
    )
    .unwrap();
    wrong_capture["request"]["native_record_digest"] = serde_json::json!("a".repeat(/*n*/ 64));
    assert_rejected(
        &(text.clone() + &json_frame(capture::JOURNAL_PREFIX, wrong_capture)),
        Error::Conflict,
    );
    text.push_str(&capture_frame);
    let state = read(
        Cursor::new(text.as_bytes()),
        MAX_RECORDS,
        /*capture_dependency_cut*/ true,
    )
    .unwrap();
    assert_whole_state_disjoint(&state);
    assert_eq!(state.capture.records.len(), 1);
    assert_eq!(state.material.records.len(), 1);
    assert_eq!(state.native.records.len(), 1);
    let cut = state.dependency_cut.as_ref().unwrap();
    assert_eq!(cut.suffix_offset as usize, first_dependency_offset);
    let mut image = cut.prefix.clone();
    // This original fixture reaches its first dependency before any native row.
    // Finish the current non-native prefix, then preserve the exact suffix.
    assert_eq!(cut.native.records.len(), 0);
    push_image_line(&mut image, checkpoint_frame::END, "").unwrap();
    image.extend_from_slice(&text.as_bytes()[cut.suffix_offset as usize..]);
    let reopened = read(
        Cursor::new(image),
        MAX_RECORDS,
        /*capture_dependency_cut*/ false,
    )
    .unwrap();
    assert_same_state(&state, &reopened);
    assert_eq!(
        reopened.capture.records.get(id),
        state.capture.records.get(id)
    );
    assert_eq!(
        reopened.material.records.get(id),
        state.material.records.get(id)
    );
}

#[test]
fn dedicated_frame_budget_counts_crlf_bytes_before_normalization() {
    let original = primary_frame(Family::Neuron, "bounded-crlf", "bounded-crlf-reservation");
    let payload = original
        .strip_suffix('\n')
        .expect("original frame terminator");
    let maximum = usize::try_from(neuron::MAX_FRAME_BYTES).unwrap();
    let padding = maximum - payload.len() - 2;
    let at_limit = format!("{payload}{}\r\n", " ".repeat(padding));
    assert_eq!(at_limit.len(), maximum);
    let replayed = read(
        Cursor::new(at_limit.as_bytes()),
        /*capacity*/ 256,
        /*capture_dependency_cut*/ false,
    )
    .expect("exact physical frame limit");
    assert!(
        replayed
            .neuron_dispatch
            .records
            .contains_key("bounded-crlf")
    );
    let too_large = format!("{payload}{} \r\n", " ".repeat(padding));
    assert_eq!(too_large.len(), maximum + 1);
    assert!(matches!(
        read(
            Cursor::new(too_large.as_bytes()),
            /*capacity*/ 256,
            /*capture_dependency_cut*/ false,
        ),
        Err(Error::CapacityExceeded)
    ));
}
