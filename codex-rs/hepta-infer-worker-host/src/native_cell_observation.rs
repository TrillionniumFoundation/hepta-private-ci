//! Explicit Native Replay -> one request-bound, non-authorizing Cell observation.
//! No CLI installation, source grant, model loading, training permission or
//! adoption is added. The selected real backend must implement the declared
//! complete-request byte profile; arbitrary drivers are not model attestations.

use std::time::Instant;

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::{NativeMcpProjectionAttemptV1, NativeMcpSingleCallLabelV1,
    TrajectoryHeadErrorV1, native_mcp_single_call_schema_v1};
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::TrajectoryHeadBatchV1;
use codex_hepta_neuron::TrajectoryHeadObservationV1;
use codex_hepta_neuron::TrajectoryHeadSampleV1;
use codex_hepta_neuron::TrajectoryProjectionV1;
use codex_hepta_neuron::TrajectorySourceV1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::NativeReplayTurnV1;

#[path = "native_cell_observation_binding.rs"]
mod binding;
#[path = "native_cell_observation_error.rs"]
mod error;
#[path = "native_cell_head_proposal.rs"]
mod proposal;
pub use proposal::NativeReplayCellProposalV1;
pub use proposal::NativeAdoptedCellHeadV1;
pub use proposal::NativeCellHeadAdoptionErrorV1;
#[path = "native_cell_head_prediction.rs"]
mod prediction;
pub use prediction::NativeCellHeadPredictionAttemptV1;
pub use prediction::NativeCellHeadPredictionErrorV1;
pub use prediction::NativeCellHeadPredictionV1;
#[path = "native_q24_encoder.rs"]
mod q24_encoder;
pub use q24_encoder::NativeQ24EncoderDriverV1;
pub use q24_encoder::NativeQ24EncoderErrorV1;
pub use q24_encoder::NativeQ24EncoderPlanContextV1;
pub use q24_encoder::NativeQ24EncoderRuntimeV1;
pub use q24_encoder::NativeQ24EncoderWorkV1;
pub use q24_encoder::PreparedNativeQ24EncoderV1;
pub use error::NativeCellEncoderAttemptV1;
pub use error::NativeCellObservationErrorV1;
use NativeCellObservationErrorV1 as E;

/// Full original UTF-8 TurnStartParams serialization, one byte / 256 per Q24
/// component. This is a bounded input transport profile, not a tokenizer or a
/// claim that a pretrained backend accepts it. Longer requests are rejected.
pub use codex_hepta_agentd::native_cell_request_bytes_profile_v1;

pub fn native_cell_observation_schema_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.native-cell.original-observed-and-durable-record.v1\0")
}

#[path = "native_cell_replay_profile.rs"]
mod profile;
pub use profile::{NativeCellReplayLabelModeV1, NativeCellReplayProfileV1};

pub struct NativeCellObservationTargetV1<'a> {
    pub contract: &'a HeadLearningContractV1,
    pub cell_id: &'a StableId,
}

/// Original opaque Replay, original current-owner record, actual SharedEncoder
/// output and strict trajectory parser are all required to construct this type.
/// Returned data are advisory; later proposal/publication/use revalidate sources.
pub struct NativeReplayCellObservationV1 {
    replay: NativeReplayTurnV1,
    features: SharedFeatureBatchV1,
    batch: TrajectoryHeadBatchV1,
    source_bytes: u64,
    encoder_attempt: NativeCellEncoderAttemptV1,
    projection_attempt: Option<NativeMcpProjectionAttemptV1>,
}

impl NativeReplayTurnV1 {
    /// Exactly one existing Encoder owner call on the complete original request.
    /// The host supplies a genuinely selected/authorized backend and a contract
    /// resolved from its actual current head. This method does not load a model.
    pub async fn observe_cell_head<D: SharedEncoderDriver>(
        &self,
        store: &CognitiveStore,
        control: &DurableInferenceControl,
        profile: &NativeCellReplayProfileV1,
        encoder: &mut SharedEncoderOwnerV1<D>,
        target: NativeCellObservationTargetV1<'_>,
    ) -> Result<NativeReplayCellObservationV1, E> {
        if self.source_use().consumer() != &profile.consumer
            || self.source_use().purpose() != &profile.purpose
        {
            return Err(E::Binding("Replay consumer workspace or parameter scope"));
        }
        let observed = self.read_observation(store).await?;
        let (record, record_digest) = binding::original_record(&observed, control)?;
        let contract = target.contract;
        contract.digest().map_err(|_| E::Binding("head contract"))?;
        if encoder.encoder_digest() != contract.encoder_digest
            || encoder.generation() != contract.generation
        {
            return Err(E::Binding("actual Encoder generation or identity"));
        }
        let input = binding::complete_request_input(&observed)?;
        let request = SharedEncoderRequestV1 {
            request_id: binding::stable_id(&record.request.request_id)?,
            generation: encoder.generation(),
            encoder_digest: encoder.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_features_q24: input,
        };
        let dispatch = record.dispatch.as_ref().ok_or(E::Binding("actual dispatch"))?;
        let output = record.observation.as_ref().ok_or(E::Binding("actual terminal"))?;
        let source = TrajectorySourceV1 {
            namespace_digest: Digest32::of_parts(&[
                b"hepta.native-cell.capture-owner.v1\0",
                profile.capture_namespace.as_array(),
                observed.owner().as_str().as_bytes(),
                &observed.generation().to_be_bytes(),
            ]),
            schema_digest: match profile.label_mode {
                    NativeCellReplayLabelModeV1::FinalText => native_cell_observation_schema_v1(),
                    NativeCellReplayLabelModeV1::SingleSuccessfulMcpCall => native_mcp_single_call_schema_v1(),
                },
            host_version_digest: Digest32::of_bytes(dispatch.app_server_version.as_deref()
                .ok_or(E::Binding("actual App Server version"))?.as_bytes()),
            teacher_id: binding::stable_id(&record.request.principal_id)?,
            teacher_provider: binding::stable_id(&output.model_provider)?,
            teacher_model: binding::stable_id(&output.model)?,
            // This is the host's declared version, never a weight attestation.
            teacher_version_digest: profile.teacher_version,
            episode_id: binding::stable_id(&output.thread_id)?,
            occurrence_id: request.request_id.clone(),
        };
        // Only the original opaque replay projection may supply this label.
        // Parse and finite-map validation finish before any Encoder owner call.
        let mcp_label = match profile.label_mode {
            NativeCellReplayLabelModeV1::FinalText => None,
            NativeCellReplayLabelModeV1::SingleSuccessfulMcpCall => {
                let projection = observed.mcp_projection()
                    .ok_or(E::Binding("original Native MCP projection is absent"))?;
                let parsed = NativeMcpSingleCallLabelV1::parse(&source, record, projection.payload())
                    .map_err(E::Projection)?;
                let check = if projection.call_count() != 1 || projection.failed_call_count() != 0
                    || projection.event_count() as u64 != parsed.attempt().events_decoded() {
                    Err(E::Binding("original opaque MCP projection counters"))
                } else if profile.action_map.label_to_action.values()
                    .any(|action| !contract.action_ids.contains(action)) {
                    Err(E::Trajectory(TrajectoryHeadErrorV1::InvalidMapping))
                } else if !profile.action_map.label_to_action.contains_key(parsed.label()) {
                    Err(E::Trajectory(TrajectoryHeadErrorV1::UnknownAction))
                } else { Ok(()) };
                check.map_err(|error| error.with_projection_attempt(Some(parsed.attempt())))?;
                Some(parsed)
            }
        };
        let projection_attempt = mcp_label.as_ref().map(|value| value.attempt().clone());
        // The owner read above may have waited for I/O. It cannot extend a
        // grant's time window while binding or decoding the original record.
        self.source_use().revalidate_time_window(binding::unix_seconds()
            .map_err(|error| error.with_projection_attempt(projection_attempt.as_ref()))?)
            .map_err(|error| E::Source(error).with_projection_attempt(projection_attempt.as_ref()))?;
        let began = Instant::now();
        let encoded = encoder.encode_for_cells(&request, std::slice::from_ref(target.cell_id));
        let cost = NativeCellEncoderAttemptV1 {
            owner_calls: 1,
            elapsed_micros: u64::try_from(began.elapsed().as_micros()).unwrap_or(u64::MAX),
            input_bytes: observed.request_payload().len() as u64,
        };
        let features = encoded.map_err(|source| E::AfterEncoder {
            cost: cost.clone(), source: Box::new(E::Encoder(source)),
        }.with_projection_attempt(projection_attempt.as_ref()))?;
        let finish = async {
            store.revalidate_shared_experience(self.source_use()).await?;
            if features.request_id() != &request.request_id
                || features.input_digest() != request.input_digest
                || features.encoder_digest() != request.encoder_digest
                || features.generation() != request.generation
            {
                return Err(E::Binding("actual current invocation feature batch"));
            }
            let projection = TrajectoryProjectionV1 {
                source_record_digest: mcp_label.as_ref()
                    .map_or(record_digest, NativeMcpSingleCallLabelV1::source_record_digest),
                input_digest: request.input_digest,
                feature_digest: features.feature_digest(),
                profile_digest: Digest32::of_parts(&[
                    b"hepta.native-cell.original-request-projection.v1\0",
                    native_cell_request_bytes_profile_v1().as_array(),
                    observed.digest().as_array(),
                    self.binding_digest().as_array(),
                    observed.binding().payload_digest.as_array(),
                ]),
            };
            let observation = TrajectoryHeadObservationV1 {
                source: &source, action_map: &profile.action_map, projection: &projection,
                contract, features: &features, cell_id: target.cell_id,
            };
            let sample = match &mcp_label {
                Some(parsed) => TrajectoryHeadSampleV1::from_native_mcp_projection(&observation, parsed)?,
                None => TrajectoryHeadSampleV1::from_native(&observation, record)?,
            };
            let batch = TrajectoryHeadBatchV1::from_samples(contract, &[sample])?;
            self.source_use().revalidate_time_window(binding::unix_seconds()?)?;
            Ok::<_, E>(batch)
        }.await;
        let batch = finish.map_err(|source| E::AfterEncoder {
            cost: cost.clone(), source: Box::new(source),
        }.with_projection_attempt(projection_attempt.as_ref()))?;
        Ok(NativeReplayCellObservationV1 {
            replay: self.clone(),
            features,
            batch,
            // Exact persisted source document bytes, not an RSS estimate or a
            // claim to count backend weights, feature buffers or all work.
            source_bytes: self.source_use().memory().content.len() as u64,
            encoder_attempt: cost,
            projection_attempt,
        })
    }
}

impl NativeReplayCellObservationV1 {
    pub fn features(&self) -> &SharedFeatureBatchV1 {
        &self.features
    }

    pub fn trajectories(&self) -> &TrajectoryHeadBatchV1 {
        &self.batch
    }

    pub fn source_bytes(&self) -> u64 {
        self.source_bytes
    }

    pub fn encoder_attempt(&self) -> &NativeCellEncoderAttemptV1 {
        &self.encoder_attempt
    }

    /// Historical parsing work for this observation; proposal retries do not
    /// parse again and must not credit this retained attempt as new work.
    pub fn projection_attempt(&self) -> Option<&NativeMcpProjectionAttemptV1> {
        self.projection_attempt.as_ref()
    }

    pub fn source_use(&self) -> &codex_hepta_memory::SharedExperienceUseV1 {
        self.replay.source_use()
    }

    pub fn source_binding_digest(&self) -> Digest32 {
        self.replay.binding_digest()
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// No clone or retained numeric row is a live source grant.
    pub async fn revalidate_source(&self, store: &CognitiveStore) -> Result<(), E> {
        store.revalidate_shared_experience(self.source_use()).await?;
        self.source_use().revalidate_time_window(binding::unix_seconds()?)?;
        Ok(())
    }
}
