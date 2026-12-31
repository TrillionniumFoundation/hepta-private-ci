//! Failure accounting for the explicit Native Cell observation adapter.
use std::fmt;

use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_neuron::SharedEncoderError;
use codex_hepta_neuron::{NativeMcpProjectionAttemptV1, NativeMcpProjectionErrorV1};
use codex_hepta_neuron::TrajectoryHeadErrorV1;

use super::super::NativeTurnReplayErrorV1;

/// One call to the existing Encoder owner, not a count of provider GPU kernels,
/// billing or full preprocessing. A rejected driver can still have incurred work.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeCellEncoderAttemptV1 {
    pub owner_calls: u64,
    pub elapsed_micros: u64,
    pub input_bytes: u64,
}

#[derive(Debug)]
pub enum NativeCellObservationErrorV1 {
    Binding(&'static str),
    Clock,
    Encoding(serde_json::Error),
    Replay(NativeTurnReplayErrorV1),
    Source(CognitiveStoreError),
    Encoder(SharedEncoderError),
    Trajectory(TrajectoryHeadErrorV1),
    Proposal(codex_hepta_agentd::CellHeadObservationHostErrorV1),
    Projection(NativeMcpProjectionErrorV1),
    AfterProjection {
        cost: NativeMcpProjectionAttemptV1,
        source: Box<NativeCellObservationErrorV1>,
    },
    AfterEncoder {
        cost: NativeCellEncoderAttemptV1,
        source: Box<NativeCellObservationErrorV1>,
    },
}

impl NativeCellObservationErrorV1 {
    pub fn update_cost(&self) -> Option<&codex_hepta_neuron::CellHeadUpdateAttemptCostV1> {
        match self {
            Self::Proposal(source) => source.update_cost(),
            Self::AfterEncoder { source, .. } | Self::AfterProjection { source, .. } => source.update_cost(),
            _ => None,
        }
    }

    pub fn encoder_attempt(&self) -> Option<&NativeCellEncoderAttemptV1> {
        match self {
            Self::AfterEncoder { cost, .. } => Some(cost),
            Self::AfterProjection { source, .. } => source.encoder_attempt(),
            _ => None,
        }
    }
    pub fn projection_attempt(&self) -> Option<&NativeMcpProjectionAttemptV1> {
        match self {
            Self::Projection(source) => Some(source.attempt()),
            Self::AfterProjection { cost, .. } => Some(cost),
            Self::AfterEncoder { source, .. } => source.projection_attempt(),
            _ => None,
        }
    }

    pub(super) fn with_projection_attempt(self, attempt: Option<&NativeMcpProjectionAttemptV1>) -> Self {
        match attempt {
            Some(cost) => Self::AfterProjection { cost: cost.clone(), source: Box::new(self) },
            None => self,
        }
    }
}

impl fmt::Display for NativeCellObservationErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Binding(reason) => write!(f, "Native Cell binding: {reason}"),
            Self::Clock => f.write_str("Native Cell clock unavailable"),
            Self::Encoding(source) => write!(f, "Native Cell encoding: {source}"),
            Self::Replay(source) => write!(f, "Native Cell Replay: {source}"),
            Self::Source(source) => write!(f, "Native Cell source: {source}"),
            Self::Encoder(source) => write!(f, "Native Cell Encoder: {source}"),
            Self::Trajectory(source) => write!(f, "Native Cell trajectory: {source}"),
            Self::Proposal(source) => write!(f, "Native Cell update owner: {source}"),
            Self::Projection(source) => write!(f, "{source}"),
            Self::AfterProjection { source, .. } => write!(f, "Native Cell after projection parsing: {source}"),
            Self::AfterEncoder { source, .. } => write!(f, "Native Cell after Encoder work: {source}"),
        }
    }
}

impl std::error::Error for NativeCellObservationErrorV1 {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Encoding(source) => Some(source),
            Self::Replay(source) => Some(source),
            Self::Source(source) => Some(source),
            Self::Encoder(source) => Some(source),
            Self::Trajectory(source) => Some(source),
            Self::Proposal(source) => Some(source),
            Self::Projection(source) => Some(source),
            Self::AfterProjection { source, .. } => Some(source.as_ref()),
            Self::AfterEncoder { source, .. } => Some(source.as_ref()),
            Self::Binding(_) | Self::Clock => None,
        }
    }
}

impl From<serde_json::Error> for NativeCellObservationErrorV1 {
    fn from(source: serde_json::Error) -> Self { Self::Encoding(source) }
}
impl From<NativeTurnReplayErrorV1> for NativeCellObservationErrorV1 {
    fn from(source: NativeTurnReplayErrorV1) -> Self { Self::Replay(source) }
}
impl From<CognitiveStoreError> for NativeCellObservationErrorV1 {
    fn from(source: CognitiveStoreError) -> Self { Self::Source(source) }
}
impl From<TrajectoryHeadErrorV1> for NativeCellObservationErrorV1 {
    fn from(source: TrajectoryHeadErrorV1) -> Self { Self::Trajectory(source) }
}
