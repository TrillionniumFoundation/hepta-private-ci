//! Checked transition boundary for the Responses SSE lifecycle.

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
#[repr(u64)]
pub(super) enum Phase {
    #[default]
    Poll = 0,
    Frame = 1,
    AwaitMetadataSend = 2,
    AwaitEventSend = 3,
    AwaitCompletedSend = 4,
    AwaitTerminalSend = 5,
    Terminal = 6,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub(super) struct State {
    pub(super) phase: Phase,
    pub(super) retained_error: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(super) enum Observation {
    PollFrame = 0,
    PollTransportError = 1,
    PollEof = 2,
    PollTimeout = 3,
    SkipFrame = 4,
    SaveError = 5,
    SendMetadata = 6,
    SendEvent = 7,
    SendCompleted = 8,
    SendSucceeded = 9,
    SendFailed = 10,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub(super) struct Evidence {
    pub(super) saved_error: bool,
    pub(super) input: bool,
    pub(super) pending_send: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Action {
    ProcessFrame,
    SendTransportError,
    SendSavedError,
    SendMissingCompleted,
    SendIdleTimeout,
    PollNext,
    StoreLatestError,
    SendMetadata,
    SendEvent,
    SendCompleted,
    ResumeFrame,
    Stop,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct Reply {
    pub(super) action: Action,
    pub(super) state: State,
}

#[cfg(feature = "hia-native")]
pub(super) fn transition(
    state: State,
    observation: Observation,
    evidence: Evidence,
) -> Result<Reply, &'static str> {
    wire::call(state, observation, evidence)
}

#[cfg(not(feature = "hia-native"))]
pub(super) fn transition(
    state: State,
    observation: Observation,
    evidence: Evidence,
) -> Result<Reply, &'static str> {
    use Observation as O;
    use Phase as P;

    let awaiting = matches!(
        state.phase,
        P::AwaitMetadataSend | P::AwaitEventSend | P::AwaitCompletedSend | P::AwaitTerminalSend
    );
    let input_required = matches!(
        observation,
        O::PollFrame
            | O::PollTransportError
            | O::SaveError
            | O::SendMetadata
            | O::SendEvent
            | O::SendCompleted
    );
    if evidence.saved_error != state.retained_error
        || evidence.pending_send != awaiting
        || evidence.input != input_required
        || (matches!(
            state.phase,
            P::AwaitCompletedSend | P::AwaitTerminalSend | P::Terminal
        ) && state.retained_error)
    {
        return Err("response stream state contradicts its owned payloads");
    }
    let (action, phase, retained_error) = match (state.phase, observation) {
        (P::Poll, O::PollFrame) => (Action::ProcessFrame, P::Frame, state.retained_error),
        (P::Poll, O::PollTransportError) => {
            (Action::SendTransportError, P::AwaitTerminalSend, false)
        }
        (P::Poll, O::PollEof) if state.retained_error => {
            (Action::SendSavedError, P::AwaitTerminalSend, false)
        }
        (P::Poll, O::PollEof) => (Action::SendMissingCompleted, P::AwaitTerminalSend, false),
        (P::Poll, O::PollTimeout) => (Action::SendIdleTimeout, P::AwaitTerminalSend, false),
        (P::Frame, O::SkipFrame) => (Action::PollNext, P::Poll, state.retained_error),
        (P::Frame, O::SaveError) => (Action::StoreLatestError, P::Poll, true),
        (P::Frame, O::SendMetadata) => (
            Action::SendMetadata,
            P::AwaitMetadataSend,
            state.retained_error,
        ),
        (P::Frame, O::SendEvent) => (Action::SendEvent, P::AwaitEventSend, state.retained_error),
        (P::Frame, O::SendCompleted) => (Action::SendCompleted, P::AwaitCompletedSend, false),
        (P::AwaitMetadataSend, O::SendSucceeded) => {
            (Action::ResumeFrame, P::Frame, state.retained_error)
        }
        (P::AwaitEventSend, O::SendSucceeded) => (Action::PollNext, P::Poll, state.retained_error),
        (P::AwaitCompletedSend | P::AwaitTerminalSend, O::SendSucceeded)
        | (
            P::AwaitMetadataSend | P::AwaitEventSend | P::AwaitCompletedSend | P::AwaitTerminalSend,
            O::SendFailed,
        ) => (Action::Stop, P::Terminal, false),
        _ => return Err("response stream observation is outside its phase"),
    };
    Ok(Reply {
        action,
        state: State {
            phase,
            retained_error,
        },
    })
}

#[cfg(feature = "hia-native")]
mod wire {
    use super::Action;
    use super::Evidence;
    use super::Observation;
    use super::Phase;
    use super::Reply;
    use super::State;

    pub(super) const SOURCE_BYTES: usize = 64;
    pub(super) const RESULT_BYTES: usize = 96;

    pub(super) fn encode(
        state: State,
        observation: Observation,
        evidence: Evidence,
    ) -> [u8; SOURCE_BYTES] {
        let flags = u64::from(evidence.saved_error)
            | (u64::from(evidence.input) << 1)
            | (u64::from(evidence.pending_send) << 2);
        let mut source = [0_u8; SOURCE_BYTES];
        for (chunk, word) in source.chunks_exact_mut(8).zip([
            1,
            state.phase as u64,
            u64::from(state.retained_error),
            observation as u64,
            flags,
            0,
            0,
            0,
        ]) {
            chunk.copy_from_slice(&word.to_le_bytes());
        }
        source
    }

    unsafe extern "C" {
        fn codex_hia_responses_stream_state(
            source: *const u8,
            source_len: u64,
            output: *mut u8,
            output_capacity: u64,
            workspace: *mut u8,
            workspace_len: u64,
        ) -> u64;
    }

    pub(super) fn call(
        state: State,
        observation: Observation,
        evidence: Evidence,
    ) -> Result<Reply, &'static str> {
        let source = encode(state, observation, evidence);
        let mut output = [0_u8; RESULT_BYTES];
        let mut workspace = [];
        // SAFETY: these separate live arrays cover the advertised extents.
        // The synchronous HIA call keeps no pointers and checks the complete
        // request and capacity before writing; workspace is never used.
        let returned = unsafe {
            codex_hia_responses_stream_state(
                source.as_ptr(),
                source.len() as u64,
                output.as_mut_ptr(),
                output.len() as u64,
                workspace.as_mut_ptr(),
                workspace.len() as u64,
            )
        };
        decode(state, observation, &source, returned, &output)
    }

    fn word(output: &[u8], offset: usize) -> Result<u64, &'static str> {
        let bytes = output
            .get(offset..offset + 8)
            .ok_or("incomplete response stream state reply word")?;
        let mut value = [0_u8; 8];
        value.copy_from_slice(bytes);
        Ok(u64::from_le_bytes(value))
    }

    pub(super) fn decode(
        state: State,
        observation: Observation,
        source: &[u8; SOURCE_BYTES],
        returned: u64,
        output: &[u8],
    ) -> Result<Reply, &'static str> {
        if returned != RESULT_BYTES as u64 || output.len() != RESULT_BYTES {
            return Err("native response stream state rejected or returned an invalid extent");
        }
        if output[..SOURCE_BYTES] != source[..] || word(output, /*offset*/ 88)? != 0 {
            return Err("native response stream state reply does not bind the whole request");
        }
        let input_required = matches!(
            observation,
            Observation::PollFrame
                | Observation::PollTransportError
                | Observation::SaveError
                | Observation::SendMetadata
                | Observation::SendEvent
                | Observation::SendCompleted
        );
        let awaiting = matches!(
            state.phase,
            Phase::AwaitMetadataSend
                | Phase::AwaitEventSend
                | Phase::AwaitCompletedSend
                | Phase::AwaitTerminalSend
        );
        let expected_evidence = u64::from(state.retained_error)
            | (u64::from(input_required) << 1)
            | (u64::from(awaiting) << 2);
        if word(source, /*offset*/ 0)? != 1
            || word(source, /*offset*/ 8)? != state.phase as u64
            || word(source, /*offset*/ 16)? != u64::from(state.retained_error)
            || word(source, /*offset*/ 24)? != observation as u64
            || word(source, /*offset*/ 32)? != expected_evidence
            || word(source, /*offset*/ 40)? != 0
            || word(source, /*offset*/ 48)? != 0
            || word(source, /*offset*/ 56)? != 0
            || (matches!(
                state.phase,
                Phase::AwaitCompletedSend | Phase::AwaitTerminalSend | Phase::Terminal
            ) && state.retained_error)
        {
            return Err("native response stream request contradicts its ownership evidence");
        }
        let action = match word(output, /*offset*/ 64)? {
            0 => Action::ProcessFrame,
            1 => Action::SendTransportError,
            2 => Action::SendSavedError,
            3 => Action::SendMissingCompleted,
            4 => Action::SendIdleTimeout,
            5 => Action::PollNext,
            6 => Action::StoreLatestError,
            7 => Action::SendMetadata,
            8 => Action::SendEvent,
            9 => Action::SendCompleted,
            10 => Action::ResumeFrame,
            11 => Action::Stop,
            _ => return Err("native response stream command is outside its domain"),
        };
        // An echoed observation can only authorize effects in its operand
        // domain. In particular, timeout cannot choose an EOF message and a
        // completed-send acknowledgement cannot authorize another poll.
        use Observation as O;
        use Phase as P;
        let allowed = match (state.phase, observation) {
            (P::Poll, O::PollFrame) => action == Action::ProcessFrame,
            (P::Poll, O::PollTransportError) => action == Action::SendTransportError,
            (P::Poll, O::PollEof) => matches!(
                action,
                Action::SendSavedError | Action::SendMissingCompleted
            ),
            (P::Poll, O::PollTimeout) => action == Action::SendIdleTimeout,
            (P::Frame, O::SkipFrame) => action == Action::PollNext,
            (P::Frame, O::SaveError) => action == Action::StoreLatestError,
            (P::Frame, O::SendMetadata) => action == Action::SendMetadata,
            (P::Frame, O::SendEvent) => action == Action::SendEvent,
            (P::Frame, O::SendCompleted) => action == Action::SendCompleted,
            (P::AwaitMetadataSend, O::SendSucceeded) => action == Action::ResumeFrame,
            (P::AwaitEventSend, O::SendSucceeded) => action == Action::PollNext,
            (P::AwaitCompletedSend | P::AwaitTerminalSend, O::SendSucceeded)
            | (
                P::AwaitMetadataSend
                | P::AwaitEventSend
                | P::AwaitCompletedSend
                | P::AwaitTerminalSend,
                O::SendFailed,
            ) => action == Action::Stop,
            _ => false,
        };
        if !allowed {
            return Err(
                "native response stream command is outside its observation and phase domain",
            );
        }
        let phase = match word(output, /*offset*/ 72)? {
            0 => Phase::Poll,
            1 => Phase::Frame,
            2 => Phase::AwaitMetadataSend,
            3 => Phase::AwaitEventSend,
            4 => Phase::AwaitCompletedSend,
            5 => Phase::AwaitTerminalSend,
            6 => Phase::Terminal,
            _ => return Err("native response stream phase is outside its domain"),
        };
        let retained_error = match word(output, /*offset*/ 80)? {
            0 => false,
            1 => true,
            _ => return Err("native response stream retained-error flag is not canonical"),
        };
        // Check command result domains, without choosing a transition from the
        // observation or recomputing the HIA lifecycle decision.
        let expected = match action {
            Action::ProcessFrame | Action::ResumeFrame => (Phase::Frame, state.retained_error),
            Action::SendTransportError
            | Action::SendSavedError
            | Action::SendMissingCompleted
            | Action::SendIdleTimeout => (Phase::AwaitTerminalSend, false),
            Action::PollNext => (Phase::Poll, state.retained_error),
            Action::StoreLatestError => (Phase::Poll, true),
            Action::SendMetadata => (Phase::AwaitMetadataSend, state.retained_error),
            Action::SendEvent => (Phase::AwaitEventSend, state.retained_error),
            Action::SendCompleted => (Phase::AwaitCompletedSend, false),
            Action::Stop => (Phase::Terminal, false),
        };
        if (phase, retained_error) != expected
            || (action == Action::SendSavedError && !state.retained_error)
            || (action == Action::SendMissingCompleted && state.retained_error)
        {
            return Err("native response stream command contradicts its result domain");
        }
        Ok(Reply {
            action,
            state: State {
                phase,
                retained_error,
            },
        })
    }
}

#[cfg(all(test, feature = "hia-native"))]
#[path = "hia_stream_state_wire_tests.rs"]
mod wire_tests;
