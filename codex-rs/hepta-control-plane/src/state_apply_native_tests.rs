use super::*;
use pretty_assertions::assert_eq;

mod original {
    use crate::ControlAction;
    use crate::ControlIntent;
    use crate::ControlMode;
    use crate::ControlReceipt;
    use crate::ControlState;
    use crate::Error;
    use codex_hepta_types::AuthorityPosture;
    use codex_hepta_types::Digest32;
    include!("../../../hia/tests/fixtures/control_state_apply/slices/original_apply.rs.txt");
    include!("../../../hia/tests/fixtures/control_state_apply/slices/original_transition.rs.txt");
    include!("../../../hia/tests/fixtures/control_state_apply/slices/original_digest_state.rs.txt");
}

fn must<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture must be valid: {error:?}"),
    }
}

fn fixture(mode: ControlMode, action: ControlAction) -> (ControlState, ControlIntent) {
    let state = ControlState {
        revision: must(Revision::new(/*value*/ 1)),
        authority_epoch: 7,
        mode,
        configuration_digest: Digest32::of_bytes(b"configuration"),
    };
    let intent = ControlIntent {
        operation_id: must(codex_hepta_types::StableId::new("operation:1")),
        expected_revision: state.revision,
        expected_authority_epoch: state.authority_epoch,
        action,
        payload_digest: Digest32::of_bytes(b"payload"),
    };
    (state, intent)
}

fn native_reply(
    state: &ControlState,
    intent: &ControlIntent,
) -> ([u8; INPUT_BYTES], [u8; OUTPUT_BYTES]) {
    let source = encode(state, intent);
    let mut reply = [0; OUTPUT_BYTES];
    let mut workspace = [0; WORKSPACE_BYTES];
    let written = must(codex_utils_hia_native::control_state_apply(
        &source,
        &mut reply,
        &mut workspace,
    ));
    assert_eq!(written as usize, OUTPUT_BYTES);
    (source, reply)
}

fn set_word(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn complete_native_result_matches_frozen_original_for_all_transitions() {
    for mode in [
        ControlMode::Ready,
        ControlMode::Quarantined,
        ControlMode::Recovering,
        ControlMode::RollbackRequested,
    ] {
        for action in [
            ControlAction::Quarantine,
            ControlAction::BeginRecovery,
            ControlAction::RequestRollback,
            ControlAction::MarkReady,
        ] {
            let (state, intent) = fixture(mode, action);
            let before = state.clone();
            assert_eq!(
                apply(&state, intent.clone()),
                original::apply(&state, intent)
            );
            assert_eq!(state, before);
        }
    }
}

#[test]
fn complete_native_result_preserves_first_error_and_full_width_boundaries() {
    let (state, intent) = fixture(ControlMode::Ready, ControlAction::Quarantine);
    let mut cases = Vec::new();
    for fault in 1_u32..=7 {
        let mut state = state.clone();
        let mut intent = intent.clone();
        match fault {
            1 => {
                state.configuration_digest = Digest32::ZERO;
                intent.payload_digest = Digest32::ZERO;
                state.authority_epoch = 0;
            }
            2 => {
                intent.payload_digest = Digest32::ZERO;
                state.authority_epoch = 0;
                intent.expected_revision = must(Revision::new(/*value*/ 2));
            }
            3 => {
                state.authority_epoch = 0;
                intent.expected_authority_epoch = 0;
                intent.expected_revision = must(Revision::new(/*value*/ 2));
            }
            4 => {
                intent.expected_revision = must(Revision::new(/*value*/ 2));
                intent.expected_authority_epoch += 1;
            }
            5 => {
                intent.expected_authority_epoch += 1;
                intent.action = ControlAction::MarkReady;
            }
            6 => {
                state.revision = must(Revision::new(u64::MAX));
                intent.expected_revision = state.revision;
                intent.action = ControlAction::MarkReady;
            }
            7 => {
                state.revision = must(Revision::new(u64::MAX));
                intent.expected_revision = state.revision;
            }
            _ => panic!("bounded fault"),
        }
        cases.push((state, intent));
    }
    let mut wide_state = state;
    let mut wide_intent = intent;
    wide_state.revision = must(Revision::new(u64::MAX - 1));
    wide_state.authority_epoch = u64::MAX;
    wide_intent.expected_revision = wide_state.revision;
    wide_intent.expected_authority_epoch = wide_state.authority_epoch;
    wide_intent.operation_id = must(codex_hepta_types::StableId::new("a".repeat(128)));
    cases.push((wide_state, wide_intent));
    for (state, intent) in cases {
        assert_eq!(
            apply(&state, intent.clone()),
            original::apply(&state, intent)
        );
    }
}

#[test]
fn native_digest_pollution_is_rejected_without_a_host_replacement() {
    let (state, intent) = fixture(ControlMode::Ready, ControlAction::Quarantine);
    let (source, reply) = native_reply(&state, &intent);
    assert_eq!(
        decode(&state, intent.clone(), &source, &reply, OUTPUT_BYTES as u32),
        Ok(original::apply(&state, intent.clone()))
    );
    for offset in 80..112 {
        let mut changed = reply;
        changed[offset] ^= 1;
        assert_eq!(
            decode(
                &state,
                intent.clone(),
                &source,
                &changed,
                OUTPUT_BYTES as u32
            ),
            Err(AdmissionError::Digest)
        );
    }
}

#[test]
fn coordinated_state_and_receipt_change_cannot_change_the_input_transition() {
    let (state, intent) = fixture(ControlMode::Ready, ControlAction::Quarantine);
    let (source, mut reply) = native_reply(&state, &intent);
    let mut other_state = state.clone();
    other_state.mode = ControlMode::Quarantined;
    let mut other_intent = intent.clone();
    other_intent.action = ControlAction::BeginRecovery;
    let (_, other_receipt) = must(original::apply(&other_state, other_intent));
    set_word(&mut reply, /*offset*/ 32, /*value*/ 2);
    set_word(&mut reply, /*offset*/ 56, /*value*/ 2);
    reply[80..112].copy_from_slice(other_receipt.state_digest.as_array());
    assert_eq!(
        decode(&state, intent, &source, &reply, OUTPUT_BYTES as u32),
        Err(AdmissionError::State)
    );
}

#[test]
fn semantic_error_requires_the_first_original_failure_and_zero_payload() {
    let (mut state, mut intent) = fixture(ControlMode::Ready, ControlAction::Quarantine);
    state.configuration_digest = Digest32::ZERO;
    intent.payload_digest = Digest32::ZERO;
    state.authority_epoch = 0;
    let (source, reply) = native_reply(&state, &intent);
    assert_eq!(
        decode(&state, intent.clone(), &source, &reply, OUTPUT_BYTES as u32),
        Ok(Err(Error::EmptyDigest("configuration")))
    );
    let mut later = reply;
    set_word(&mut later, /*offset*/ 8, /*value*/ 2);
    assert_eq!(
        decode(&state, intent.clone(), &source, &later, OUTPUT_BYTES as u32),
        Err(AdmissionError::ErrorOrder)
    );
    let mut payload = reply;
    payload[80] = 1;
    assert_eq!(
        decode(&state, intent, &source, &payload, OUTPUT_BYTES as u32),
        Err(AdmissionError::ErrorPayload)
    );
}

#[test]
fn every_reply_field_and_complete_request_echo_are_admitted_before_publication() {
    let (state, intent) = fixture(ControlMode::Ready, ControlAction::Quarantine);
    let (source, reply) = native_reply(&state, &intent);
    for offset in [
        0, 8, 16, 24, 32, 40, 48, 56, 64, 72, 112, 144, 152, 279, 280, 288, 575,
    ] {
        let mut changed = reply;
        changed[offset] ^= 1;
        assert!(
            decode(
                &state,
                intent.clone(),
                &source,
                &changed,
                OUTPUT_BYTES as u32
            )
            .is_err()
        );
    }
    for status in 1_u64..=7 {
        let mut changed = reply;
        changed[16..288].fill(0);
        set_word(&mut changed, /*offset*/ 8, status);
        assert_eq!(
            decode(
                &state,
                intent.clone(),
                &source,
                &changed,
                OUTPUT_BYTES as u32
            ),
            Err(AdmissionError::ErrorOrder)
        );
    }
    let mut changed_source = source;
    changed_source[16] ^= 1;
    let mut changed_reply = reply;
    changed_reply[288..576].copy_from_slice(&changed_source);
    assert_eq!(
        decode(
            &state,
            intent.clone(),
            &changed_source,
            &changed_reply,
            OUTPUT_BYTES as u32
        ),
        Err(AdmissionError::Input)
    );
    assert_eq!(
        decode(
            &state,
            intent.clone(),
            &source,
            &reply[..575],
            OUTPUT_BYTES as u32
        ),
        Err(AdmissionError::Frame)
    );
    assert_eq!(
        decode(&state, intent, &source, &reply, /*written*/ 575),
        Err(AdmissionError::Frame)
    );
}
