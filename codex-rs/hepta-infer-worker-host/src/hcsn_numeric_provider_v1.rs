//! Actual fixed-affine provider material for the existing authorized worker.
//! Selection/source facts are data; FinalUse and control admission remain real
//! external owners. No unsigned arbitrary-backend entry or implicit retry.

use std::sync::Arc;
use std::time::Instant;

use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_neuron::CellEncodingRequestV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellInputEncoderV1;
use codex_hepta_neuron::CellPreparedDispatchV1;
use codex_hepta_neuron::HcsnNumeric32BoundInputV1;
use codex_hepta_neuron::HcsnNumeric32ProfileV1;
use codex_hepta_neuron::HcsnProjectedNumeric32KernelV1;
use codex_hepta_neuron::HcsnQ24Affine32V1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::NumericProfileDefinitionV1;
use codex_hepta_types::NumericProfileV1;
use codex_hepta_types::StableId;

use crate::HcsnNumeric32RuntimeV1;
use crate::SequenceProviderErrorV1;
use crate::SequenceReaderDispatchV1;
use crate::SequenceReaderPlanContextV1;
use crate::neuron_microbatch::NeuronFeatureBackendV2;
use crate::neuron_microbatch::NeuronFeatureDispatchV2;
use crate::neuron_microbatch::NeuronFeatureObservedV2;
use crate::neuron_microbatch::NeuronFeaturePlanV2;
use crate::neuron_microbatch::NeuronFrozenFeatureV1;
use crate::neuron_microbatch::NeuronMicrobatchErrorV1;
use crate::neuron_microbatch::NeuronSnapshotIdentityV1;
use crate::neuron_microbatch::SequenceHostMaterialV1;
use crate::sequence_reader_runtime_v1::sample_process_rss;
use crate::sequence_reader_runtime_v1::unix_ms;

/// Original input/fact plus the host's independently admitted principal/epoch
/// mapping and expiry. Constructing this value does not authenticate any of them.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnNumeric32SourceV1 {
    event: HcsnNumeric32BoundInputV1,
    subject_id: StableId,
    authority_epoch: u64,
    expires_at_unix_ms: u64,
}

impl HcsnNumeric32SourceV1 {
    pub fn bind(
        event: HcsnNumeric32BoundInputV1,
        subject_id: StableId,
        authority_epoch: u64,
        expires_at_unix_ms: u64,
    ) -> Result<Self, SequenceProviderErrorV1> {
        if authority_epoch == 0 || expires_at_unix_ms == 0 {
            return Err(SequenceProviderErrorV1::IncompatibleSource);
        }
        Ok(Self {
            event,
            subject_id,
            authority_epoch,
            expires_at_unix_ms,
        })
    }
    pub fn event(&self) -> &HcsnNumeric32BoundInputV1 {
        &self.event
    }
    pub fn subject_id(&self) -> &StableId {
        &self.subject_id
    }
    pub fn expires_at_unix_ms(&self) -> u64 {
        self.expires_at_unix_ms
    }

    fn digest(&self) -> Digest32 {
        let input = self.event.input();
        Digest32::of_parts(&[
            b"hepta.numeric-affine32.source-use.v1\0",
            &(self.subject_id.as_str().len() as u64).to_be_bytes(),
            self.subject_id.as_str().as_bytes(),
            &self.authority_epoch.to_be_bytes(),
            &self.expires_at_unix_ms.to_be_bytes(),
            input.scope.digest().as_array(),
            input.source_frontier.as_array(),
            self.event.source_fact().as_array(),
            self.event.conversion().evidence_digest.as_array(),
            Digest32::of_bytes(&input.observation).as_array(),
        ])
    }
}

pub struct HcsnNumeric32ProviderV1 {
    projection: HcsnQ24Affine32V1,
    selected_runtime: HcsnNumeric32RuntimeV1,
    generation: Generation,
    runtime: NeuronModelRuntimeTupleV1,
}

impl HcsnNumeric32ProviderV1 {
    pub fn bind(
        model_id: StableId,
        generation: Generation,
        projection: HcsnQ24Affine32V1,
        selected_runtime: HcsnNumeric32RuntimeV1,
    ) -> Result<Self, SequenceProviderErrorV1> {
        let manifest = Digest32::of_parts(&[
            b"hepta.numeric-affine32.manifest.v1\0",
            model_id.as_str().as_bytes(),
            &generation.get().to_be_bytes(),
            projection.head_digest().as_array(),
            selected_runtime.runtime_digest().as_array(),
        ]);
        let quantization =
            NumericProfileDefinitionV1::canonical(NumericProfileV1::SignedQ24NearestTiesEven)
                .map_err(|_| SequenceProviderErrorV1::InvalidPlan)?
                .digest();
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id,
            model_manifest_digest: manifest,
            weights_digest: projection.weights_digest(),
            tokenizer_digest: Digest32::of_bytes(b"hepta.numeric32.explicit-input.no-tokenizer.v1"),
            preprocessor_digest: projection.input_profile().encoder_digest(),
            quantization_digest: quantization,
            runtime_digest: selected_runtime.runtime_digest(),
            device_digest: selected_runtime.device_profile_digest(),
        };
        Ok(Self {
            projection,
            selected_runtime,
            generation,
            runtime,
        })
    }
    pub fn runtime(&self) -> &NeuronModelRuntimeTupleV1 {
        &self.runtime
    }
    pub fn runtime_profile(&self) -> &HcsnNumeric32RuntimeV1 {
        &self.selected_runtime
    }
    pub fn projection(&self) -> &HcsnQ24Affine32V1 {
        &self.projection
    }

    fn validate_request(
        &self,
        source: &HcsnNumeric32SourceV1,
        request: &NeuronFeatureRequestV1,
    ) -> Result<(), SequenceProviderErrorV1> {
        let input = source.event.input();
        let encoded =
            <HcsnNumeric32ProfileV1 as CellInputEncoderV1<HcsnProjectedNumeric32KernelV1>>::encode(
                self.projection.input_profile(),
                &CellEncodingRequestV1 {
                    scope: &input.scope,
                    source_frontier: input.source_frontier,
                    encoder_digest: self.projection.input_profile().encoder_digest(),
                    observation: &input.observation,
                    checkpoint: None,
                },
            )
            .map_err(|_| SequenceProviderErrorV1::IncompatibleSource)?;
        if request.generation != self.generation
            || request.model_id != self.runtime.model_id
            || request.encoder_digest != encoded.encoder_digest
            || request.head_digest != self.projection.head_digest()
            || request.weights_digest != self.projection.weights_digest()
            || request.input_digest.is_zero()
            || request.expected_output_width != 32
            || request.feature_vector_q24 != encoded.feature_vector_q24
        {
            return Err(SequenceProviderErrorV1::InvalidPlan);
        }
        Ok(())
    }

    pub(crate) fn validate_prepared(
        &self,
        source: &HcsnNumeric32SourceV1,
        prepared: &CellPreparedDispatchV1<HcsnProjectedNumeric32KernelV1>,
    ) -> Result<(), CellExecutionError> {
        self.validate_request(source, &prepared.feature_request())
            .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
        let r = prepared.runtime();
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: r.model_id.clone(),
            model_manifest_digest: r.model_manifest_digest,
            weights_digest: r.weights_digest,
            tokenizer_digest: r.tokenizer_digest,
            preprocessor_digest: r.preprocessor_digest,
            quantization_digest: r.quantization_digest,
            runtime_digest: r.runtime_digest,
            device_digest: r.device_digest,
        };
        if prepared.input() != source.event.input()
            || runtime != self.runtime
            || r.normalization_digest
                != self
                    .projection
                    .output_profile()
                    .target_schema()
                    .normalization_digest
        {
            return Err(CellExecutionError::EncodingMismatch);
        }
        Ok(())
    }

    /// Proposal only. The original Cell operation remains input_digest; source
    /// provenance is independently bound as snapshot.source_digest. Expiry is
    /// not extended by historical reconstruction, and execution checks real time.
    pub fn freeze_plan(
        &self,
        source: &HcsnNumeric32SourceV1,
        request: &NeuronFeatureRequestV1,
        context: &SequenceReaderPlanContextV1,
    ) -> Result<NeuronFeaturePlanV2, SequenceProviderErrorV1> {
        self.validate_request(source, request)?;
        let input = source.event.input();
        if context.request_id != request.request_id
            || context.scope_digest != input.scope.digest()
            || context.ndu_snapshot_digest != input.ndu_snapshot_digest
            || context.deadline_unix_ms > source.expires_at_unix_ms
        {
            return Err(SequenceProviderErrorV1::InvalidPlan);
        }
        let snapshot = NeuronFrozenFeatureV1::freeze(
            NeuronSnapshotIdentityV1 {
                subject_id: source.subject_id.clone(),
                scope_digest: context.scope_digest,
                ndu_snapshot_digest: context.ndu_snapshot_digest,
                generation: self.generation,
                authority_epoch: source.authority_epoch,
                encoder_digest: self.projection.input_profile().encoder_digest(),
                tokenizer_digest: self.runtime.tokenizer_digest,
                normalizer_digest: self
                    .projection
                    .input_profile()
                    .target_schema()
                    .normalization_digest,
                source_digest: source.digest(),
            },
            request.feature_vector_q24.clone(),
        )
        .map_err(|_| SequenceProviderErrorV1::InvalidPlan)?;
        NeuronFeaturePlanV2::freeze(
            context.worker_id.clone(),
            Arc::new(snapshot),
            context.deadline_unix_ms,
            context.reservation_id.clone(),
            request.clone(),
            self.runtime.clone(),
        )
        .map_err(|_| SequenceProviderErrorV1::InvalidPlan)
    }

    pub(crate) fn bind_request<'a, F>(
        &'a self,
        source: &'a HcsnNumeric32SourceV1,
        request: NeuronFeatureRequestV1,
        before_compute: F,
    ) -> BoundNumeric32MaterialV1<'a, F> {
        BoundNumeric32MaterialV1 {
            provider: self,
            source,
            request,
            before_compute,
        }
    }
}

pub(crate) struct BoundNumeric32MaterialV1<'a, F> {
    provider: &'a HcsnNumeric32ProviderV1,
    source: &'a HcsnNumeric32SourceV1,
    request: NeuronFeatureRequestV1,
    before_compute: F,
}

impl<F: FnMut() -> Result<(), NeuronMicrobatchErrorV1>> SequenceHostMaterialV1
    for BoundNumeric32MaterialV1<'_, F>
{
    fn freeze_plan(
        &self,
        context: &SequenceReaderPlanContextV1,
    ) -> Result<NeuronFeaturePlanV2, SequenceProviderErrorV1> {
        self.provider
            .freeze_plan(self.source, &self.request, context)
    }
    fn run_authorized(
        &mut self,
        dispatch: SequenceReaderDispatchV1<'_>,
    ) -> Result<NeuronFeatureReceiptV1, SequenceProviderErrorV1> {
        let plan = self.freeze_plan(dispatch.context)?;
        let mut backend = Numeric32BackendV1 {
            provider: self.provider,
            source: self.source,
            request: &self.request,
            before_compute: &mut self.before_compute,
        };
        dispatch
            .worker
            .run_authorized_feature_v2(
                NeuronFeatureDispatchV2 {
                    control: dispatch.control,
                    plan: &plan,
                    signed: dispatch.signed,
                },
                &mut backend,
                dispatch.resources,
            )
            .map_err(SequenceProviderErrorV1::Control)
    }
}

struct Numeric32BackendV1<'a, F> {
    provider: &'a HcsnNumeric32ProviderV1,
    source: &'a HcsnNumeric32SourceV1,
    request: &'a NeuronFeatureRequestV1,
    before_compute: &'a mut F,
}

impl<F: FnMut() -> Result<(), NeuronMicrobatchErrorV1>> NeuronFeatureBackendV2
    for Numeric32BackendV1<'_, F>
{
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        selected: &NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1> {
        if request != self.request || selected != self.provider.runtime() {
            return Err(NeuronMicrobatchErrorV1::BackendOutputMismatch);
        }
        if unix_ms().map_err(|_| NeuronMicrobatchErrorV1::ClockUnavailable)?
            >= self.source.expires_at_unix_ms
        {
            return Err(NeuronMicrobatchErrorV1::DeadlineExpired);
        }
        // Both WAL intents and the real FinalUse effect fence already exist.
        // The original Cell clock is sampled here, without another write/await.
        (self.before_compute)()?;
        let started = Instant::now();
        let drive = self
            .provider
            .projection
            .project(&request.feature_vector_q24)
            .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?
            .to_vec();
        let prediction = vec![0; 32];
        let resident =
            sample_process_rss().map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        let latency = u64::try_from(started.elapsed().as_micros())
            .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        Ok(NeuronFeatureObservedV2 {
            runtime: self.provider.runtime.clone(),
            observation: NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: drive,
                prediction_q24: prediction,
                // Known numeric Vec payload, not sampler/host allocation or a peak.
                observed_memory_bytes: resident,
                transient_allocation_bytes: (2 * 32 * std::mem::size_of::<i64>()) as u64,
                // The synchronous provider has no internal waiting queue. Actual
                // Cell admission/issuer/worker wait is separately persisted by Cell.
                queue_age_micros: 0,
                latency_micros: latency,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        })
    }
}
