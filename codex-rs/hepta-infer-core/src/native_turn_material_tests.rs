//! Real control journal tests; fixture values do not authenticate teacher data.
use super::*;
use crate::durable_control::MAX_JOURNAL_BYTES;
use crate::durable_control::material::MAX_TURN_MATERIAL_INPUT_BYTES_V1;
use crate::durable_control::material::NativeTurnObservedMaterialV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;

// Windows denies reads through a second handle while this owner holds its lock.
// Borrow the original locked handle and restore its cursor even if reading fails.
fn owned_journal_bytes(mut file: &std::fs::File) -> std::io::Result<Vec<u8>> {
    let original_position = file.stream_position()?;
    let observed = (|| {
        file.seek(SeekFrom::Start(/*offset*/ 0))?;
        let mut bytes = Vec::new();
        (&mut file)
            .take(MAX_JOURNAL_BYTES + 1)
            .read_to_end(&mut bytes)?;
        if bytes.len() as u64 > MAX_JOURNAL_BYTES {
            return Err(std::io::Error::other(
                "journal exceeds its existing byte limit",
            ));
        }
        Ok(bytes)
    })();
    let restored = file.seek(SeekFrom::Start(original_position));
    match (observed, restored) {
        (_, Err(error)) | (Err(error), Ok(_)) => Err(error),
        (Ok(bytes), Ok(_)) => Ok(bytes),
    }
}

fn read_locked_journal(file: &std::fs::File) -> Vec<u8> {
    owned_journal_bytes(file).expect("bounded original owned journal read")
}

fn material_input(control: &mut DurableInferenceControl) -> (String, NativePreEffectAbortToken) {
    material_input_with_slots(control, /*maximum_in_flight*/ 1)
}

fn material_input_with_slots(
    control: &mut DurableInferenceControl,
    maximum_in_flight: usize,
) -> (String, NativePreEffectAbortToken) {
    let input = serde_json::json!({
        "threadId": "thread-1", "clientUserMessageId": "r1",
        "input": [{"type": "text", "text": "the original input before the answer"}],
    })
    .to_string();
    control
        .reserve_native(request("r1"), maximum_in_flight)
        .unwrap();
    let mut bound = dispatch();
    bound.codex_payload_digest = Some(Digest32::of_bytes(input.as_bytes()).to_string());
    let (_, permit) = control
        .dispatch_native_with_pre_effect_abort("r1", bound)
        .unwrap();
    (input, permit)
}

fn material_terminal(control: &mut DurableInferenceControl) {
    control.native_started("r1", "turn-1".to_string()).unwrap();
    let mut observed = output(NativeRunStatus::Completed, /*tokens*/ None);
    observed.owner_authority = NativeOwnerAuthority::ObservedReady;
    control.settle_native("r1", observed).unwrap();
}

#[test]
fn input_precedes_terminal_and_cold_material_never_becomes_a_live_grant() {
    let path = path("material-order");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    let (input, _permit) = material_input(&mut control);
    let before = read_locked_journal(&control.file);
    assert!(
        control
            .complete_native_turn_material("r1", /*observed*/ None)
            .is_err()
    );
    assert_eq!(read_locked_journal(&control.file), before);
    let pending = control
        .begin_native_turn_material("r1", input.clone(), /*teacher_profile_digest*/ None)
        .unwrap();
    let bytes = read_locked_journal(&control.file);
    assert_eq!(
        control
            .begin_native_turn_material("r1", input, /*teacher_profile_digest*/ None)
            .unwrap(),
        pending
    );
    assert_eq!(read_locked_journal(&control.file), bytes);
    assert!(
        control
            .complete_native_turn_material("r1", /*observed*/ None)
            .is_err()
    );
    assert_eq!(read_locked_journal(&control.file), bytes);
    material_terminal(&mut control);
    let native = control.native_record("r1").unwrap().clone();
    let final_record = control
        .complete_native_turn_material("r1", /*observed*/ None)
        .unwrap();
    assert_eq!(final_record.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(final_record.completion.as_ref().unwrap().observed, None);
    assert_eq!(control.native_record("r1"), Some(&native));
    let bytes = read_locked_journal(&control.file);
    assert_eq!(
        control
            .complete_native_turn_material("r1", /*observed*/ None)
            .unwrap(),
        final_record
    );
    assert_eq!(read_locked_journal(&control.file), bytes);
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    assert_eq!(
        control.native_turn_material("r1").unwrap(),
        Some(&final_record)
    );
    assert_eq!(control.native_record("r1"), Some(&native));
    assert_eq!(control.native_capture_record("r1").unwrap(), None);
    drop(control);

    // An otherwise parseable new event cannot silently accept unknown fields.
    let text = String::from_utf8(bytes.clone()).unwrap();
    // Missing optional profile remains None, as for the original Option field.
    // This is a real cold journal open, not a decoder-only compatibility check.
    let omitted = text
        .lines()
        .map(|line| {
            if let Some(json) = line.strip_prefix("native-turn-material-v1|") {
                let mut value: serde_json::Value = serde_json::from_str(json).unwrap();
                if value["kind"] == "input" {
                    value["input"]
                        .as_object_mut()
                        .unwrap()
                        .remove("teacher_profile_digest");
                }
                format!("native-turn-material-v1|{value}\n")
            } else {
                format!("{line}\n")
            }
        })
        .collect::<String>();
    std::fs::write(&path, &omitted).unwrap();
    let omitted_control = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    assert_eq!(
        omitted_control.native_turn_material("r1").unwrap(),
        Some(&final_record)
    );
    drop(omitted_control);

    let changed = text
        .lines()
        .map(|line| {
            if let Some(json) = line.strip_prefix("native-turn-material-v1|") {
                let mut value: serde_json::Value = serde_json::from_str(json).unwrap();
                value["unknown_version_field"] = serde_json::json!(true);
                format!("native-turn-material-v1|{value}\n")
            } else {
                format!("{line}\n")
            }
        })
        .collect::<String>();
    std::fs::write(&path, &changed).unwrap();
    assert!(DurableInferenceControl::open(&path, /*capacity*/ 2).is_err());
    assert_eq!(std::fs::read(&path).unwrap(), changed.as_bytes());
    std::fs::write(&path, &bytes[..bytes.len() - 1]).unwrap();
    assert!(DurableInferenceControl::open(&path, /*capacity*/ 2).is_err());
    assert_eq!(std::fs::read(&path).unwrap(), bytes[..bytes.len() - 1]);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn refused_or_late_input_cannot_be_completed_and_does_not_poison_the_writer() {
    let path = path("material-refused");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    let (input, _permit) = material_input(&mut control);
    let original = read_locked_journal(&control.file);
    assert_eq!(
        control.begin_native_turn_material(
            "r1",
            "x".repeat(MAX_TURN_MATERIAL_INPUT_BYTES_V1 + 1),
            /*teacher_profile_digest*/ None
        ),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(
        control.begin_native_turn_material(
            "r1",
            input.replace("original", "modified"),
            /*teacher_profile_digest*/ None
        ),
        Err(Error::Conflict)
    );
    assert_eq!(
        control.begin_native_turn_material(
            "r1",
            input.clone(),
            Some(Digest32::of_bytes(b"another profile"))
        ),
        Err(Error::Conflict)
    );
    assert_eq!(control.native_turn_material("r1").unwrap(), None);
    assert_eq!(read_locked_journal(&control.file), original);
    material_terminal(&mut control);
    let terminal = read_locked_journal(&control.file);
    assert_eq!(
        control.begin_native_turn_material("r1", input, /*teacher_profile_digest*/ None),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        control.complete_native_turn_material("r1", /*observed*/ None),
        Err(Error::RequestNotFound)
    );
    assert_eq!(read_locked_journal(&control.file), terminal);
    assert!(
        control
            .reserve_native(request("r2"), /*maximum_in_flight*/ 1)
            .is_ok()
    );
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    assert_eq!(control.native_turn_material("r1").unwrap(), None);
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn material_io_failure_keeps_dispatch_unknown_and_fences_the_original_writer() {
    let path = path("material-io");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    let (input, _permit) = material_input(&mut control);
    let original = read_locked_journal(&control.file);
    let native = control.native_record("r1").unwrap().clone();
    // Keep the real exclusive lease while making the next write fail on a real
    // read-only descriptor; no fake I/O interface or recovery repair is used.
    let locked_file = std::mem::replace(&mut control.file, std::fs::File::open(&path).unwrap());
    assert!(matches!(
        control.begin_native_turn_material("r1", input, /*teacher_profile_digest*/ None),
        Err(Error::Io(_))
    ));
    assert_eq!(
        control.native_turn_material("r1"),
        Err(Error::WriterUnavailable)
    );
    assert_eq!(
        control.reserve_native(request("r2"), /*maximum_in_flight*/ 1),
        Err(Error::WriterUnavailable)
    );
    assert_eq!(control.native_record("r1"), Some(&native));
    assert_eq!(native.state, NativeReservationState::Dispatching);
    assert_eq!(native.pre_dispatch_stop, None);
    assert_eq!(native.dispatch_rejection, None);
    assert_eq!(read_locked_journal(&locked_file), original);
    drop(control);
    drop(locked_file);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    assert_eq!(control.native_record("r1"), Some(&native));
    assert_eq!(control.native_turn_material("r1").unwrap(), None);
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn proven_pre_effect_stop_closes_material_space_without_inventing_a_terminal() {
    let path = path("material-abort");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    let (input, permit) = material_input(&mut control);
    control
        .begin_native_turn_material("r1", input, /*teacher_profile_digest*/ None)
        .unwrap();
    control
        .abort_native_before_effect(permit, "owner revoked before physical send".to_string())
        .unwrap();
    let native = control.native_record("r1").unwrap().clone();
    assert_eq!(native.observation, None);
    let completed = control
        .complete_native_turn_material("r1", /*observed*/ None)
        .unwrap();
    assert_eq!(completed.completion.as_ref().unwrap().observed, None);
    assert_eq!(control.native_record("r1"), Some(&native));
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    assert_eq!(
        control.native_turn_material("r1").unwrap(),
        Some(&completed)
    );
    assert_eq!(control.native_record("r1"), Some(&native));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn late_usage_preserves_the_historical_completion_but_not_a_reordered_cut() {
    let path = path("material-late-usage");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    let (input, _permit) = material_input(&mut control);
    control
        .begin_native_turn_material("r1", input, /*teacher_profile_digest*/ None)
        .unwrap();
    material_terminal(&mut control);
    let completed = control
        .complete_native_turn_material("r1", /*observed*/ None)
        .unwrap();
    let historical_native = control.native_record("r1").unwrap().clone();
    let mut late = historical_native.observation.clone().unwrap();
    assert_eq!(late.observed_output_tokens, None);
    late.observed_output_tokens = Some(7);
    control.settle_native("r1", late).unwrap();
    let current_native = control.native_record("r1").unwrap().clone();
    assert!(current_native.revision > historical_native.revision);
    assert_eq!(
        current_native
            .observation
            .as_ref()
            .unwrap()
            .observed_output_tokens,
        Some(7)
    );
    assert_eq!(
        control.native_turn_material("r1").unwrap(),
        Some(&completed)
    );
    let bytes = read_locked_journal(&control.file);
    assert_eq!(
        control
            .complete_native_turn_material("r1", /*observed*/ None)
            .unwrap(),
        completed
    );
    assert_eq!(
        control.complete_native_turn_material(
            "r1",
            Some(NativeTurnObservedMaterialV1 {
                observation_digest: Digest32::of_bytes(b"different claim"),
                terminal_json: "{}".to_string(),
                teacher_message_json: None,
            })
        ),
        Err(Error::Conflict)
    );
    assert_eq!(read_locked_journal(&control.file), bytes);
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    assert_eq!(control.native_record("r1"), Some(&current_native));
    assert_eq!(
        control.native_turn_material("r1").unwrap(),
        Some(&completed)
    );
    assert_eq!(
        control
            .complete_native_turn_material("r1", /*observed*/ None)
            .unwrap(),
        completed
    );
    assert_eq!(read_locked_journal(&control.file), bytes);
    drop(control);

    // The same Complete bytes are invalid after the later native revision.
    // Full replay must validate the historical event cut, not just the schema.
    let text = String::from_utf8(bytes).unwrap();
    let mut reordered = String::new();
    let mut completion = None;
    for line in text.split_inclusive('\n') {
        let is_complete = line
            .strip_prefix("native-turn-material-v1|")
            .map(|json| {
                serde_json::from_str::<serde_json::Value>(json).unwrap()["kind"] == "complete"
            })
            .unwrap_or(false);
        if is_complete {
            assert!(completion.replace(line).is_none());
        } else {
            reordered.push_str(line);
        }
    }
    reordered.push_str(completion.unwrap());
    std::fs::write(&path, &reordered).unwrap();
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 2),
        Err(Error::Conflict)
    ));
    assert_eq!(std::fs::read(&path).unwrap(), reordered.as_bytes());
    std::fs::remove_file(path).unwrap();
}

fn fill_with_native_observations(control: &mut DurableInferenceControl, target_bytes: u64) {
    while control.journal_bytes < target_bytes {
        let mut observed = control
            .native_record("filler")
            .unwrap()
            .observation
            .clone()
            .unwrap();
        observed.observed_output_tokens = Some(observed.observed_output_tokens.unwrap() + 1);
        observed.output.clear();
        let event = Event::Observe {
            protected_output: None,
            request_id: "filler".to_string(),
            output: observed.clone(),
        };
        let overhead = JOURNAL_PREFIX.len() + serde_json::to_string(&event).unwrap().len() + 1;
        let remaining = (target_bytes - control.journal_bytes) as usize;
        assert!(remaining > overhead);
        // Respect the native output's real 1 MiB limit and leave enough room
        // for one more legal event when a final short remainder is needed.
        let maximum_payload = 1024 * 1024;
        let payload_bytes = if remaining <= maximum_payload + overhead {
            remaining - overhead
        } else {
            (remaining - 2 * overhead - 1).min(maximum_payload)
        };
        observed.output = "x".repeat(payload_bytes);
        control.settle_native("filler", observed).unwrap();
        assert_eq!(
            control.file.metadata().unwrap().len(),
            control.journal_bytes
        );
    }
    assert_eq!(control.journal_bytes, target_bytes);
}

fn assert_native_append_keeps_optional_reservations(control: &mut DurableInferenceControl) {
    let previous = control.native_record("filler").unwrap().clone();
    let bytes = control.file.metadata().unwrap().len();
    let mut next = previous.observation.clone().unwrap();
    next.observed_output_tokens = Some(next.observed_output_tokens.unwrap() + 1);
    next.output.clear();
    assert_eq!(
        control.settle_native("filler", next),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.native_record("filler"), Some(&previous));
    assert_eq!(control.file.metadata().unwrap().len(), bytes);
}

#[test]
fn both_optional_reservations_survive_real_journal_capacity_pressure() {
    use crate::durable_control::MAX_JOURNAL_BYTES;
    use crate::durable_control::MAX_JOURNAL_LINE_BYTES;
    use crate::durable_control::capture::MAX_CAPTURE_RESPONSE_BYTES_V1;
    use crate::durable_control::capture::native_capture_request_v1;

    let path = path("material-shared-capacity");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 6).unwrap();
    let (input, _permit) = material_input_with_slots(&mut control, /*maximum_in_flight*/ 4);
    control
        .begin_native_turn_material("r1", input.clone(), /*teacher_profile_digest*/ None)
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
    let mut next_input: serde_json::Value = serde_json::from_str(&input).unwrap();
    next_input["clientUserMessageId"] = serde_json::json!("r3");
    let next_input = next_input.to_string();
    control
        .reserve_native(request("r3"), /*maximum_in_flight*/ 4)
        .unwrap();
    let mut next_dispatch = dispatch();
    next_dispatch.codex_payload_digest =
        Some(Digest32::of_bytes(next_input.as_bytes()).to_string());
    control.dispatch_native("r3", next_dispatch).unwrap();
    let reserved = control
        .reserve_native(request("r4"), /*maximum_in_flight*/ 4)
        .unwrap();

    let response_space = control.capture.pending_response_bytes();
    let material_space = control.material.pending_completion_bytes();
    assert!(response_space > material_space && material_space > 0);
    // Actual valid nonterminal observations fill the file; counters and limits
    // are never replaced. All three active Native records and r1's unknown
    // usage remain funded independently of the Capture and Material reserves.
    let native_space = control.reserved_headroom_bytes;
    let admission_headroom = native_space.max(/*other*/ 2 * MAX_JOURNAL_LINE_BYTES as u64);
    // Omitting either optional reserve would admit this small input; the
    // stronger of the existing admission floor and Native liability remains.
    let admission_boundary =
        MAX_JOURNAL_BYTES - admission_headroom - response_space - 2 * material_space
            + material_space / 2;
    fill_with_native_observations(&mut control, admission_boundary);
    let before = control.file.metadata().unwrap().len();
    assert_eq!(
        control.begin_native_turn_material("r3", next_input, /*teacher_profile_digest*/ None),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.native_turn_material("r3").unwrap(), None);
    assert_eq!(
        control.complete_native_turn_material("r3", /*observed*/ None),
        Err(Error::RequestNotFound)
    );
    assert_eq!(control.file.metadata().unwrap().len(), before);

    let dispatch_boundary = MAX_JOURNAL_BYTES - response_space - material_space - native_space;
    fill_with_native_observations(&mut control, dispatch_boundary);
    let before = control.file.metadata().unwrap().len();
    assert!(before <= MAX_JOURNAL_BYTES - 2 * MAX_JOURNAL_LINE_BYTES as u64);
    assert_eq!(
        control.reserve_native(request("r5"), /*maximum_in_flight*/ 4),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.native_record("r5"), None);
    assert_eq!(control.native_record("r4"), Some(&reserved));
    assert_eq!(control.file.metadata().unwrap().len(), before);
    // The refused new request cannot borrow existing responsibility. r4 may
    // consume only its own already-funded dispatch metadata allowance.
    let dispatched = control.dispatch_native("r4", dispatch()).unwrap();
    assert_eq!(dispatched.state, NativeReservationState::Dispatching);
    assert_eq!(control.capture.pending_response_bytes(), response_space);
    assert_eq!(control.material.pending_completion_bytes(), material_space);
    assert_eq!(control.reserved_headroom_bytes + 32 * 1024, native_space);
    assert!(control.journal_bytes + control.all_reserved_bytes().unwrap() <= MAX_JOURNAL_BYTES);
    let native_space = control.reserved_headroom_bytes;

    fill_with_native_observations(
        &mut control,
        MAX_JOURNAL_BYTES - response_space - material_space - native_space,
    );
    assert_native_append_keeps_optional_reservations(&mut control);
    let response_json =
        serde_json::json!({"response": "x".repeat(MAX_CAPTURE_RESPONSE_BYTES_V1 - 32)}).to_string();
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
        MAX_JOURNAL_BYTES - material_space - native_space,
    );
    assert_native_append_keeps_optional_reservations(&mut control);
    let completed = control
        .complete_native_turn_material("r1", /*observed*/ None)
        .unwrap();
    assert_eq!(control.material.pending_completion_bytes(), 0);
    assert!(control.file.metadata().unwrap().len() <= MAX_JOURNAL_BYTES);
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 6).unwrap();
    assert_eq!(
        control.native_capture_record("r1").unwrap(),
        Some(&response)
    );
    assert_eq!(
        control.native_turn_material("r1").unwrap(),
        Some(&completed)
    );
    assert_eq!(completed.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(
        control.native_record("r1").unwrap().state,
        NativeReservationState::Released
    );
    assert_eq!(
        control.native_record("filler").unwrap().state,
        NativeReservationState::Indeterminate
    );
    assert_eq!(
        control.native_record("r3").unwrap().state,
        NativeReservationState::Dispatching
    );
    assert_eq!(control.native_record("r4").unwrap(), &dispatched);
    assert_eq!(control.native.active_reservations, 3);
    assert_eq!(control.reserved_headroom_bytes, native_space);
    assert!(control.journal_bytes + control.all_reserved_bytes().unwrap() <= MAX_JOURNAL_BYTES);
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn typed_digest_material_round_trips_real_journal_and_rejects_noncanonical_wire() {
    let path = path("material-digest-wire");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    let schema = serde_json::json!({
        "type": "object", "properties": {"action_id": {"type": "string", "enum": ["read", "abstain"]}},
        "required": ["action_id"], "additionalProperties": false,
    });
    let input = serde_json::json!({
        "threadId": "thread-1", "clientUserMessageId": "r1",
        "input": [{"type": "text", "text": "authored correlated material, not live provenance"}],
        "outputSchema": schema,
    })
    .to_string();
    let profile = Digest32::of_parts(&[
        b"hepta.native.teacher-profile.v1\0",
        &serde_json::to_vec(&schema).unwrap(),
    ]);
    control
        .reserve_native(request("r1"), /*maximum_in_flight*/ 1)
        .unwrap();
    let mut bound = dispatch();
    bound.codex_payload_digest = Some(Digest32::of_bytes(input.as_bytes()).to_string());
    control.dispatch_native("r1", bound).unwrap();
    control
        .begin_native_turn_material("r1", input.clone(), Some(profile))
        .unwrap();
    material_terminal(&mut control);
    let native = control.native_record("r1").unwrap().clone();
    let request_digest: Digest32 = native
        .dispatch
        .as_ref()
        .unwrap()
        .codex_request_digest
        .as_ref()
        .unwrap()
        .parse()
        .unwrap();
    let terminal =
        serde_json::json!({"threadId": "thread-1", "turn": {"id": "turn-1"}}).to_string();
    let output = serde_json::to_vec(native.observation.as_ref().unwrap()).unwrap();
    let original = Digest32::of_parts(&[
        b"hepta.native.observed-turn.v1",
        native.request.principal_id.as_bytes(),
        &native.request.worker_generation.to_be_bytes(),
        request_digest.as_array(),
        Digest32::of_bytes(input.as_bytes()).as_array(),
        Digest32::of_bytes(terminal.as_bytes()).as_array(),
        Digest32::of_bytes(&output).as_array(),
    ]);
    let observation_digest = Digest32::of_parts(&[
        b"hepta.native.observed-teacher-turn.v1\0",
        original.as_array(),
        profile.as_array(),
        Digest32::ZERO.as_array(),
    ]);
    let completed = control
        .complete_native_turn_material(
            "r1",
            Some(NativeTurnObservedMaterialV1 {
                observation_digest,
                terminal_json: terminal,
                teacher_message_json: None,
            }),
        )
        .unwrap();
    let wire = serde_json::to_value(&completed).unwrap();
    assert_eq!(wire["input"]["teacher_profile_digest"], profile.to_string());
    assert_eq!(
        wire["completion"]["observed"]["observation_digest"],
        observation_digest.to_string()
    );
    assert_eq!(
        wire["completion"]["native_record_digest"],
        completed
            .completion
            .as_ref()
            .unwrap()
            .native_record_digest
            .to_string()
    );
    let bytes = read_locked_journal(&control.file);
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 2).unwrap();
    assert_eq!(
        reopened.native_turn_material("r1").unwrap(),
        Some(&completed)
    );
    assert_eq!(completed.authority(), AuthorityPosture::DENY_ALL);
    drop(reopened);

    for mutation in 0..3 {
        let changed = String::from_utf8(bytes.clone())
            .unwrap()
            .lines()
            .map(|line| {
                let Some(json) = line.strip_prefix("native-turn-material-v1|") else {
                    return format!("{line}\n");
                };
                let mut value: serde_json::Value = serde_json::from_str(json).unwrap();
                if mutation == 0 && value["kind"] == "input" {
                    let upper = profile.to_string().to_uppercase();
                    assert_ne!(upper, profile.to_string());
                    value["input"]["teacher_profile_digest"] = serde_json::json!(upper);
                }
                if mutation == 1 && value["kind"] == "complete" {
                    value["completion"]["observed"]["observation_digest"] =
                        serde_json::json!(observation_digest.into_array());
                }
                if mutation == 2 && value["kind"] == "complete" {
                    value["completion"]["native_record_digest"] = serde_json::json!("0".repeat(63));
                }
                format!("native-turn-material-v1|{value}\n")
            })
            .collect::<String>();
        std::fs::write(&path, &changed).unwrap();
        assert!(
            DurableInferenceControl::open(&path, /*capacity*/ 2).is_err(),
            "mutation {mutation}"
        );
        assert_eq!(std::fs::read(&path).unwrap(), changed.as_bytes());
    }
    std::fs::remove_file(path).unwrap();
}

// Recovery fixture only: original valid records plus physical empty lines.
// The former admission policy is modelled by the resulting unfunded cut. This
// is not evidence that the old writer produced these exact bytes. Reopening
// must derive every byte count and liability from the real bounded parser.
fn reopen_with_recovery_fixture_padding(
    control: DurableInferenceControl,
    target_bytes: u64,
) -> DurableInferenceControl {
    use std::io::Write;

    let path = control.path.clone();
    let capacity = control.capacity;
    let before_bytes = control.file.metadata().unwrap().len();
    assert_eq!(before_bytes, control.journal_bytes);
    assert!(target_bytes >= before_bytes && target_bytes <= MAX_JOURNAL_BYTES);
    let native = control.native.records.clone();
    let capture = control.native_capture_record("r1").unwrap().cloned();
    let material = control.native_turn_material("r1").unwrap().cloned();
    let native_reserved = control.reserved_headroom_bytes;
    let capture_reserved = control.capture.pending_response_bytes();
    let material_reserved = control.material.pending_completion_bytes();
    drop(control);

    let mut file = std::fs::OpenOptions::new()
        .append(true)
        .open(&path)
        .unwrap();
    let mut remaining = target_bytes - before_bytes;
    if remaining % 2 == 1 {
        file.write_all(b"\n").unwrap();
        remaining -= 1;
    }
    let padding = b"\r\n".repeat(4096);
    while remaining > 0 {
        let amount = usize::try_from(remaining.min(padding.len() as u64)).unwrap();
        file.write_all(&padding[..amount]).unwrap();
        remaining -= amount as u64;
    }
    file.flush().unwrap();
    file.sync_all().unwrap();
    assert_eq!(file.metadata().unwrap().len(), target_bytes);
    drop(file);

    let reopened = DurableInferenceControl::open(&path, capacity).unwrap();
    assert_eq!(reopened.file.metadata().unwrap().len(), target_bytes);
    assert_eq!(reopened.journal_bytes, target_bytes);
    assert_eq!(reopened.native.records, native);
    assert_eq!(
        reopened.native_capture_record("r1").unwrap(),
        capture.as_ref()
    );
    assert_eq!(
        reopened.native_turn_material("r1").unwrap(),
        material.as_ref()
    );
    assert_eq!(reopened.reserved_headroom_bytes, native_reserved);
    assert_eq!(reopened.capture.pending_response_bytes(), capture_reserved);
    assert_eq!(
        reopened.material.pending_completion_bytes(),
        material_reserved
    );
    reopened
}

#[test]
fn unfunded_recovery_preserves_original_optional_reservation_refusals() {
    use crate::durable_control::MAX_JOURNAL_BYTES;
    use crate::durable_control::MAX_JOURNAL_LINE_BYTES;
    use crate::durable_control::capture::MAX_CAPTURE_RESPONSE_BYTES_V1;
    use crate::durable_control::capture::native_capture_request_v1;

    let path = path("material-unfunded-recovery");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 6).unwrap();
    let (input, _permit) = material_input_with_slots(&mut control, /*maximum_in_flight*/ 4);
    control
        .begin_native_turn_material("r1", input.clone(), /*teacher_profile_digest*/ None)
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
    let mut next_input: serde_json::Value = serde_json::from_str(&input).unwrap();
    next_input["clientUserMessageId"] = serde_json::json!("r3");
    let next_input = next_input.to_string();
    control
        .reserve_native(request("r3"), /*maximum_in_flight*/ 4)
        .unwrap();
    let mut next_dispatch = dispatch();
    next_dispatch.codex_payload_digest =
        Some(Digest32::of_bytes(next_input.as_bytes()).to_string());
    control.dispatch_native("r3", next_dispatch).unwrap();
    let reserved = control
        .reserve_native(request("r4"), /*maximum_in_flight*/ 4)
        .unwrap();

    let response_space = control.capture.pending_response_bytes();
    let material_space = control.material.pending_completion_bytes();
    assert!(response_space > material_space && material_space > 0);
    // The recovery fixture retains the original records and adds legal empty
    // lines on disk before reopening. It is not an archive produced by the
    // historical writer. All original capacity refusals remain asserted.
    let admission_boundary =
        MAX_JOURNAL_BYTES - 2 * MAX_JOURNAL_LINE_BYTES as u64 - response_space - 2 * material_space
            + material_space / 2;
    control = reopen_with_recovery_fixture_padding(control, admission_boundary);
    let before = control.file.metadata().unwrap().len();
    assert_eq!(
        control.begin_native_turn_material("r3", next_input, /*teacher_profile_digest*/ None),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.native_turn_material("r3").unwrap(), None);
    assert_eq!(
        control.complete_native_turn_material("r3", /*observed*/ None),
        Err(Error::RequestNotFound)
    );
    assert_eq!(control.file.metadata().unwrap().len(), before);

    let dispatch_boundary = MAX_JOURNAL_BYTES
        - 2 * MAX_JOURNAL_LINE_BYTES as u64
        - (response_space + material_space) / 2;
    control = reopen_with_recovery_fixture_padding(control, dispatch_boundary);
    let before = control.file.metadata().unwrap().len();
    assert!(before <= MAX_JOURNAL_BYTES - 2 * MAX_JOURNAL_LINE_BYTES as u64);
    assert_eq!(
        control.reserve_native(request("r5"), /*maximum_in_flight*/ 4),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(
        control.dispatch_native("r4", dispatch()),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.native_record("r5"), None);
    assert_eq!(control.native_record("r4"), Some(&reserved));
    assert_eq!(control.file.metadata().unwrap().len(), before);

    control = reopen_with_recovery_fixture_padding(
        control,
        MAX_JOURNAL_BYTES - response_space - material_space,
    );
    assert_native_append_keeps_optional_reservations(&mut control);
    let response_json =
        serde_json::json!({"response": "x".repeat(MAX_CAPTURE_RESPONSE_BYTES_V1 - 32)}).to_string();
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
    control = reopen_with_recovery_fixture_padding(control, MAX_JOURNAL_BYTES - material_space);
    assert_native_append_keeps_optional_reservations(&mut control);
    let completed = control
        .complete_native_turn_material("r1", /*observed*/ None)
        .unwrap();
    assert_eq!(control.material.pending_completion_bytes(), 0);
    assert!(control.file.metadata().unwrap().len() <= MAX_JOURNAL_BYTES);
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 6).unwrap();
    assert_eq!(
        control.native_capture_record("r1").unwrap(),
        Some(&response)
    );
    assert_eq!(
        control.native_turn_material("r1").unwrap(),
        Some(&completed)
    );
    assert_eq!(completed.authority(), AuthorityPosture::DENY_ALL);
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn unfunded_dispatch_requires_explicit_maintenance_before_retry() {
    let path = path("unfunded-explicit-maintenance");
    let mut control = DurableInferenceControl::open(&path, 4).unwrap();
    let reserved = control.reserve_native(request("deferred"), 1).unwrap();
    let unfunded_boundary = MAX_JOURNAL_BYTES - control.all_reserved_bytes().unwrap() + 1;
    control = reopen_with_recovery_fixture_padding(control, unfunded_boundary);
    assert!(control.journal_bytes + control.all_reserved_bytes().unwrap() > MAX_JOURNAL_BYTES);
    let before = read_locked_journal(&control.file);
    let absolute_journal = std::fs::canonicalize(&path).unwrap();
    let archive = sibling_directory(&absolute_journal, "archive");
    let checkpoints = sibling_directory(&absolute_journal, "checkpoints");

    assert_eq!(
        control.dispatch_native("deferred", dispatch()),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.native_record("deferred"), Some(&reserved));
    assert_eq!(read_locked_journal(&control.file), before);
    assert_eq!(control.native.checkpoint_generation, 0);
    assert!(!archive.exists());
    assert!(!checkpoints.exists());

    control.compact_native_journal().unwrap();
    assert_eq!(control.native.checkpoint_generation, 1);
    assert!(control.file.metadata().unwrap().len() < unfunded_boundary);
    assert_eq!(control.native_record("deferred"), Some(&reserved));
    let dispatched = control.dispatch_native("deferred", dispatch()).unwrap();
    assert_eq!(dispatched.state, NativeReservationState::Dispatching);
    drop(control);

    let control = DurableInferenceControl::open(&path, 4).unwrap();
    assert_eq!(control.native_record("deferred"), Some(&dispatched));
    assert_eq!(control.native.active_reservations, 1);
    drop(control);
    std::fs::remove_file(path).unwrap();
    std::fs::remove_dir_all(archive).unwrap();
    std::fs::remove_dir_all(checkpoints).unwrap();
}
