//! Typed observations keep received ACK data even when later custody fails.
use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::AgentdRequest;
use codex_hepta_agentd::CognitiveContextLearningTransportErrorV2;
use codex_hepta_agentd::cognitive_learning as wire;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error as ControlError;
use codex_hepta_infer_core::durable_control::NativeRetrievalIntentV1;
use codex_hepta_infer_core::durable_control::NativeRetrievalReplyReceiptV1;
use codex_hepta_types::Digest32;
use tokio::time::Instant;
use tokio_util::sync::CancellationToken;

#[derive(Clone, Debug)]
pub enum NativeRetrievalReplyV1 {
    Initial(wire::CognitiveContextWithLearningV2),
    /// This type contains no Context. Retained initial reply bytes are never
    /// converted into this history response or into a new Context lease.
    History(wire::CognitiveRetrievalCommitStatusV2),
}

impl NativeRetrievalReplyV1 {
    pub(super) fn encode_custody(&self) -> Result<Vec<u8>, serde_json::Error> {
        match self {
            Self::Initial(value) => serde_json::to_vec(value),
            Self::History(value) => serde_json::to_vec(value),
        }
    }
}

#[derive(Debug)]
pub enum NativeRetrievalFailureV1 {
    Control(ControlError),
    Agentd(AgentdError),
    Transport(CognitiveContextLearningTransportErrorV2),
    Encoding(serde_json::Error),
    Input(String),
    Protocol(&'static str),
    Cancelled,
    TimedOut,
}

/// Successful request/reply custody, not successful native execution or FinalUse.
#[derive(Debug)]
pub struct NativeRetrievalObservationV1 {
    pub(super) intent: NativeRetrievalIntentV1,
    pub(super) request: AgentdRequest,
    pub(super) sequence: u16,
    pub(super) reply: NativeRetrievalReplyV1,
    pub(super) context_digest: Option<Digest32>,
    pub(super) custody: NativeRetrievalReplyReceiptV1,
    pub(super) fresh_window: Option<FreshWindow>,
}

impl NativeRetrievalObservationV1 {
    pub fn intent(&self) -> &NativeRetrievalIntentV1 {
        &self.intent
    }
    pub fn request(&self) -> &AgentdRequest {
        &self.request
    }
    pub fn sequence(&self) -> u16 {
        self.sequence
    }
    pub fn reply(&self) -> &NativeRetrievalReplyV1 {
        &self.reply
    }
    pub fn context_digest(&self) -> Option<Digest32> {
        self.context_digest
    }

    /// The original absolute window is present only for the initial exchange.
    /// A later status window cannot restart this call's budget for a continuation.
    pub fn original_deadline(&self) -> Option<Instant> {
        self.fresh_window.as_ref().map(|window| window.deadline)
    }

    /// Only a local custody precondition for the next host boundary. This does
    /// not check current Agentd/RunStart permission, Memory freshness or FinalUse.
    /// It never writes, performs network I/O, or grants a physical send by itself.
    ///
    /// Borrowing self preserves the received ACK on every failure. A history
    /// ACK, empty Context, different owner or reopened owner cannot pass.
    pub fn revalidate_fresh_context_custody_v1(
        &self,
        control: &DurableInferenceControl,
    ) -> Result<(), NativeRetrievalFailureV1> {
        let original = self
            .fresh_window
            .as_ref()
            .ok_or(NativeRetrievalFailureV1::Protocol(
                "history has no original delivery window",
            ))?;
        super::window(original.deadline, &original.cancellation)?;
        let NativeRetrievalReplyV1::Initial(reply) = &self.reply else {
            return Err(NativeRetrievalFailureV1::Protocol(
                "history cannot deliver Context",
            ));
        };
        let context = reply
            .context
            .as_ref()
            .ok_or(NativeRetrievalFailureV1::Protocol(
                "original reply has no Context",
            ))?;
        if context.items.is_empty()
            || self.context_digest.is_none()
            || super::context_digest(&self.reply)? != self.context_digest
        {
            return Err(NativeRetrievalFailureV1::Protocol(
                "original reply has no exposed Context",
            ));
        }
        let request =
            serde_json::to_vec(&self.request).map_err(NativeRetrievalFailureV1::Encoding)?;
        let reply = self
            .reply
            .encode_custody()
            .map_err(NativeRetrievalFailureV1::Encoding)?;
        control
            .validate_native_retrieval_reply_receipt_v1(
                &self.custody,
                &self.intent,
                &request,
                &reply,
            )
            .map_err(NativeRetrievalFailureV1::Control)?;
        super::window(original.deadline, &original.cancellation)
    }
}

#[derive(Debug)]
pub struct NativeRetrievalExchangeErrorV1 {
    pub(super) cause: NativeRetrievalFailureV1,
    pub(super) retained: Progress,
}

impl NativeRetrievalExchangeErrorV1 {
    pub fn cause(&self) -> &NativeRetrievalFailureV1 {
        &self.cause
    }
    pub fn intent(&self) -> Option<&NativeRetrievalIntentV1> {
        self.retained.intent.as_ref()
    }
    pub fn request(&self) -> Option<&AgentdRequest> {
        self.retained.request.as_ref()
    }
    pub fn sequence(&self) -> Option<u16> {
        self.retained.sequence
    }
    pub fn reply(&self) -> Option<&NativeRetrievalReplyV1> {
        self.retained.reply.as_ref()
    }
}

impl std::fmt::Display for NativeRetrievalExchangeErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match &self.cause {
            NativeRetrievalFailureV1::Control(error) => write!(f, "retrieval custody: {error}"),
            NativeRetrievalFailureV1::Agentd(error) => write!(f, "retrieval control: {error}"),
            NativeRetrievalFailureV1::Transport(error) => write!(f, "{error}"),
            NativeRetrievalFailureV1::Encoding(error) => write!(f, "retrieval encoding: {error}"),
            NativeRetrievalFailureV1::Input(error) => write!(f, "retrieval input: {error}"),
            NativeRetrievalFailureV1::Protocol(error) => write!(f, "retrieval reply: {error}"),
            NativeRetrievalFailureV1::Cancelled => {
                f.write_str("retrieval cancelled; retain original facts")
            }
            NativeRetrievalFailureV1::TimedOut => {
                f.write_str("retrieval deadline elapsed; retain original facts")
            }
        }
    }
}

impl std::error::Error for NativeRetrievalExchangeErrorV1 {}

/// An in-process clock/cancellation fence retained from the original call.
/// It is not a serialized clock or a physical-effect timestamp.
#[derive(Debug)]
pub(super) struct FreshWindow {
    pub deadline: Instant,
    pub cancellation: CancellationToken,
}

#[derive(Clone, Debug, Default)]
pub(super) struct Progress {
    pub intent: Option<NativeRetrievalIntentV1>,
    pub request: Option<AgentdRequest>,
    pub sequence: Option<u16>,
    pub reply: Option<NativeRetrievalReplyV1>,
}

impl Progress {
    pub fn fail(&self, cause: NativeRetrievalFailureV1) -> NativeRetrievalExchangeErrorV1 {
        NativeRetrievalExchangeErrorV1 {
            cause,
            retained: self.clone(),
        }
    }
}
