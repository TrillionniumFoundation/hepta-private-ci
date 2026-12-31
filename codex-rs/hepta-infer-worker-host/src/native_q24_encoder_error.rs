//! Real owner/arithmetic failures remain available after the Encoder trait rejects.
use std::fmt;
use codex_hepta_agentd::NativeQ24EncoderArtifactErrorV1;
use codex_hepta_infer_core::pinned_projection_v1::ProjectionErrorV1;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_neuron::SharedEncoderError;
use crate::neuron_microbatch::NeuronMicrobatchErrorV1;
use crate::SequenceRuntimeErrorV1;
use super::super::NativeCellObservationErrorV1;
use super::super::super::NativeTurnReplayErrorV1;

#[derive(Debug)]
pub enum NativeQ24EncoderErrorV1 {
    Binding(&'static str),
    Artifact(NativeQ24EncoderArtifactErrorV1),
    Source(CognitiveStoreError),
    Replay(NativeTurnReplayErrorV1),
    ExternalReplay(codex_hepta_agentd::ExternalMcpReplayErrorV1),
    Original(NativeCellObservationErrorV1),
    Encoder(SharedEncoderError),
    Projection(ProjectionErrorV1),
    Worker(NeuronMicrobatchErrorV1),
    Runtime(SequenceRuntimeErrorV1),
    HostIo(std::io::Error),
}
impl fmt::Display for NativeQ24EncoderErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "{self:?}") }
}
impl std::error::Error for NativeQ24EncoderErrorV1 {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Binding(_) => None,
            Self::Artifact(e) => Some(e), Self::Source(e) => Some(e),
            Self::ExternalReplay(e) => Some(e),
            Self::Replay(e) => Some(e), Self::Original(e) => Some(e),
            Self::Encoder(e) => Some(e), Self::Projection(e) => Some(e),
            Self::Worker(e) => Some(e), Self::Runtime(e) => Some(e), Self::HostIo(e) => Some(e),
        }
    }
}
macro_rules! conversion {
    ($ty:ty, $variant:ident) => { impl From<$ty> for NativeQ24EncoderErrorV1 {
        fn from(error: $ty) -> Self { Self::$variant(error) }
    }};
}
conversion!(NativeQ24EncoderArtifactErrorV1, Artifact);
conversion!(CognitiveStoreError, Source);
conversion!(NativeTurnReplayErrorV1, Replay);
conversion!(codex_hepta_agentd::ExternalMcpReplayErrorV1, ExternalReplay);
conversion!(NativeCellObservationErrorV1, Original);
conversion!(SharedEncoderError, Encoder);
conversion!(ProjectionErrorV1, Projection);
conversion!(NeuronMicrobatchErrorV1, Worker);
conversion!(SequenceRuntimeErrorV1, Runtime);

/// Cumulative physical work of this one prepared request, not per-getter credit.
/// Re-reading an observation/proposal never increments these counters.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct NativeQ24EncoderWorkV1 {
    pub authorized_backend_entries: u64,
    pub source_owner_checks: u64,
    pub source_owner_elapsed_micros: u64,
    pub projection_invocations: u64,
    /// Upper bound for complete matrices entered; a rejected row can stop early.
    /// This is deliberately not an exact MAC measurement.
    pub matrix_macs_upper_bound: u64,
    pub arithmetic_elapsed_micros: u64,
}
