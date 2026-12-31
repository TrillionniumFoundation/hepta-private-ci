//! Real external source/parse/physical/update failures with retained attempt cost.
use std::fmt;
use codex_hepta_agentd::{CellHeadObservationHostErrorV1, ExternalMcpReplayErrorV1};
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_neuron::{ExternalMcpParseAttemptV1, ExternalMcpParseErrorV1,
    SharedEncoderError, TrajectoryHeadErrorV1};
use crate::native_app_server::NativeCellEncoderAttemptV1;

#[derive(Debug)]
pub enum ExternalMcpCellErrorV1 {
    Binding(&'static str),
    Clock,
    Replay(ExternalMcpReplayErrorV1),
    Source(CognitiveStoreError),
    Parse(ExternalMcpParseErrorV1),
    Trajectory(TrajectoryHeadErrorV1),
    Encoder(SharedEncoderError),
    Proposal(CellHeadObservationHostErrorV1),
    AfterParse { attempt: ExternalMcpParseAttemptV1, source: Box<Self> },
    AfterEncoder { cost: NativeCellEncoderAttemptV1, source: Box<Self> },
}
impl ExternalMcpCellErrorV1 {
    /// A retained parse is historical work, not a second parse or new credit.
    pub fn parse_attempt(&self) -> Option<&ExternalMcpParseAttemptV1> {
        match self {
            Self::Parse(error) => Some(&error.attempt),
            Self::AfterParse { attempt, .. } => Some(attempt),
            Self::AfterEncoder { source, .. } => source.parse_attempt(),
            _ => None,
        }
    }
    pub fn encoder_attempt(&self) -> Option<&NativeCellEncoderAttemptV1> {
        match self {
            Self::AfterEncoder { cost, .. } => Some(cost),
            Self::AfterParse { source, .. } => source.encoder_attempt(),
            _ => None,
        }
    }
    pub fn update_cost(&self) -> Option<&codex_hepta_neuron::CellHeadUpdateAttemptCostV1> {
        match self {
            Self::Proposal(error) => error.update_cost(),
            Self::AfterEncoder { source, .. } | Self::AfterParse { source, .. } => source.update_cost(),
            _ => None,
        }
    }
    pub(super) fn with_parse(self, attempt: &ExternalMcpParseAttemptV1) -> Self {
        Self::AfterParse { attempt: attempt.clone(), source: Box::new(self) }
    }
}
impl fmt::Display for ExternalMcpCellErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Binding(reason) => write!(f, "external MCP Cell binding: {reason}"),
            Self::Clock => f.write_str("external MCP Cell clock unavailable"),
            Self::Replay(error) => write!(f, "{error}"),
            Self::Source(error) => write!(f, "{error}"),
            Self::Parse(error) => write!(f, "{error}"),
            Self::Trajectory(error) => write!(f, "{error}"),
            Self::Encoder(error) => write!(f, "{error}"),
            Self::Proposal(error) => write!(f, "{error}"),
            Self::AfterParse { source, .. } | Self::AfterEncoder { source, .. } => write!(f, "{source}"),
        }
    }
}
impl std::error::Error for ExternalMcpCellErrorV1 {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Binding(_) | Self::Clock => None,
            Self::Replay(error) => Some(error), Self::Source(error) => Some(error),
            Self::Parse(error) => Some(error), Self::Trajectory(error) => Some(error),
            Self::Encoder(error) => Some(error), Self::Proposal(error) => Some(error),
            Self::AfterParse { source, .. } | Self::AfterEncoder { source, .. } => Some(source.as_ref()),
        }
    }
}
macro_rules! conversion {
    ($ty:ty, $variant:ident) => { impl From<$ty> for ExternalMcpCellErrorV1 {
        fn from(error: $ty) -> Self { Self::$variant(error) }
    }};
}
conversion!(ExternalMcpReplayErrorV1, Replay);
conversion!(CognitiveStoreError, Source);
conversion!(ExternalMcpParseErrorV1, Parse);
conversion!(TrajectoryHeadErrorV1, Trajectory);
conversion!(SharedEncoderError, Encoder);
conversion!(CellHeadObservationHostErrorV1, Proposal);
