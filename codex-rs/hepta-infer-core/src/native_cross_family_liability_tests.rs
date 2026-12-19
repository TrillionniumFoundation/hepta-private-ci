//! Existing obligations in a historical native-overcommitted WAL remain payable.
//! The fixture writes original event bytes only while its private owner is closed.
use super::*;
use crate::durable_control::MAX_JOURNAL_LINE_BYTES;
use crate::durable_control::capture::MAX_CAPTURE_RESPONSE_BYTES_V1;
use crate::durable_control::capture::NativeCaptureRequestV1;
use crate::durable_control::capture::native_capture_request_v1;
use crate::durable_control::generation::GenerationBindingV1;
use crate::durable_control::generation::MAX_GENERATION_RESULT_BYTES;
use std::io::Write;

struct HistoricalFixture {
    path: PathBuf,
    capture: NativeCaptureRequestV1,
    generation: GenerationBindingV1,
    next_material: String,
}

fn liabilities(control: &DurableInferenceControl) -> [u64; 4] {
    [
        control.capture.pending_response_bytes(),
        control.material.pending_completion_bytes(),
        control.generation.reserved_bytes().unwrap(),
        control.native.required_headroom_bytes().unwrap(),
    ]
}

fn generation_binding(id: &str, payload: &[u8]) -> GenerationBindingV1 {
    GenerationBindingV1 {
        request_id: id.to_string(),
        principal_id: "fixture-user".to_string(),
        worker_generation: 1,
        manifest_digest: Digest32::of_bytes(b"manifest").into_array(),
        request_digest: Digest32::of_bytes(id.as_bytes()).into_array(),
        predecessor_digest: Digest32::of_bytes(b"predecessor").into_array(),
        payload_digest: Digest32::of_bytes(payload).into_array(),
        payload_bytes: payload.len() as u32,
        result_limit_bytes: MAX_GENERATION_RESULT_BYTES as u32,
        deadline_micros: 100,
    }
}

fn capture_request(control: &DurableInferenceControl, id: &str) -> NativeCaptureRequestV1 {
    native_capture_request_v1(
        control.native_record(id).unwrap(),
        Digest32::of_bytes(b"ledger"),
        Digest32::of_bytes(b"observer"),
        Digest32::of_bytes(b"predecessor"),
        "{}".to_string(),
    )
    .unwrap()
}

fn historical_fixture(label: &str) -> HistoricalFixture {
    let path = path(label);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).unwrap();
    let (input, _permit) = material_input_with_slots(&mut control, /*maximum_in_flight*/ 16);
    control
        .begin_native_turn_material("r1", input.clone(), /*teacher_profile_digest*/ None)
        .unwrap();
    control.native_started("r1", "turn-1".into()).unwrap();
    let mut terminal = output(NativeRunStatus::Completed, Some(7));
    terminal.owner_authority = NativeOwnerAuthority::ObservedReady;
    control.settle_native("r1", terminal.clone()).unwrap();
    let capture = capture_request(&control, "r1");
    control.begin_native_capture(capture.clone()).unwrap();

    // A second genuine terminal can request a new capture, while r3 has a
    // dispatch-bound input eligible for a new material obligation.
    control
        .reserve_native(request("r2"), /*maximum_in_flight*/ 16)
        .unwrap();
    control.dispatch_native("r2", dispatch()).unwrap();
    control.native_started("r2", "turn-1".into()).unwrap();
    control.settle_native("r2", terminal).unwrap();
    let mut next_material: serde_json::Value = serde_json::from_str(&input).unwrap();
    next_material["clientUserMessageId"] = serde_json::json!("r3");
    let next_material = next_material.to_string();
    control
        .reserve_native(request("r3"), /*maximum_in_flight*/ 16)
        .unwrap();
    let mut next_dispatch = dispatch();
    next_dispatch.codex_payload_digest =
        Some(Digest32::of_bytes(next_material.as_bytes()).to_string());
    control.dispatch_native("r3", next_dispatch).unwrap();

    let payload = b"original same-owner generation";
    let generation = generation_binding("generation", payload);
    let (_, mut token) = control
        .admit_generation(/*now_micros*/ 10, generation.clone(), payload)
        .unwrap();
    control
        .dispatch_generation(/*now_micros*/ 11, &mut token)
        .unwrap();
    assert!(token.is_none());
    drop(control);

    // These original Reserve events predate per-native accounting. Reopen must
    // retain them, not turn their absence of a new reserve into a new admission.
    let mut file = std::fs::OpenOptions::new()
        .append(/*append*/ true)
        .open(&path)
        .unwrap();
    for index in 0..12 {
        let event = Event::Reserve {
            request: request(&format!("old-{index}")),
            maximum_in_flight: 16,
        };
        writeln!(
            file,
            "{JOURNAL_PREFIX}{}",
            serde_json::to_string(&event).unwrap()
        )
        .unwrap();
    }
    file.sync_all().unwrap();
    drop(file);
    HistoricalFixture {
        path,
        capture,
        generation,
        next_material,
    }
}

fn assert_paid_by_one_family(
    control: &DurableInferenceControl,
    before: [u64; 4],
    before_bytes: u64,
    family: usize,
) {
    let after = liabilities(control);
    let bytes = control.file.metadata().unwrap().len();
    assert_eq!(control.journal_bytes, bytes);
    assert!(bytes > before_bytes);
    for index in 0..4 {
        if index == family {
            assert!(after[index] < before[index]);
            assert!(bytes - before_bytes <= before[index] - after[index]);
        } else {
            assert_eq!(after[index], before[index]);
        }
    }
    assert!(bytes + after[0] + after[1] + after[2] <= MAX_JOURNAL_BYTES);
    assert_eq!(control.native.checkpoint_generation, 0);
    assert!(!control.poisoned);
}

fn cold_reopen(control: DurableInferenceControl) -> DurableInferenceControl {
    let path = control.path.clone();
    let expected_liabilities = liabilities(&control);
    let bytes = control.journal_bytes;
    let native = control.native.records.clone();
    let capture = control.capture.records.clone();
    let material = control.material.records.clone();
    let generation = control.generation.records.clone();
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 32).unwrap();
    assert_eq!(liabilities(&reopened), expected_liabilities);
    assert_eq!(reopened.journal_bytes, bytes);
    assert_eq!(reopened.file.metadata().unwrap().len(), bytes);
    assert_eq!(reopened.native.records, native);
    assert_eq!(reopened.capture.records, capture);
    assert_eq!(reopened.material.records, material);
    assert_eq!(reopened.generation.records, generation);
    assert_eq!(reopened.native.checkpoint_generation, 0);
    reopened
}

#[test]
fn historical_native_overcommit_preserves_each_existing_family_and_rejects_admission() {
    let fixture = historical_fixture("old-cross-family-release");
    let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 32).unwrap();
    let initial = liabilities(&control);
    assert!(initial[..3].iter().all(|bytes| *bytes > 0));
    assert!(initial[3] > MAX_JOURNAL_BYTES);
    let native = control.native.records.clone();
    let original = owned_journal_bytes(&mut control.file).unwrap();
    let new_capture = capture_request(&control, "r2");
    let payload = b"new generation must not borrow";
    let new_generation = generation_binding("new-generation", payload);
    assert_eq!(
        control.reserve_native(request("new-native"), /*maximum_in_flight*/ 16),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(
        control.begin_native_capture(new_capture),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(
        control.begin_native_turn_material(
            "r3",
            fixture.next_material,
            /*teacher_profile_digest*/ None,
        ),
        Err(Error::CapacityExceeded)
    );
    assert!(matches!(
        control.admit_generation(/*now_micros*/ 12, new_generation.clone(), payload),
        Err(Error::CapacityExceeded)
    ));
    assert_eq!(control.native_record("new-native"), None);
    assert_eq!(control.native_capture_record("r2").unwrap(), None);
    assert_eq!(control.native_turn_material("r3").unwrap(), None);
    assert_eq!(control.generation_record(&new_generation).unwrap(), None);
    assert_eq!(liabilities(&control), initial);
    assert_eq!(control.native.records, native);
    assert_eq!(owned_journal_bytes(&mut control.file).unwrap(), original);
    assert!(!control.poisoned);

    let before = liabilities(&control);
    let bytes = control.journal_bytes;
    let cancelled = control.cancel_generation(&fixture.generation).unwrap();
    assert!(cancelled.cancel_requested);
    assert!(cancelled.result.is_none());
    assert_paid_by_one_family(&control, before, bytes, /*family*/ 2);
    control = cold_reopen(control);

    let before = liabilities(&control);
    let bytes = control.journal_bytes;
    let response_json = serde_json::json!({
        "response": "x".repeat(MAX_CAPTURE_RESPONSE_BYTES_V1 - 32),
    })
    .to_string();
    let response = control
        .record_native_capture_response(
            "r1",
            &fixture.capture.attempt_id,
            &fixture.capture.request_digest,
            response_json,
        )
        .unwrap();
    assert!(response.response.is_some());
    assert_paid_by_one_family(&control, before, bytes, /*family*/ 0);
    control = cold_reopen(control);

    let before = liabilities(&control);
    let bytes = control.journal_bytes;
    let material = control
        .complete_native_turn_material("r1", /*observed*/ None)
        .unwrap();
    assert_eq!(material.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(material.completion.as_ref().unwrap().observed, None);
    assert_paid_by_one_family(&control, before, bytes, /*family*/ 1);
    control = cold_reopen(control);

    let before = liabilities(&control);
    let bytes = control.journal_bytes;
    let result = control
        .settle_generation(&fixture.generation, vec![255; MAX_GENERATION_RESULT_BYTES])
        .unwrap();
    assert_eq!(
        result.result.as_ref().unwrap().bytes,
        vec![255; MAX_GENERATION_RESULT_BYTES]
    );
    assert!(result.cancel_requested);
    assert_paid_by_one_family(&control, before, bytes, /*family*/ 2);
    control = cold_reopen(control);
    assert_eq!(liabilities(&control), [0, 0, 0, initial[3]]);
    assert_eq!(control.native.records, native);
    assert_eq!(
        control.native_capture_record("r1").unwrap(),
        Some(&response)
    );
    assert_eq!(control.native_turn_material("r1").unwrap(), Some(&material));
    assert_eq!(
        control.generation_record(&fixture.generation).unwrap(),
        Some(&result)
    );
    let bytes = owned_journal_bytes(&mut control.file).unwrap();
    assert_eq!(
        control.reserve_native(request("still-new"), /*maximum_in_flight*/ 16),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.native_record("still-new"), None);
    assert_eq!(owned_journal_bytes(&mut control.file).unwrap(), bytes);
    drop(control);
    std::fs::remove_file(fixture.path).unwrap();
}

#[test]
fn historical_fallback_requires_paid_bytes_without_cross_family_growth() {
    let fixture = historical_fixture("old-cross-family-no-borrow");
    let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 32).unwrap();
    let original = owned_journal_bytes(&mut control.file).unwrap();
    let current = liabilities(&control);
    let event = Event::Stop {
        request_id: "old-0".into(),
        reason: "original already-owned stop".into(),
    };
    let encoded = format!(
        "{JOURNAL_PREFIX}{}\n",
        serde_json::to_string(&event).unwrap()
    );
    let needed = encoded.len() as u64;
    assert!(current.iter().all(|value| *value > 2 * needed));
    let fits = |next: [u64; 4]| {
        control
            .append_fits_with_liabilities(&encoded, next[0], next[1], next[2], next[3])
            .unwrap()
    };
    assert!(!fits(current));
    for family in 0..4 {
        let mut exact = current;
        exact[family] -= needed;
        assert!(fits(exact), "family {family} may pay its exact append");
        exact[family] += 1;
        assert!(!fits(exact), "one byte of unreserved growth is refused");
        for borrower in 0..4 {
            if borrower == family {
                continue;
            }
            let mut borrowed = current;
            borrowed[family] -= 2 * needed;
            borrowed[borrower] += 1;
            assert!(
                !fits(borrowed),
                "family {borrower} cannot borrow from {family}"
            );
        }
    }
    assert_eq!(liabilities(&control), current);
    assert_eq!(owned_journal_bytes(&mut control.file).unwrap(), original);
    drop(control);
    std::fs::remove_file(fixture.path).unwrap();
}

#[test]
fn historical_native_dispatch_cannot_consume_other_families_physical_space() {
    let fixture = historical_fixture("old-cross-family-physical-boundary");
    let control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 32).unwrap();
    let initial = liabilities(&control);
    let target = MAX_JOURNAL_BYTES - initial[0] - initial[1] - initial[2];
    let mut remaining = target - control.journal_bytes;
    let event = Event::Observe {
        request_id: "r2".into(),
        output: control
            .native_record("r2")
            .unwrap()
            .observation
            .clone()
            .unwrap(),
        protected_output: None,
    };
    let prefix = format!("{JOURNAL_PREFIX}{}", serde_json::to_string(&event).unwrap());
    let minimum = prefix.len() + 1;
    assert!(remaining > MAX_JOURNAL_LINE_BYTES as u64);
    drop(control);
    let mut file = std::fs::OpenOptions::new()
        .append(/*append*/ true)
        .open(&fixture.path)
        .unwrap();
    // Replay-valid original observations plus JSON whitespace make real bounded
    // historical bytes, without mutating counters or running millions of lines.
    while remaining > 0 {
        let mut length = remaining.min(MAX_JOURNAL_LINE_BYTES as u64) as usize;
        if remaining > length as u64 && remaining - (length as u64) < minimum as u64 {
            length -= minimum;
        }
        assert!(length >= minimum);
        let mut line = vec![b' '; length];
        line[..prefix.len()].copy_from_slice(prefix.as_bytes());
        line[length - 1] = b'\n';
        file.write_all(&line).unwrap();
        remaining -= length as u64;
    }
    file.sync_all().unwrap();
    assert_eq!(file.metadata().unwrap().len(), target);
    drop(file);
    let mut control = DurableInferenceControl::open(&fixture.path, /*capacity*/ 32).unwrap();
    assert_eq!(control.journal_bytes, target);
    assert_eq!(liabilities(&control), initial);
    let before = owned_journal_bytes(&mut control.file).unwrap();
    let reserved = control.native_record("old-0").unwrap().clone();
    assert_eq!(
        control.dispatch_native("old-0", dispatch()),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.native_record("old-0"), Some(&reserved));
    assert_eq!(liabilities(&control), initial);
    assert_eq!(owned_journal_bytes(&mut control.file).unwrap(), before);
    assert!(!control.poisoned);

    // The already-promised response consumes only its own reserve. Its unused
    // encoding allowance then leaves real physical room for native dispatch.
    let before_bytes = control.journal_bytes;
    control
        .record_native_capture_response(
            "r1",
            &fixture.capture.attempt_id,
            &fixture.capture.request_digest,
            "{}".into(),
        )
        .unwrap();
    assert_paid_by_one_family(&control, initial, before_bytes, /*family*/ 0);
    let before = liabilities(&control);
    let before_bytes = control.journal_bytes;
    let dispatched = control.dispatch_native("old-0", dispatch()).unwrap();
    assert_eq!(dispatched.state, NativeReservationState::Dispatching);
    assert_paid_by_one_family(&control, before, before_bytes, /*family*/ 3);
    let control = cold_reopen(control);
    assert_eq!(control.native_record("old-0"), Some(&dispatched));
    assert_eq!(control.material.pending_completion_bytes(), initial[1]);
    assert_eq!(control.generation.reserved_bytes().unwrap(), initial[2]);
    drop(control);
    std::fs::remove_file(fixture.path).unwrap();
}
