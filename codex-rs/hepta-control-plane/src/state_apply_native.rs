use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;

use crate::ControlAction;
use crate::ControlIntent;
use crate::ControlMode;
use crate::ControlReceipt;
use crate::ControlState;
use crate::Error;

const INPUT_BYTES: usize = 288;
const OUTPUT_BYTES: usize = 576;
const WORKSPACE_BYTES: usize = 608;

#[derive(Debug, Eq, PartialEq)]
enum AdmissionError {
    Frame,
    Input,
    Echo,
    Status,
    ErrorPayload,
    ErrorOrder,
    State,
    Receipt,
    Digest,
}

pub(super) fn apply(
    state: &ControlState,
    intent: ControlIntent,
) -> Result<(ControlState, ControlReceipt), Error> {
    let source = encode(state, &intent);
    let mut output = [0; OUTPUT_BYTES];
    let mut workspace = [0; WORKSPACE_BYTES];
    let written = match codex_utils_hia_native::control_state_apply(
        &source,
        &mut output,
        &mut workspace,
    ) {
        Ok(value) => value,
        Err(error) => panic!("Control state native boundary failed: {error:?}"),
    };
    match decode(state, intent, &source, &output, written) {
        Ok(value) => value,
        Err(error) => panic!("Control state native reply rejected: {error:?}"),
    }
}

fn encode(state: &ControlState, intent: &ControlIntent) -> [u8; INPUT_BYTES] {
    let mut source = [0; INPUT_BYTES];
    for (offset, value) in [
        (0, 1),
        (8, state.revision.get()),
        (16, state.authority_epoch),
        (24, mode_code(state.mode)),
        (32, intent.expected_revision.get()),
        (40, intent.expected_authority_epoch),
        (48, action_code(intent.action)),
        (56, intent.operation_id.as_str().len() as u64),
    ] {
        source[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
    }
    source[64..96].copy_from_slice(state.configuration_digest.as_array());
    source[96..128].copy_from_slice(intent.payload_digest.as_array());
    let id = intent.operation_id.as_str().as_bytes();
    source[128..128 + id.len()].copy_from_slice(id);
    source
}

fn word(frame: &[u8], offset: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&frame[offset..offset + 8]);
    u64::from_le_bytes(value)
}

fn mode_code(mode: ControlMode) -> u64 {
    match mode {
        ControlMode::Ready => 0,
        ControlMode::Quarantined => 1,
        ControlMode::Recovering => 2,
        ControlMode::RollbackRequested => 3,
    }
}

fn action_code(action: ControlAction) -> u64 {
    match action {
        ControlAction::Quarantine => 0,
        ControlAction::BeginRecovery => 1,
        ControlAction::RequestRollback => 2,
        ControlAction::MarkReady => 3,
    }
}

fn decode(
    state: &ControlState,
    intent: ControlIntent,
    source: &[u8; INPUT_BYTES],
    reply: &[u8],
    written: u32,
) -> Result<Result<(ControlState, ControlReceipt), Error>, AdmissionError> {
    if written as usize != OUTPUT_BYTES || reply.len() != OUTPUT_BYTES || word(reply, 0) != 1 {
        return Err(AdmissionError::Frame);
    }
    if *source != encode(state, &intent) {
        return Err(AdmissionError::Input);
    }
    if &reply[288..576] != source {
        return Err(AdmissionError::Echo);
    }
    let status = word(reply, 8);
    if status > 7 {
        return Err(AdmissionError::Status);
    }
    // These predicates admit the declared outcome in the original order. They
    // never compute a replacement state, transition, or receipt.
    let admitted_input_transition = matches!(
        (state.mode, intent.action),
        (ControlMode::Ready, ControlAction::Quarantine)
            | (ControlMode::Quarantined, ControlAction::BeginRecovery)
            | (ControlMode::Recovering, ControlAction::MarkReady)
            | (ControlMode::Quarantined, ControlAction::RequestRollback)
            | (ControlMode::Recovering, ControlAction::RequestRollback)
    );
    let valid = [
        !state.configuration_digest.is_zero(),
        !intent.payload_digest.is_zero(),
        state.authority_epoch != 0 && intent.expected_authority_epoch != 0,
        intent.expected_revision == state.revision,
        intent.expected_authority_epoch == state.authority_epoch,
        admitted_input_transition,
        state.revision.get() != u64::MAX,
    ];
    if status != 0 {
        if reply[16..288].iter().any(|byte| *byte != 0) {
            return Err(AdmissionError::ErrorPayload);
        }
        let index = status as usize - 1;
        if !valid[..index].iter().all(|value| *value) || valid[index] {
            return Err(AdmissionError::ErrorOrder);
        }
        return Ok(Err(match status {
            1 => Error::EmptyDigest("configuration"),
            2 => Error::EmptyDigest("intent payload"),
            3 => Error::ZeroAuthorityEpoch,
            4 => Error::StaleRevision,
            5 => Error::StaleAuthorityEpoch,
            6 => Error::InvalidTransition,
            7 => Error::RevisionOverflow,
            _ => return Err(AdmissionError::Status),
        }));
    }
    if !valid.iter().all(|value| *value) {
        return Err(AdmissionError::ErrorOrder);
    }
    let next_mode = match word(reply, 32) {
        0 => ControlMode::Ready,
        1 => ControlMode::Quarantined,
        2 => ControlMode::Recovering,
        3 => ControlMode::RollbackRequested,
        _ => return Err(AdmissionError::State),
    };
    let admitted_transition = matches!(
        (state.mode, intent.action, next_mode),
        (ControlMode::Ready, ControlAction::Quarantine, ControlMode::Quarantined)
            | (
                ControlMode::Quarantined,
                ControlAction::BeginRecovery,
                ControlMode::Recovering
            )
            | (ControlMode::Recovering, ControlAction::MarkReady, ControlMode::Ready)
            | (
                ControlMode::Quarantined,
                ControlAction::RequestRollback,
                ControlMode::RollbackRequested
            )
            | (
                ControlMode::Recovering,
                ControlAction::RequestRollback,
                ControlMode::RollbackRequested
            )
    );
    let next_value = word(reply, 16);
    if !admitted_transition
        || next_value.checked_sub(1) != Some(state.revision.get())
        || word(reply, 24) != state.authority_epoch
        || &reply[112..144] != state.configuration_digest.as_array()
    {
        return Err(AdmissionError::State);
    }
    let id = intent.operation_id.as_str().as_bytes();
    if word(reply, 40) != state.revision.get()
        || word(reply, 48) != next_value
        || word(reply, 56) != mode_code(next_mode)
        || word(reply, 64) != 0
        || word(reply, 72) != 0
        || word(reply, 144) != id.len() as u64
        || &reply[152..152 + id.len()] != id
        || reply[152 + id.len()..288].iter().any(|byte| *byte != 0)
    {
        return Err(AdmissionError::Receipt);
    }
    let mut digest = [0; 32];
    digest.copy_from_slice(&reply[80..112]);
    let native_digest = Digest32::from_array(digest);
    // The digest is computed by HIA. This independent standard hash only
    // rejects a corrupt reply; its result is never substituted for that reply.
    let mut preimage = [0; 103];
    preimage[..22].copy_from_slice(b"hepta.control.state.v1");
    preimage[22..30].copy_from_slice(&next_value.to_be_bytes());
    preimage[30..38].copy_from_slice(&state.authority_epoch.to_be_bytes());
    preimage[38] = mode_code(next_mode) as u8;
    preimage[39..71].copy_from_slice(state.configuration_digest.as_array());
    preimage[71..103].copy_from_slice(intent.payload_digest.as_array());
    if Digest32::of_bytes(&preimage) != native_digest {
        return Err(AdmissionError::Digest);
    }
    let next_revision = Revision::new(next_value).map_err(|_| AdmissionError::State)?;
    let next = ControlState {
        revision: next_revision,
        authority_epoch: state.authority_epoch,
        mode: next_mode,
        configuration_digest: state.configuration_digest,
    };
    let receipt = ControlReceipt {
        operation_id: intent.operation_id,
        previous_revision: state.revision,
        next_revision,
        mode: next_mode,
        state_digest: native_digest,
        authority: AuthorityPosture::DENY_ALL,
    };
    Ok(Ok((next, receipt)))
}

#[cfg(test)]
#[path = "state_apply_native_tests.rs"]
mod tests;
