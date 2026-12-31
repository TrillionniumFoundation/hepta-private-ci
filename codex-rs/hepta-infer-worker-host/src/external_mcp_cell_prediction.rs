//! A separately captured original request reads the actually adopted head.
//! Prediction remains advisory and cannot dispatch or authorize a tool effect.
use std::time::Instant;
use codex_hepta_agentd::{CellHeadAdoptionErrorV1, CurrentAdoptedCellHeadV1};
use codex_hepta_memory::CognitiveStore;
use codex_hepta_neuron::{CellHeadOutputV1, SharedEncoderRequestV1,
    canonical_shared_encoder_input_digest_v1};
use codex_hepta_types::{AuthorityPosture, Digest32, StableId};
use super::{E, ExternalMcpAdoptedCellHeadV1, ExternalMcpCellObservationV1,
    stable_id, unix_seconds};

/// Counts this head-owner API attempt. It does not count prior capture, parsing,
/// physical Encoder work or claim that rejected work never happened.
#[derive(Clone, Debug)]
pub struct ExternalMcpCellPredictionAttemptV1 {
    owner_calls: u64,
    output_returned_before_final_source_admission: bool,
    elapsed_micros: u64,
}
impl ExternalMcpCellPredictionAttemptV1 {
    pub fn owner_calls(&self) -> u64 { self.owner_calls }
    pub fn output_returned_before_final_source_admission(&self) -> bool {
        self.output_returned_before_final_source_admission
    }
    pub fn elapsed_micros(&self) -> u64 { self.elapsed_micros }
}

#[derive(Debug)]
pub enum ExternalMcpCellPredictionErrorV1 {
    Source(E),
    Head(CellHeadAdoptionErrorV1),
    AfterPrediction {
        cost: ExternalMcpCellPredictionAttemptV1,
        source: Box<ExternalMcpCellPredictionErrorV1>,
    },
}
impl ExternalMcpCellPredictionErrorV1 {
    pub fn attempt(&self) -> Option<&ExternalMcpCellPredictionAttemptV1> {
        match self {
            Self::AfterPrediction { cost, .. } => Some(cost),
            Self::Source(_) | Self::Head(_) => None,
        }
    }
}
impl std::fmt::Display for ExternalMcpCellPredictionErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Source(source) => write!(f, "original external source: {source}"),
            Self::Head(source) => write!(f, "current adopted head: {source}"),
            Self::AfterPrediction { source, .. } =>
                write!(f, "head attempt rejected at final admission: {source}"),
        }
    }
}
impl std::error::Error for ExternalMcpCellPredictionErrorV1 {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Source(source) => Some(source),
            Self::Head(source) => Some(source),
            Self::AfterPrediction { source, .. } => Some(source.as_ref()),
        }
    }
}
impl From<E> for ExternalMcpCellPredictionErrorV1 {
    fn from(source: E) -> Self { Self::Source(source) }
}
impl From<CellHeadAdoptionErrorV1> for ExternalMcpCellPredictionErrorV1 {
    fn from(source: CellHeadAdoptionErrorV1) -> Self { Self::Head(source) }
}

pub struct ExternalMcpCellPredictionV1 {
    output: CellHeadOutputV1,
    request_id: StableId,
    input_digest: Digest32,
    source_binding_digest: Digest32,
    attempt: ExternalMcpCellPredictionAttemptV1,
}
impl ExternalMcpCellPredictionV1 {
    pub fn output(&self) -> &CellHeadOutputV1 { &self.output }
    pub fn request_id(&self) -> &StableId { &self.request_id }
    pub fn input_digest(&self) -> Digest32 { self.input_digest }
    pub fn source_binding_digest(&self) -> Digest32 { self.source_binding_digest }
    pub fn attempt(&self) -> &ExternalMcpCellPredictionAttemptV1 { &self.attempt }
    pub const fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}

impl ExternalMcpCellObservationV1 {
    /// Both original source capabilities are freshly read from their actual
    /// owners. They may have different owners, but must name the same admitted
    /// consumer/workspace/parameter scope. A new source cannot revive a revoked
    /// training source, and a valid training source cannot authorize a new one.
    /// Current bundle/state/artifact checks and expiry checks are repeated after
    /// I/O and arithmetic. No distributed source lock is claimed.
    pub async fn predict_adopted(&self, next_source_owner: &CognitiveStore,
        training_source_owner: &CognitiveStore, adopted: &ExternalMcpAdoptedCellHeadV1,
        current: &mut CurrentAdoptedCellHeadV1<'_>)
        -> Result<ExternalMcpCellPredictionV1, ExternalMcpCellPredictionErrorV1>
    {
        if self.source_use().consumer() != adopted.training_source_use().consumer()
            || self.source_use().purpose() != adopted.training_source_use().purpose()
            || current.scope().agent_id.as_str() != self.source_use().consumer().agent_id().as_str()
            || current.receipt() != adopted.receipt()
        { return Err(E::Binding("external next source and original adopted learning scope").into()); }
        self.revalidate_source(next_source_owner).await?;
        adopted.revalidate_source(training_source_owner).await?;
        let original = self.replay.read_observation(next_source_owner).await.map_err(E::from)?;
        let bytes = original.request_payload();
        if bytes.is_empty() || bytes.len() > 4096 {
            return Err(E::Binding("complete external request exceeds input profile").into());
        }
        let input = bytes.iter().map(|byte| i64::from(*byte) << 16).collect::<Vec<_>>();
        let request = SharedEncoderRequestV1 {
            request_id: stable_id(original.request_id())?,
            generation: self.features.generation(), encoder_digest: self.features.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&input), input_features_q24: input,
        };
        self.source_use().revalidate_time_window(unix_seconds()?).map_err(E::from)?;
        adopted.require_live_window()?;
        let began = Instant::now();
        let result = current.predict_with_source_windows(&request, &self.features,
            &[self.source_use(), adopted.training_source_use()]);
        let returned = result.is_ok();
        let finish = async {
            let output = result?;
            self.revalidate_source(next_source_owner).await?;
            adopted.revalidate_source(training_source_owner).await?;
            current.revalidate()?;
            self.source_use().revalidate_time_window(unix_seconds()?).map_err(E::from)?;
            adopted.require_live_window()?;
            Ok::<_, ExternalMcpCellPredictionErrorV1>(output)
        }.await;
        let attempt = ExternalMcpCellPredictionAttemptV1 { owner_calls: 1,
            output_returned_before_final_source_admission: returned,
            elapsed_micros: u64::try_from(began.elapsed().as_micros()).unwrap_or(u64::MAX) };
        let output = finish.map_err(|source| ExternalMcpCellPredictionErrorV1::AfterPrediction {
            cost: attempt.clone(), source: Box::new(source),
        })?;
        Ok(ExternalMcpCellPredictionV1 {
            output, request_id: request.request_id, input_digest: request.input_digest,
            source_binding_digest: self.replay.binding_digest(), attempt,
        })
    }
}
