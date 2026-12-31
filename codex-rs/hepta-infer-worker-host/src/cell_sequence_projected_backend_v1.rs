//! Execution of the selected ordered projection before the original worker
//! records its actual feature result. No stored scalar receipt is reused.

use std::sync::Arc;
use std::time::Instant;

use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;

use super::CellSequenceTypedReaderV1;
use super::SequenceProviderErrorV1;
use super::super::SequenceReaderBackend;
use super::super::SequenceReaderDispatchV1;
use super::super::SequenceReaderPlanContextV1;
use crate::neuron_microbatch::NeuronFeatureBackendV2;
use crate::neuron_microbatch::NeuronFeatureDispatchV2;
use crate::neuron_microbatch::NeuronFeatureObservedV2;
use crate::neuron_microbatch::NeuronFeaturePlanV2;
use crate::neuron_microbatch::NeuronFrozenFeatureV1;
use crate::neuron_microbatch::NeuronMicrobatchErrorV1;
use crate::neuron_microbatch::NeuronSnapshotIdentityV1;
use crate::neuron_microbatch::SequenceHostMaterialV1;
use crate::sequence_reader_runtime_v1::sample_process_rss;

impl<'source> CellSequenceTypedReaderV1<'source> {
    /// Proposal only. Projection enters both the complete source-use binding
    /// and the actual runtime. The Cell operation's request digest remains
    /// original; its frozen definition already contains this runtime identity.
    pub fn freeze_cell_plan(
        &self,
        request: &NeuronFeatureRequestV1,
        context: &SequenceReaderPlanContextV1,
    ) -> Result<NeuronFeaturePlanV2, SequenceProviderErrorV1> {
        self.validate_request(request)?;
        let profile = &self.profile;
        if context.request_id != request.request_id
            || context.deadline_unix_ms > profile.provider.sequence.expires_at_ms()
        {
            return Err(SequenceProviderErrorV1::InvalidPlan);
        }
        let identity = &profile.provider.sequence.identity().base;
        let snapshot = NeuronFrozenFeatureV1::freeze(
            NeuronSnapshotIdentityV1 {
                subject_id: identity.principal_id.clone(),
                scope_digest: context.scope_digest,
                ndu_snapshot_digest: context.ndu_snapshot_digest,
                generation: identity.generation,
                authority_epoch: identity.authority_epoch,
                encoder_digest: identity.encoder_digest,
                tokenizer_digest: identity.tokenizer_digest,
                normalizer_digest: identity.normalizer_digest,
                source_digest: self.source_binding(),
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
            profile.runtime.clone(),
        )
        .map_err(|_| SequenceProviderErrorV1::InvalidPlan)
    }

    pub(super) fn validate_request(
        &self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<(), SequenceProviderErrorV1> {
        let mut expected = self.profile.provider.request(request.request_id.clone());
        expected.input_digest = request.input_digest;
        expected.head_digest = self.profile.head_digest();
        expected.expected_output_width = self.profile.output_width();
        if request.input_digest.is_zero() || request != &expected {
            return Err(SequenceProviderErrorV1::InvalidPlan);
        }
        Ok(())
    }

    pub(crate) fn bind_request<F>(
        &self,
        request: NeuronFeatureRequestV1,
        before_compute: F,
    ) -> BoundProjectedMaterialV1<'_, 'source, F> {
        BoundProjectedMaterialV1 { reader: self, request, before_compute }
    }
}

pub(crate) struct BoundProjectedMaterialV1<'a, 'source, F> {
    reader: &'a CellSequenceTypedReaderV1<'source>,
    request: NeuronFeatureRequestV1,
    before_compute: F,
}

impl<F: FnMut() -> Result<(), NeuronMicrobatchErrorV1>> SequenceHostMaterialV1
    for BoundProjectedMaterialV1<'_, '_, F>
{
    fn freeze_plan(
        &self,
        context: &SequenceReaderPlanContextV1,
    ) -> Result<NeuronFeaturePlanV2, SequenceProviderErrorV1> {
        self.reader.freeze_cell_plan(&self.request, context)
    }

    fn run_authorized(
        &mut self,
        dispatch: SequenceReaderDispatchV1<'_>,
    ) -> Result<NeuronFeatureReceiptV1, SequenceProviderErrorV1> {
        let plan = self.freeze_plan(dispatch.context)?;
        let mut backend = ProjectedBackendV1 {
            reader: self.reader,
            request: &self.request,
            before_compute: &mut self.before_compute,
        };
        dispatch.worker.run_authorized_feature_v2(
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

struct ProjectedBackendV1<'a, 'source, F> {
    reader: &'a CellSequenceTypedReaderV1<'source>,
    request: &'a NeuronFeatureRequestV1,
    before_compute: &'a mut F,
}

impl<F: FnMut() -> Result<(), NeuronMicrobatchErrorV1>> NeuronFeatureBackendV2
    for ProjectedBackendV1<'_, '_, F>
{
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        selected_runtime: &NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1> {
        let profile = &self.reader.profile;
        self.reader.validate_request(request)
            .map_err(|_| NeuronMicrobatchErrorV1::BackendOutputMismatch)?;
        if request != self.request || selected_runtime != &profile.runtime {
            return Err(NeuronMicrobatchErrorV1::BackendOutputMismatch);
        }
        let scalar_request = profile.provider.request(request.request_id.clone());
        // Both real intent writes and Unix/FinalUse checks have completed.
        // Retain the same Cell queue boundary before any numerical work.
        (self.before_compute)()?;
        let began = Instant::now();
        let mut scalar = SequenceReaderBackend { provider: profile.provider }
            .execute_feature(&scalar_request, &profile.provider.runtime)?;
        let [score] = scalar.observation.drive_q24.as_slice() else {
            return Err(NeuronMicrobatchErrorV1::BackendOutputMismatch);
        };
        if scalar.observation.prediction_q24 != [0] {
            return Err(NeuronMicrobatchErrorV1::BackendOutputMismatch);
        }
        // Exact local-coordinate projection of y = scalar * e_global_axis.
        // Coordinates absent from this child receive zero, in frozen order.
        let drive = profile.indices.iter().map(|&index| {
            if index == profile.global_drive_index { *score } else { 0 }
        }).collect();
        scalar.observation.drive_q24 = drive;
        scalar.observation.prediction_q24 = vec![0; profile.output_width()];
        scalar.observation.head_digest = profile.head_digest();
        scalar.runtime = profile.runtime.clone();
        scalar.observation.observed_memory_bytes =
            sample_process_rss().map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        scalar.observation.transient_allocation_bytes +=
            ((2 * profile.output_width() + 2 + 2 * scalar_request.feature_vector_q24.len())
                * std::mem::size_of::<i64>()) as u64;
        scalar.observation.latency_micros = u64::try_from(began.elapsed().as_micros())
            .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        Ok(scalar)
    }
}
