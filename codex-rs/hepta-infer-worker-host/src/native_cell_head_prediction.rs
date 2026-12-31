//! Original independently captured next request consumes the actually adopted
//! head. This advisory readout neither replaces the teacher turn nor dispatches
//! an effect; the original source and every current owner are rechecked.
use std::time::Instant;
use codex_hepta_agentd::{CellHeadAdoptionErrorV1, CurrentAdoptedCellHeadV1};
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_neuron::{CellHeadOutputV1, SharedEncoderRequestV1,
    canonical_shared_encoder_input_digest_v1};
use codex_hepta_types::{AuthorityPosture, Digest32, StableId};
use super::{E, NativeAdoptedCellHeadV1, NativeCellReplayProfileV1, NativeReplayCellObservationV1, binding};

/// Counts this owner API attempt, not completed head arithmetic or past Encoder
/// work. Elapsed time includes the final source/current admission checks.
#[derive(Clone, Debug)]
pub struct NativeCellHeadPredictionAttemptV1 {
    owner_calls: u64,
    output_returned_before_final_source_admission: bool,
    elapsed_micros: u64,
}
impl NativeCellHeadPredictionAttemptV1 {
    pub fn owner_calls(&self) -> u64 { self.owner_calls }
    pub fn output_returned_before_final_source_admission(&self) -> bool {
        self.output_returned_before_final_source_admission
    }
    pub fn elapsed_micros(&self) -> u64 { self.elapsed_micros }
}

#[derive(Debug)]
pub enum NativeCellHeadPredictionErrorV1 {
    Source(E),
    Head(CellHeadAdoptionErrorV1),
    AfterPrediction {
        cost: NativeCellHeadPredictionAttemptV1,
        source: Box<NativeCellHeadPredictionErrorV1>,
    },
}
impl NativeCellHeadPredictionErrorV1 {
    pub fn attempt(&self) -> Option<&NativeCellHeadPredictionAttemptV1> {
        match self { Self::AfterPrediction { cost, .. } => Some(cost), _ => None }
    }
}


impl std::fmt::Display for NativeCellHeadPredictionErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Source(source) => write!(f, "original Native source: {source}"),
            Self::Head(source) => write!(f, "current adopted head: {source}"),
            Self::AfterPrediction { source, .. } =>
                write!(f, "head attempt rejected at final admission: {source}"),
        }
    }
}
impl std::error::Error for NativeCellHeadPredictionErrorV1 {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Source(source) => Some(source),
            Self::Head(source) => Some(source),
            Self::AfterPrediction { source, .. } => Some(source.as_ref()),
        }
    }
}
impl From<E> for NativeCellHeadPredictionErrorV1 {
    fn from(source: E) -> Self { Self::Source(source) }
}
impl From<CellHeadAdoptionErrorV1> for NativeCellHeadPredictionErrorV1 {
    fn from(source: CellHeadAdoptionErrorV1) -> Self { Self::Head(source) }
}

pub struct NativeCellHeadPredictionV1 {
    output: CellHeadOutputV1,
    request_id: StableId,
    input_digest: Digest32,
    source_binding_digest: Digest32,
    attempt: NativeCellHeadPredictionAttemptV1,
}
impl NativeCellHeadPredictionV1 {
    pub fn output(&self) -> &CellHeadOutputV1 { &self.output }
    pub fn request_id(&self) -> &StableId { &self.request_id }
    pub fn input_digest(&self) -> Digest32 { self.input_digest }
    pub fn source_binding_digest(&self) -> Digest32 { self.source_binding_digest }
    pub fn attempt(&self) -> &NativeCellHeadPredictionAttemptV1 { &self.attempt }
    pub const fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}

impl NativeReplayCellObservationV1 {
    pub async fn predict_adopted(
        &self,
        store: &CognitiveStore,
        control: &DurableInferenceControl,
        profile: &NativeCellReplayProfileV1,
        adopted: &NativeAdoptedCellHeadV1,
        current: &mut CurrentAdoptedCellHeadV1<'_>,
    ) -> Result<NativeCellHeadPredictionV1, NativeCellHeadPredictionErrorV1> {
        if self.source_use().consumer() != profile.consumer()
            || self.source_use().purpose() != profile.purpose()
            || current.scope().agent_id.as_str() != profile.consumer().agent_id().as_str()
            || current.receipt() != adopted.receipt()
        {
            return Err(E::Binding("next original Replay consumer and scope").into());
        }
        self.revalidate_source(store).await?;
        adopted.revalidate_source(store).await?;
        let observed = self.replay.read_observation(store).await.map_err(E::from)?;
        let (record, _) = binding::original_record(&observed, control)?;
        let input = binding::complete_request_input(&observed)?;
        let request = SharedEncoderRequestV1 {
            request_id: binding::stable_id(&record.request.request_id)?,
            generation: self.features.generation(),
            encoder_digest: self.features.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_features_q24: input,
        };
        self.source_use().revalidate_time_window(binding::unix_seconds()?).map_err(E::from)?;
        adopted.require_live_window()?;
        let began = Instant::now();
        let result = current.predict_with_source_windows(&request, &self.features,
            &[self.source_use(), adopted.training_source_use()]);
        let returned = result.is_ok();
        let finish = async {
            let output = result?;
            self.revalidate_source(store).await?;
            adopted.revalidate_source(store).await?;
            current.revalidate()?;
            self.source_use().revalidate_time_window(binding::unix_seconds()?).map_err(E::from)?;
            adopted.require_live_window()?;
            Ok::<_, NativeCellHeadPredictionErrorV1>(output)
        }.await;
        let attempt = NativeCellHeadPredictionAttemptV1 {
            owner_calls: 1,
            output_returned_before_final_source_admission: returned,
            elapsed_micros: u64::try_from(began.elapsed().as_micros()).unwrap_or(u64::MAX),
        };
        let output = finish.map_err(|source| NativeCellHeadPredictionErrorV1::AfterPrediction {
            cost: attempt.clone(), source: Box::new(source),
        })?;
        Ok(NativeCellHeadPredictionV1 {
            output, request_id: request.request_id, input_digest: request.input_digest,
            source_binding_digest: self.replay.binding_digest(), attempt,
        })
    }
}
