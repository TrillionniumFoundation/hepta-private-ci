//! Typed boundary for the Responses WebSocket request lifecycle.

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
#[repr(u64)]
pub(super) enum Phase {
    #[default]
    Ready = 0,
    AwaitRequestSend = 1,
    Poll = 2,
    Text = 3,
    DecodeResponse = 4,
    Frame = 5,
    AwaitIgnoredMetadata = 6,
    AwaitCheckedMetadata = 7,
    AwaitEvent = 8,
    AwaitCompleted = 9,
    AwaitRunError = 10,
    AwaitRunSuccess = 11,
    Kept = 12,
    Retired = 13,
}

impl Phase {
    pub(super) fn pending(self) -> bool {
        matches!(
            self,
            Self::AwaitRequestSend
                | Self::AwaitIgnoredMetadata
                | Self::AwaitCheckedMetadata
                | Self::AwaitEvent
                | Self::AwaitCompleted
        )
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(super) enum Observation {
    BeginRequest = 0,
    RequestSent = 1,
    RequestFailed = 2,
    PollText = 3,
    PollTransportError = 4,
    PollEof = 5,
    PollTimeout = 6,
    PollBinary = 7,
    PollClose = 8,
    PollFrame = 9,
    PollPing = 10,
    PollPong = 11,
    WrappedDecoded = 12,
    WrappedUndecodable = 13,
    ResponseDecoded = 14,
    ResponseUndecodable = 15,
    SendIgnoredMetadata = 16,
    SendCheckedMetadata = 17,
    SkipFrame = 18,
    SendEvent = 19,
    SendCompleted = 20,
    ResponseError = 21,
    SendSucceeded = 22,
    SendFailed = 23,
    RunSucceeded = 24,
    RunFailed = 25,
    ConsumerClosed = 26,
}

impl Observation {
    pub(super) fn has_input(self) -> bool {
        matches!(
            self,
            Self::BeginRequest
                | Self::RequestFailed
                | Self::PollText
                | Self::PollTransportError
                | Self::PollTimeout
                | Self::PollBinary
                | Self::PollClose
                | Self::PollFrame
                | Self::PollPing
                | Self::PollPong
                | Self::WrappedDecoded
                | Self::ResponseDecoded
                | Self::SendIgnoredMetadata
                | Self::SendCheckedMetadata
                | Self::SendEvent
                | Self::SendCompleted
                | Self::ResponseError
                | Self::RunFailed
        )
    }
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub(super) struct Evidence {
    pub(super) input: bool,
    pub(super) pending_send: bool,
}

#[derive(Clone, Copy, Debug)]
pub(super) struct WrappedFields<'a> {
    pub(super) kind: &'a str,
    pub(super) status: Option<u16>,
    pub(super) error: bool,
    pub(super) code: Option<&'a str>,
}

impl<'a> From<&'a super::WrappedWebsocketErrorEvent> for WrappedFields<'a> {
    fn from(value: &'a super::WrappedWebsocketErrorEvent) -> Self {
        Self {
            kind: &value.kind,
            status: value.status,
            error: value.error.is_some(),
            code: value.error.as_ref().and_then(|error| error.code.as_deref()),
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
pub(super) enum Action {
    SendRequest = 0,
    PollNext = 1,
    ProcessText = 2,
    DecodeResponse = 3,
    ProcessFrame = 4,
    ReturnError = 5,
    ReturnMissingCompleted = 6,
    ReturnBinary = 7,
    ReturnClose = 8,
    WrappedRetryConnectionLimit = 9,
    WrappedRetryPreviousNotFound = 10,
    WrappedHttp = 11,
    SendIgnoredMetadata = 12,
    SendCheckedMetadata = 13,
    ResumeFrame = 14,
    SendEvent = 15,
    SendCompleted = 16,
    ReturnConsumerDropped = 17,
    RunSuccess = 18,
    KeepConnection = 19,
    RetireConnection = 20,
}

impl Action {
    pub(super) fn phase(self) -> Phase {
        match self {
            Self::SendRequest => Phase::AwaitRequestSend,
            Self::PollNext => Phase::Poll,
            Self::ProcessText => Phase::Text,
            Self::DecodeResponse => Phase::DecodeResponse,
            Self::ProcessFrame => Phase::Frame,
            Self::ReturnError => Phase::AwaitRunError,
            Self::ReturnMissingCompleted => Phase::AwaitRunError,
            Self::ReturnBinary => Phase::AwaitRunError,
            Self::ReturnClose => Phase::AwaitRunError,
            Self::WrappedRetryConnectionLimit => Phase::AwaitRunError,
            Self::WrappedRetryPreviousNotFound => Phase::AwaitRunError,
            Self::WrappedHttp => Phase::AwaitRunError,
            Self::SendIgnoredMetadata => Phase::AwaitIgnoredMetadata,
            Self::SendCheckedMetadata => Phase::AwaitCheckedMetadata,
            Self::ResumeFrame => Phase::Frame,
            Self::SendEvent => Phase::AwaitEvent,
            Self::SendCompleted => Phase::AwaitCompleted,
            Self::ReturnConsumerDropped => Phase::AwaitRunError,
            Self::RunSuccess => Phase::AwaitRunSuccess,
            Self::KeepConnection => Phase::Kept,
            Self::RetireConnection => Phase::Retired,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct Reply {
    pub(super) action: Action,
    pub(super) phase: Phase,
    pub(super) pending: bool,
}

#[cfg(feature = "hia-native")]
pub(super) fn transition(
    phase: Phase,
    observation: Observation,
    evidence: Evidence,
    wrapped: Option<WrappedFields<'_>>,
) -> Result<Reply, &'static str> {
    wire::call(phase, observation, evidence, wrapped)
}

#[cfg(not(feature = "hia-native"))]
pub(super) fn transition(
    phase: Phase,
    observation: Observation,
    evidence: Evidence,
    wrapped: Option<WrappedFields<'_>>,
) -> Result<Reply, &'static str> {
    use Observation as O;
    use Phase as P;

    if evidence.input != observation.has_input()
        || evidence.pending_send != phase.pending()
        || wrapped.is_some() != (observation == O::WrappedDecoded)
        || wrapped.is_some_and(|fields| fields.code.is_some() && !fields.error)
    {
        return Err("websocket observation contradicts its payload ownership");
    }
    let action = match (phase, observation) {
        (P::Ready, O::BeginRequest) => Action::SendRequest,
        (P::AwaitRequestSend, O::RequestSent) => Action::PollNext,
        (P::AwaitRequestSend, O::RequestFailed) => Action::ReturnError,
        (P::Poll, O::PollText) => Action::ProcessText,
        (P::Poll, O::PollTransportError) => Action::ReturnError,
        (P::Poll, O::PollEof) => Action::ReturnMissingCompleted,
        (P::Poll, O::PollTimeout) => Action::ReturnError,
        (P::Poll, O::PollBinary) => Action::ReturnBinary,
        (P::Poll, O::PollClose) => Action::ReturnClose,
        (P::Poll, O::PollFrame) => Action::PollNext,
        (P::Poll, O::PollPing) => Action::PollNext,
        (P::Poll, O::PollPong) => Action::PollNext,
        (P::Text, O::WrappedDecoded) => {
            let fields = wrapped.ok_or("missing wrapped websocket fields")?;
            if fields.kind != "error" {
                Action::DecodeResponse
            } else {
                match fields.code {
                    Some(super::WEBSOCKET_CONNECTION_LIMIT_REACHED_CODE) => {
                        Action::WrappedRetryConnectionLimit
                    }
                    Some(super::PREVIOUS_RESPONSE_NOT_FOUND_CODE) => {
                        Action::WrappedRetryPreviousNotFound
                    }
                    _ if fields.status.is_some_and(|status| {
                        (100..=999).contains(&status) && !(200..=299).contains(&status)
                    }) =>
                    {
                        Action::WrappedHttp
                    }
                    _ => Action::DecodeResponse,
                }
            }
        }
        (P::Text, O::WrappedUndecodable) => Action::DecodeResponse,
        (P::DecodeResponse, O::ResponseDecoded) => Action::ProcessFrame,
        (P::DecodeResponse, O::ResponseUndecodable) => Action::PollNext,
        (P::Frame, O::SendIgnoredMetadata) => Action::SendIgnoredMetadata,
        (P::Frame, O::SendCheckedMetadata) => Action::SendCheckedMetadata,
        (P::Frame, O::SkipFrame) => Action::PollNext,
        (P::Frame, O::SendEvent) => Action::SendEvent,
        (P::Frame, O::SendCompleted) => Action::SendCompleted,
        (P::Frame, O::ResponseError) => Action::ReturnError,
        (P::AwaitIgnoredMetadata, O::SendSucceeded) => Action::ResumeFrame,
        (P::AwaitIgnoredMetadata, O::SendFailed) => Action::ResumeFrame,
        (P::AwaitCheckedMetadata, O::SendSucceeded) => Action::ResumeFrame,
        (P::AwaitCheckedMetadata, O::SendFailed) => Action::ReturnConsumerDropped,
        (P::AwaitEvent, O::SendSucceeded) => Action::PollNext,
        (P::AwaitEvent, O::SendFailed) => Action::PollNext,
        (P::AwaitCompleted, O::SendSucceeded) => Action::RunSuccess,
        (P::AwaitCompleted, O::SendFailed) => Action::RunSuccess,
        (P::AwaitRunError, O::RunFailed) => Action::RetireConnection,
        (P::AwaitRunSuccess, O::RunSucceeded) => Action::KeepConnection,
        (P::AwaitRequestSend, O::ConsumerClosed) => Action::RetireConnection,
        (P::Poll, O::ConsumerClosed) => Action::RetireConnection,
        (P::AwaitIgnoredMetadata, O::ConsumerClosed) => Action::RetireConnection,
        (P::AwaitCheckedMetadata, O::ConsumerClosed) => Action::RetireConnection,
        (P::AwaitEvent, O::ConsumerClosed) => Action::RetireConnection,
        (P::AwaitCompleted, O::ConsumerClosed) => Action::RetireConnection,
        _ => return Err("websocket observation is outside its phase"),
    };
    let phase = action.phase();
    Ok(Reply {
        action,
        phase,
        pending: phase.pending(),
    })
}

#[cfg(feature = "hia-native")]
#[path = "hia_websocket_state_wire.rs"]
mod wire;

#[cfg(all(test, feature = "hia-native"))]
#[path = "hia_websocket_state_wire_tests.rs"]
mod wire_tests;
