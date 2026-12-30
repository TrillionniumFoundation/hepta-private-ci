//! A declared scalar-axis Cell model over the original admitted Reader source.
//! The profile is fixed before execution; no scalar receipt is relabelled.

use std::sync::Arc;
use std::time::Instant;

use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_neuron::CellEncodedInputV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellPreparedDispatchV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::SequenceProviderErrorV1;
use super::SequenceReaderBackend;
use super::SequenceReaderDispatchV1;
use super::SequenceReaderPlanContextV1;
use super::SequenceReaderProviderV1;
use crate::neuron_microbatch::NeuronFeatureBackendV2;
use crate::neuron_microbatch::NeuronFeatureDispatchV2;
use crate::neuron_microbatch::NeuronFeatureObservedV2;
use crate::neuron_microbatch::NeuronFeaturePlanV2;
use crate::neuron_microbatch::NeuronFrozenFeatureV1;
use crate::neuron_microbatch::NeuronMicrobatchErrorV1;
use crate::neuron_microbatch::NeuronSnapshotIdentityV1;
use crate::neuron_microbatch::SequenceHostMaterialV1;
use crate::sequence_reader_runtime_v1::sample_process_rss;

#[path = "cell_sequence_input_v1.rs"]
mod input;

/// Explicit model y = scalar * e_index, with a zero prediction channel.
/// This is not a learned multi-coordinate head or general sparse model.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSequenceReadoutV1 {
    width: usize,
    drive_index: usize,
    digest: Digest32,
}

impl CellSequenceReadoutV1 {
    pub fn new(width: usize, drive_index: usize) -> Result<Self, SequenceProviderErrorV1> {
        if !(5..=256).contains(&width) || drive_index >= width {
            return Err(SequenceProviderErrorV1::InvalidPlan);
        }
        let digest = Digest32::of_parts(&[
            b"hepta.cell-sequence.scalar-axis-zero-prediction.v1\0",
            &(width as u64).to_be_bytes(),
            &(drive_index as u64).to_be_bytes(),
            include_bytes!("cell_sequence_reader_v1.rs"),
            include_bytes!("cell_sequence_input_v1.rs"),
        ]);
        Ok(Self {
            width,
            drive_index,
            digest,
        })
    }
}

/// A new, explicit model profile borrowing the immutable admitted source and
/// real local executable profile. The host separately admits source_frontier.
pub struct CellSequenceReaderV1<'a> {
    provider: &'a SequenceReaderProviderV1,
    readout: CellSequenceReadoutV1,
    source_frontier: Digest32,
    sequence_identity_digest: Digest32,
    head_digest: Digest32,
    runtime: NeuronModelRuntimeTupleV1,
}

impl<'a> CellSequenceReaderV1<'a> {
    pub fn bind(
        provider: &'a SequenceReaderProviderV1,
        readout: CellSequenceReadoutV1,
        source_frontier: Digest32,
    ) -> Result<Self, SequenceProviderErrorV1> {
        if source_frontier.is_zero()
            || source_frontier != provider.sequence.identity().base.source_frontier_digest
        {
            return Err(SequenceProviderErrorV1::InvalidPlan);
        }
        let sequence_identity_digest = provider
            .sequence
            .identity()
            .digest()
            .map_err(|_| SequenceProviderErrorV1::IncompatibleSource)?;
        let head_digest = Digest32::of_parts(&[
            b"hepta.cell-sequence.head.v1\0",
            provider.artifact.head().digest().as_array(),
            readout.digest.as_array(),
        ]);
        let mut runtime = provider.runtime.clone();
        runtime.model_manifest_digest = Digest32::of_parts(&[
            b"hepta.cell-sequence.manifest.v1\0",
            runtime.model_manifest_digest.as_array(),
            head_digest.as_array(),
            readout.digest.as_array(),
        ]);
        runtime.runtime_digest = Digest32::of_parts(&[
            b"hepta.cell-sequence.runtime.v1\0",
            runtime.runtime_digest.as_array(),
            readout.digest.as_array(),
        ]);
        Ok(Self {
            provider,
            readout,
            source_frontier,
            sequence_identity_digest,
            head_digest,
            runtime,
        })
    }

    pub fn runtime(&self) -> &NeuronModelRuntimeTupleV1 {
        &self.runtime
    }
    pub fn head_digest(&self) -> Digest32 {
        self.head_digest
    }
    pub fn output_width(&self) -> usize {
        self.readout.width
    }

    /// A source-bound invocation of the declared scalar-axis model. This is a
    /// feature proposal, not a Cell operation, checkpoint or admission receipt.
    /// The original immutable source-use digest remains the request input.
    pub fn source_request(&self, request_id: StableId) -> NeuronFeatureRequestV1 {
        let mut request = self.provider.request(request_id);
        request.head_digest = self.head_digest;
        request.expected_output_width = self.readout.width;
        request
    }

    pub(crate) fn validate_prepared(
        &self,
        prepared: &CellPreparedDispatchV1,
    ) -> Result<(), CellExecutionError> {
        self.validate_request(&prepared.feature_request())
            .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
        let config = prepared.runtime();
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: config.model_id.clone(),
            model_manifest_digest: config.model_manifest_digest,
            weights_digest: config.weights_digest,
            tokenizer_digest: config.tokenizer_digest,
            preprocessor_digest: config.preprocessor_digest,
            quantization_digest: config.quantization_digest,
            runtime_digest: config.runtime_digest,
            device_digest: config.device_digest,
        };
        let observation = self.observation_bytes();
        let encoded = CellEncodedInputV1 {
            encoder_digest: self.provider.sequence.identity().base.encoder_digest,
            feature_vector_q24: self.provider.sequence.values_q24().to_vec(),
            consumed_bytes: observation.len(),
            truncated_bytes: 0,
        };
        if runtime != self.runtime
            || prepared.input().source_frontier != self.source_frontier
            || prepared.input().observation != observation
            || prepared.encoded_input() != &encoded
        {
            return Err(CellExecutionError::EncodingMismatch);
        }
        Ok(())
    }

    /// Proposal only. The original Cell operation remains input_digest while
    /// snapshot.source_digest retains C's complete source-use binding.
    pub fn freeze_cell_plan(
        &self,
        request: &NeuronFeatureRequestV1,
        context: &SequenceReaderPlanContextV1,
    ) -> Result<NeuronFeaturePlanV2, SequenceProviderErrorV1> {
        self.validate_request(request)?;
        if context.request_id != request.request_id
            || context.deadline_unix_ms > self.provider.sequence.expires_at_ms()
        {
            return Err(SequenceProviderErrorV1::InvalidPlan);
        }
        let identity = &self.provider.sequence.identity().base;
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
                source_digest: self.provider.source_binding,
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

    pub(crate) fn bind_request<F>(
        &self,
        request: NeuronFeatureRequestV1,
        before_compute: F,
    ) -> BoundCellSequenceMaterialV1<'_, 'a, F> {
        BoundCellSequenceMaterialV1 {
            reader: self,
            request,
            before_compute,
        }
    }

    fn validate_request(
        &self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<(), SequenceProviderErrorV1> {
        let mut expected = self.provider.request(request.request_id.clone());
        expected.input_digest = request.input_digest;
        expected.head_digest = self.head_digest;
        expected.expected_output_width = self.readout.width;
        if request.input_digest.is_zero() || request != &expected {
            return Err(SequenceProviderErrorV1::InvalidPlan);
        }
        Ok(())
    }
}

pub(crate) struct BoundCellSequenceMaterialV1<'a, 'source, F> {
    reader: &'a CellSequenceReaderV1<'source>,
    request: NeuronFeatureRequestV1,
    before_compute: F,
}

impl<F: FnMut() -> Result<(), NeuronMicrobatchErrorV1>> SequenceHostMaterialV1
    for BoundCellSequenceMaterialV1<'_, '_, F>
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
        let mut backend = CellSequenceBackendV1 {
            reader: self.reader,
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

struct CellSequenceBackendV1<'a, 'source, F> {
    reader: &'a CellSequenceReaderV1<'source>,
    request: &'a NeuronFeatureRequestV1,
    before_compute: &'a mut F,
}

impl<F: FnMut() -> Result<(), NeuronMicrobatchErrorV1>> NeuronFeatureBackendV2
    for CellSequenceBackendV1<'_, '_, F>
{
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        selected_runtime: &NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1> {
        let reader = self.reader;
        if request != self.request || selected_runtime != &reader.runtime {
            return Err(NeuronMicrobatchErrorV1::BackendOutputMismatch);
        }
        let scalar_request = reader.provider.request(request.request_id.clone());
        // B has completed BOTH intent writes and its real Unix/FinalUse checks.
        // Sample the original Cell clock here, with no write/await before math.
        (self.before_compute)()?;
        let began = Instant::now();
        let mut scalar = SequenceReaderBackend {
            provider: reader.provider,
        }
        .execute_feature(&scalar_request, &reader.provider.runtime)?;
        let [score] = scalar.observation.drive_q24.as_slice() else {
            return Err(NeuronMicrobatchErrorV1::BackendOutputMismatch);
        };
        if scalar.observation.prediction_q24 != [0] {
            return Err(NeuronMicrobatchErrorV1::BackendOutputMismatch);
        }
        let mut drive = vec![0; reader.readout.width];
        drive[reader.readout.drive_index] = *score;
        scalar.observation.drive_q24 = drive;
        scalar.observation.prediction_q24 = vec![0; reader.readout.width];
        scalar.observation.head_digest = reader.head_digest;
        scalar.runtime = reader.runtime.clone();
        scalar.observation.observed_memory_bytes =
            sample_process_rss().map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        // Known kernel/output/input-copy Vec payload sum (including C's
        // temporary comparison copy), not allocator overhead or peak RSS.
        scalar.observation.transient_allocation_bytes +=
            ((2 * reader.readout.width + 2 + 2 * scalar_request.feature_vector_q24.len())
                * std::mem::size_of::<i64>()) as u64;
        scalar.observation.latency_micros = u64::try_from(began.elapsed().as_micros())
            .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        Ok(scalar)
    }
}
