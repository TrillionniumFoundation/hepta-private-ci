//! Complete request binding and legal effect validation for the native reply.

use super::Action;
use super::Evidence;
use super::Observation;
use super::Phase;
use super::Reply;
use super::WrappedFields;

pub(super) const SOURCE_BYTES: usize = 192;
pub(super) const RESULT_BYTES: usize = 224;

pub(super) fn encode(
    phase: Phase,
    observation: Observation,
    evidence: Evidence,
    wrapped: Option<WrappedFields<'_>>,
) -> [u8; SOURCE_BYTES] {
    let mut source = [0_u8; SOURCE_BYTES];
    let mut words = [0_u64; 8];
    words[..4].copy_from_slice(&[
        1,
        phase as u64,
        observation as u64,
        u64::from(evidence.input) | (u64::from(evidence.pending_send) << 1),
    ]);
    if let Some(fields) = wrapped {
        words[4] = u64::from(fields.status.is_some())
            | (u64::from(fields.error) << 1)
            | (u64::from(fields.code.is_some()) << 2);
        words[5] = u64::from(fields.status.unwrap_or_default());
        words[6] = fields.kind.len() as u64;
        words[7] = fields.code.map_or(/*default*/ 0, str::len) as u64;
        let kind = fields.kind.as_bytes();
        let code = fields.code.unwrap_or_default().as_bytes();
        let kind_count = kind.len().min(48);
        let code_count = code.len().min(48);
        source[64..64 + kind_count].copy_from_slice(&kind[..kind_count]);
        source[112..112 + code_count].copy_from_slice(&code[..code_count]);
    }
    for (bytes, value) in source.chunks_exact_mut(8).zip(words) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    source
}

unsafe extern "C" {
    fn codex_hia_responses_websocket_state(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_capacity: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

pub(super) fn call(
    phase: Phase,
    observation: Observation,
    evidence: Evidence,
    wrapped: Option<WrappedFields<'_>>,
) -> Result<Reply, &'static str> {
    if wrapped.is_some() != (observation == Observation::WrappedDecoded) {
        return Err("websocket observation contradicts its wrapped payload ownership");
    }
    let source = encode(phase, observation, evidence, wrapped);
    let mut output = [0_u8; RESULT_BYTES];
    let mut workspace = [];
    // SAFETY: the separate live arrays cover all advertised bytes. The
    // synchronous entry retains no pointers, checks the whole request before
    // writing, and never uses workspace.
    let returned = unsafe {
        codex_hia_responses_websocket_state(
            source.as_ptr(),
            source.len() as u64,
            output.as_mut_ptr(),
            output.len() as u64,
            workspace.as_mut_ptr(),
            workspace.len() as u64,
        )
    };
    decode(phase, observation, &source, returned, &output)
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, &'static str> {
    let part = bytes
        .get(offset..offset + 8)
        .ok_or("incomplete websocket reply word")?;
    let mut value = [0_u8; 8];
    value.copy_from_slice(part);
    Ok(u64::from_le_bytes(value))
}

fn exact_prefix(
    source: &[u8; SOURCE_BYTES],
    length_offset: usize,
    prefix_offset: usize,
    expected: &str,
) -> bool {
    word(source, length_offset) == Ok(expected.len() as u64)
        && source[prefix_offset..prefix_offset + expected.len()] == *expected.as_bytes()
}

fn canonical(
    phase: Phase,
    observation: Observation,
    source: &[u8; SOURCE_BYTES],
) -> Result<(), &'static str> {
    let expected_evidence = u64::from(observation.has_input()) | (u64::from(phase.pending()) << 1);
    if word(source, /*offset*/ 0)? != 1
        || word(source, /*offset*/ 8)? != phase as u64
        || word(source, /*offset*/ 16)? != observation as u64
        || word(source, /*offset*/ 24)? != expected_evidence
        || source[160..].iter().any(|byte| *byte != 0)
    {
        return Err("native websocket request contradicts its phase or payload evidence");
    }
    if observation != Observation::WrappedDecoded {
        if source[32..160].iter().any(|byte| *byte != 0) {
            return Err("unexpected wrapped-error operands");
        }
        return Ok(());
    }
    let flags = word(source, /*offset*/ 32)?;
    let status = word(source, /*offset*/ 40)?;
    let kind_length = word(source, /*offset*/ 48)?;
    let code_length = word(source, /*offset*/ 56)?;
    if flags > 7
        || status > u64::from(u16::MAX)
        || (flags & 1 == 0 && status != 0)
        || (flags & 4 != 0 && flags & 2 == 0)
        || (flags & 4 == 0 && code_length != 0)
        || source[64..112]
            .iter()
            .enumerate()
            .any(|(index, byte)| index as u64 >= kind_length && *byte != 0)
        || source[112..160]
            .iter()
            .enumerate()
            .any(|(index, byte)| index as u64 >= code_length && *byte != 0)
    {
        return Err("noncanonical wrapped-error operands");
    }
    Ok(())
}

fn wrapped_action_allowed(
    source: &[u8; SOURCE_BYTES],
    action: Action,
) -> Result<bool, &'static str> {
    let error = exact_prefix(
        source, /*length_offset*/ 48, /*prefix_offset*/ 64, "error",
    );
    let flags = word(source, /*offset*/ 32)?;
    let status = word(source, /*offset*/ 40)?;
    let limit = flags & 4 != 0
        && exact_prefix(
            source,
            /*length_offset*/ 56,
            /*prefix_offset*/ 112,
            super::super::WEBSOCKET_CONNECTION_LIMIT_REACHED_CODE,
        );
    let previous = flags & 4 != 0
        && exact_prefix(
            source,
            /*length_offset*/ 56,
            /*prefix_offset*/ 112,
            super::super::PREVIOUS_RESPONSE_NOT_FOUND_CODE,
        );
    let http = flags & 1 != 0 && (100..=999).contains(&status) && !(200..=299).contains(&status);
    // These predicates only validate the returned command's operands. They
    // never replace a refused command or select a fallback effect.
    Ok(match action {
        Action::DecodeResponse => !error || (!limit && !previous && !http),
        Action::WrappedRetryConnectionLimit => error && limit,
        Action::WrappedRetryPreviousNotFound => error && previous && !limit,
        Action::WrappedHttp => error && !limit && !previous && http,
        _ => false,
    })
}

pub(super) fn decode(
    phase: Phase,
    observation: Observation,
    source: &[u8; SOURCE_BYTES],
    returned: u64,
    output: &[u8],
) -> Result<Reply, &'static str> {
    if returned != RESULT_BYTES as u64 || output.len() != RESULT_BYTES {
        return Err("native websocket state refused or returned an invalid extent");
    }
    if output[..SOURCE_BYTES] != source[..] || word(output, /*offset*/ 216)? != 0 {
        return Err("native websocket reply does not bind the complete request");
    }
    canonical(phase, observation, source)?;
    let action = match word(output, /*offset*/ 192)? {
        0 => Action::SendRequest,
        1 => Action::PollNext,
        2 => Action::ProcessText,
        3 => Action::DecodeResponse,
        4 => Action::ProcessFrame,
        5 => Action::ReturnError,
        6 => Action::ReturnMissingCompleted,
        7 => Action::ReturnBinary,
        8 => Action::ReturnClose,
        9 => Action::WrappedRetryConnectionLimit,
        10 => Action::WrappedRetryPreviousNotFound,
        11 => Action::WrappedHttp,
        12 => Action::SendIgnoredMetadata,
        13 => Action::SendCheckedMetadata,
        14 => Action::ResumeFrame,
        15 => Action::SendEvent,
        16 => Action::SendCompleted,
        17 => Action::ReturnConsumerDropped,
        18 => Action::RunSuccess,
        19 => Action::KeepConnection,
        20 => Action::RetireConnection,
        _ => return Err("native websocket action is outside its domain"),
    };
    use Observation as O;
    use Phase as P;
    let allowed = match (phase, observation) {
        (P::Ready, O::BeginRequest) => action == Action::SendRequest,
        (P::AwaitRequestSend, O::RequestSent) => action == Action::PollNext,
        (P::AwaitRequestSend, O::RequestFailed) => action == Action::ReturnError,
        (P::Poll, O::PollText) => action == Action::ProcessText,
        (P::Poll, O::PollTransportError) => action == Action::ReturnError,
        (P::Poll, O::PollEof) => action == Action::ReturnMissingCompleted,
        (P::Poll, O::PollTimeout) => action == Action::ReturnError,
        (P::Poll, O::PollBinary) => action == Action::ReturnBinary,
        (P::Poll, O::PollClose) => action == Action::ReturnClose,
        (P::Poll, O::PollFrame) => action == Action::PollNext,
        (P::Poll, O::PollPing) => action == Action::PollNext,
        (P::Poll, O::PollPong) => action == Action::PollNext,
        (P::Text, O::WrappedDecoded) => wrapped_action_allowed(source, action)?,
        (P::Text, O::WrappedUndecodable) => action == Action::DecodeResponse,
        (P::DecodeResponse, O::ResponseDecoded) => action == Action::ProcessFrame,
        (P::DecodeResponse, O::ResponseUndecodable) => action == Action::PollNext,
        (P::Frame, O::SendIgnoredMetadata) => action == Action::SendIgnoredMetadata,
        (P::Frame, O::SendCheckedMetadata) => action == Action::SendCheckedMetadata,
        (P::Frame, O::SkipFrame) => action == Action::PollNext,
        (P::Frame, O::SendEvent) => action == Action::SendEvent,
        (P::Frame, O::SendCompleted) => action == Action::SendCompleted,
        (P::Frame, O::ResponseError) => action == Action::ReturnError,
        (P::AwaitIgnoredMetadata, O::SendSucceeded) => action == Action::ResumeFrame,
        (P::AwaitIgnoredMetadata, O::SendFailed) => action == Action::ResumeFrame,
        (P::AwaitCheckedMetadata, O::SendSucceeded) => action == Action::ResumeFrame,
        (P::AwaitCheckedMetadata, O::SendFailed) => action == Action::ReturnConsumerDropped,
        (P::AwaitEvent, O::SendSucceeded) => action == Action::PollNext,
        (P::AwaitEvent, O::SendFailed) => action == Action::PollNext,
        (P::AwaitCompleted, O::SendSucceeded) => action == Action::RunSuccess,
        (P::AwaitCompleted, O::SendFailed) => action == Action::RunSuccess,
        (P::AwaitRunError, O::RunFailed) => action == Action::RetireConnection,
        (P::AwaitRunSuccess, O::RunSucceeded) => action == Action::KeepConnection,
        (P::AwaitRequestSend, O::ConsumerClosed) => action == Action::RetireConnection,
        (P::Poll, O::ConsumerClosed) => action == Action::RetireConnection,
        (P::AwaitIgnoredMetadata, O::ConsumerClosed) => action == Action::RetireConnection,
        (P::AwaitCheckedMetadata, O::ConsumerClosed) => action == Action::RetireConnection,
        (P::AwaitEvent, O::ConsumerClosed) => action == Action::RetireConnection,
        (P::AwaitCompleted, O::ConsumerClosed) => action == Action::RetireConnection,
        _ => false,
    };
    if !allowed {
        return Err("native websocket action is outside its observation and phase domain");
    }
    let next_phase = match word(output, /*offset*/ 200)? {
        0 => Phase::Ready,
        1 => Phase::AwaitRequestSend,
        2 => Phase::Poll,
        3 => Phase::Text,
        4 => Phase::DecodeResponse,
        5 => Phase::Frame,
        6 => Phase::AwaitIgnoredMetadata,
        7 => Phase::AwaitCheckedMetadata,
        8 => Phase::AwaitEvent,
        9 => Phase::AwaitCompleted,
        10 => Phase::AwaitRunError,
        11 => Phase::AwaitRunSuccess,
        12 => Phase::Kept,
        13 => Phase::Retired,
        _ => return Err("native websocket next phase is outside its domain"),
    };
    let pending = match word(output, /*offset*/ 208)? {
        0 => false,
        1 => true,
        _ => return Err("native websocket pending-send flag is not canonical"),
    };
    if next_phase != action.phase() || pending != next_phase.pending() {
        return Err("native websocket reply contradicts its action result domain");
    }
    Ok(Reply {
        action,
        phase: next_phase,
        pending,
    })
}
