//! Freeze the original Native request and selected numerical material for a
//! distinct, independently granted physical Encoder operation. No grant is made.
use std::sync::Arc;
use codex_hepta_agentd::{CurrentNativeQ24EncoderV1, NativeQ24EncoderBindingV1, NativeQ24EncoderMaterialV1};
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_neuron::{SharedEncoderRequestV1, canonical_shared_encoder_input_digest_v1};
use codex_hepta_types::{Digest32, StableId};
use crate::neuron_microbatch::{NeuronBatchHeadV1, NeuronFrozenFeatureV1, NeuronMicrobatchPlanV1, NeuronSnapshotIdentityV1};
use crate::sequence_reader_runtime_v1::unix_ms;
use super::{NativeQ24EncoderErrorV1 as E, NativeQ24EncoderRuntimeV1};
use super::kernel::Kernel;
use super::super::{NativeCellReplayProfileV1, binding};
use super::super::super::NativeReplayTurnV1;

/// Existing owner selections. These values propose a scope/reservation; the
/// actual signed FinalUse authority and actual worker must independently agree.
pub struct NativeQ24EncoderPlanContextV1 {
    pub worker_id: StableId,
    pub reservation_id: StableId,
    pub scope_digest: Digest32,
    pub ndu_snapshot_digest: Digest32,
    pub authority_epoch: u64,
    pub deadline_unix_ms: u64,
}

pub struct PreparedNativeQ24EncoderV1<'a> {
    pub(super) session: CurrentNativeQ24EncoderV1<'a>,
    pub(super) material: NativeQ24EncoderMaterialV1,
    pub(super) replay: NativeReplayTurnV1,
    pub(super) source_owner: CognitiveStore,
    pub(super) request: SharedEncoderRequestV1,
    pub(super) plan: NeuronMicrobatchPlanV1,
    pub(super) runtime: NativeQ24EncoderRuntimeV1,
    pub(super) kernel: Kernel,
    pub(super) identity: SharedFeatureIdentityV2,
    pub(super) snapshot_digest: Digest32,
    pub(super) deadline: u64,
}

impl NativeReplayTurnV1 {
    /// No projection/body is evaluated here. The exact prepared plan is sent
    /// through the existing real issuer; caller-supplied digests are not permits.
    pub async fn prepare_native_q24_encoder<'a>(
        &self, source_owner: &CognitiveStore, original_control: &DurableInferenceControl,
        profile: &NativeCellReplayProfileV1, mut session: CurrentNativeQ24EncoderV1<'a>,
        runtime: NativeQ24EncoderRuntimeV1, context: NativeQ24EncoderPlanContextV1,
    ) -> Result<PreparedNativeQ24EncoderV1<'a>, E> {
        if self.source_use().consumer() != profile.consumer()
            || self.source_use().purpose() != profile.purpose()
        { return Err(E::Binding("original Replay profile scope")); }
        let observed = self.read_observation(source_owner).await?;
        let (record, record_digest) = binding::original_record(&observed, original_control)?;
        let material = session.material(unix_ms()?)?;
        let target = material.binding();
        let input = binding::complete_request_input(&observed)?;
        if input.len() > target.input_capacity() {
            return Err(E::Binding("complete request exceeds declared base width"));
        }
        let request = SharedEncoderRequestV1 {
            request_id: binding::stable_id(&record.request.request_id)?,
            generation: target.generation(), encoder_digest: target.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&input), input_features_q24: input,
        };
        let source_expires = u64::try_from(self.source_use().expires_at_unix_seconds())
            .ok().and_then(|value| value.checked_mul(/*rhs*/ 1000))
            .ok_or(E::Binding("source expiry conversion"))?;
        let now = unix_ms()?;
        if context.deadline_unix_ms <= now || context.deadline_unix_ms > source_expires {
            return Err(E::Binding("new physical deadline and original Replay window"));
        }
        let kernel = Kernel::new(&material)?;
        let pins = kernel.pins();
        let source_digest = Digest32::of_parts(&[
            b"hepta.native-q24.original-source-selected-physical-input.v1\0",
            self.binding_digest().as_array(), record_digest.as_array(),
            target.digest().as_array(), request.input_digest.as_array(),
            &(request.input_features_q24.len() as u64).to_be_bytes(),
            kernel.digest().as_array(), runtime.runtime_digest().as_array(),
            runtime.device_profile_digest().as_array(),
        ]);
        let subject_id = binding::stable_id(self.source_use().consumer().agent_id().as_str())?;
        let identity = SharedFeatureIdentityV2 {
            principal_id: subject_id.clone(),
            purpose_id: binding::stable_id("native-cell.replay-q24-encoder.v1")?,
            scope_id: binding::stable_id(&context.scope_digest.to_string())?,
            generation: request.generation, authority_epoch: context.authority_epoch,
            encoder_digest: pins.encoder_digest, tokenizer_digest: pins.tokenizer_digest,
            preprocessor_digest: pins.preprocessor_digest, normalizer_digest: pins.normalizer_digest,
            quantization_digest: pins.quantization_digest,
            source_frontier_digest: self.binding_digest(), input_digest: request.input_digest,
        };
        let snapshot = Arc::new(NeuronFrozenFeatureV1::freeze(NeuronSnapshotIdentityV1 {
            subject_id, scope_digest: context.scope_digest,
            ndu_snapshot_digest: context.ndu_snapshot_digest, generation: request.generation,
            authority_epoch: context.authority_epoch, encoder_digest: request.encoder_digest,
            tokenizer_digest: pins.tokenizer_digest, normalizer_digest: pins.normalizer_digest, source_digest,
        }, request.input_features_q24.clone())?);
        let snapshot_digest = snapshot.semantic_digest();
        let plan = NeuronMicrobatchPlanV1::freeze(context.worker_id, snapshot,
            context.deadline_unix_ms, vec![NeuronBatchHeadV1 {
                request_id: request.request_id.clone(), reservation_id: context.reservation_id,
                // Numeric encoder operator, not the downstream Cell action head.
                head_digest: kernel.digest(), expected_width: target.feature_width(),
            }])?;
        source_owner.revalidate_shared_experience(self.source_use()).await?;
        super::require_live_source(self, context.deadline_unix_ms, unix_ms()?)?;
        if session.current_binding(unix_ms()?)? != *target {
            return Err(E::Binding("material changed during original-source preparation"));
        }
        let now = unix_ms()?;
        session.revalidate_readback(now)?;
        super::require_live_source(self, context.deadline_unix_ms, now)?;
        Ok(PreparedNativeQ24EncoderV1 { session, material, replay: self.clone(),
            source_owner: source_owner.clone(), request, plan,
            runtime, kernel, identity, snapshot_digest, deadline: context.deadline_unix_ms })
    }
}

impl PreparedNativeQ24EncoderV1<'_> {
    pub fn plan(&self) -> &NeuronMicrobatchPlanV1 { &self.plan }
    pub fn request(&self) -> &SharedEncoderRequestV1 { &self.request }
    pub fn weight_binding(&self) -> &NativeQ24EncoderBindingV1 { self.material.binding() }
    pub fn runtime(&self) -> &NativeQ24EncoderRuntimeV1 { &self.runtime }
    pub fn source_binding_digest(&self) -> Digest32 { self.replay.binding_digest() }
}
