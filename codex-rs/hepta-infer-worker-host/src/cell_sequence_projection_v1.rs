//! Explicit local coordinates over an unchanged global Reader head.
//! Profiles are data, not source admission, a FinalUse grant or a new owner.

use std::marker::PhantomData;

use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellEncodedInputV1;
use codex_hepta_neuron::CellEncodingRequestV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellInputEncoderV1;
use codex_hepta_neuron::CellJournalPartitionV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::CellPopulationRunV1;
use codex_hepta_neuron::CellPreparedDispatchV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::NeuronRuntimeConfigV1;
use codex_hepta_neuron::TemporalTraceConfigV2;
use codex_hepta_types::Digest32;

use super::CellSequenceReaderV1;
use super::CellSequenceReadoutV1;
use super::SequenceProviderErrorV1;
use super::SequenceReaderProviderV1;

#[path = "cell_sequence_projected_backend_v1.rs"]
mod backend;

/// Complete immutable model/coordinate profile before a child journal exists.
/// Only `bind_split_owner` or a full-coordinate `global` reader makes it
/// consumable by the typed host bridge. The original V1 readout is unchanged.
pub struct CellSequenceProjectedProfileV1<'source> {
    provider: &'source SequenceReaderProviderV1,
    global: CellSequenceReaderV1<'source>,
    global_width: usize,
    global_drive_index: usize,
    indices: Vec<usize>,
    projection_digest: Digest32,
    source_frontier: Digest32,
    source_binding: Digest32,
    runtime: NeuronModelRuntimeTupleV1,
}

impl<'source> CellSequenceProjectedProfileV1<'source> {
    pub fn bind(
        provider: &'source SequenceReaderProviderV1,
        global_width: usize,
        global_drive_index: usize,
        indices: Vec<usize>,
        source_frontier: Digest32,
    ) -> Result<Self, SequenceProviderErrorV1> {
        let readout = CellSequenceReadoutV1::new(global_width, global_drive_index)?;
        if indices.is_empty() || indices.len() > global_width {
            return Err(SequenceProviderErrorV1::InvalidPlan);
        }
        let mut seen = vec![false; global_width];
        for &index in &indices {
            let used = seen
                .get_mut(index)
                .ok_or(SequenceProviderErrorV1::InvalidPlan)?;
            if *used {
                return Err(SequenceProviderErrorV1::InvalidPlan);
            }
            *used = true;
        }
        let global = CellSequenceReaderV1::bind(provider, readout, source_frontier)?;
        let mut bytes = b"hepta.cell-sequence.ordered-projection.v1\0".to_vec();
        for value in [global_width, global_drive_index, indices.len()] {
            bytes.extend_from_slice(&(value as u64).to_be_bytes());
        }
        for &index in &indices {
            bytes.extend_from_slice(&(index as u64).to_be_bytes());
        }
        bytes.extend_from_slice(global.head_digest().as_array());
        bytes.extend_from_slice(
            Digest32::of_parts(&[
                include_bytes!("cell_sequence_projection_v1.rs"),
                include_bytes!("cell_sequence_projected_backend_v1.rs"),
            ])
            .as_array(),
        );
        let projection_digest = Digest32::of_bytes(&bytes);
        let mut runtime = global.runtime().clone();
        runtime.model_manifest_digest = Digest32::of_parts(&[
            b"hepta.cell-sequence.projected-manifest.v1\0",
            runtime.model_manifest_digest.as_array(),
            projection_digest.as_array(),
        ]);
        runtime.runtime_digest = Digest32::of_parts(&[
            b"hepta.cell-sequence.projected-runtime.v1\0",
            runtime.runtime_digest.as_array(),
            projection_digest.as_array(),
        ]);
        let source_binding = Digest32::of_parts(&[
            b"hepta.cell-sequence.projected-source.v1\0",
            provider.source_binding.as_array(),
            global.head_digest().as_array(),
            projection_digest.as_array(),
        ]);
        Ok(Self {
            provider,
            global,
            global_width,
            global_drive_index,
            indices,
            projection_digest,
            source_frontier,
            source_binding,
            runtime,
        })
    }

    pub fn head_digest(&self) -> Digest32 {
        self.global.head_digest()
    }

    pub fn projection_digest(&self) -> Digest32 {
        self.projection_digest
    }

    pub fn runtime(&self) -> &NeuronModelRuntimeTupleV1 {
        &self.runtime
    }

    pub fn output_width(&self) -> usize {
        self.indices.len()
    }

    pub fn ordered_indices(&self) -> &[usize] {
        &self.indices
    }

    pub fn observation_bytes(&self) -> Vec<u8> {
        self.global.observation_bytes()
    }

    /// Borrow the actual already-open child owner. It checks the complete
    /// target and exact ordered indices retained by its original genesis.
    /// This works after cold reopen and never opens another journal/writer.
    pub fn bind_split_owner<W: AnchorWitnessStore>(
        self,
        run: &CellPopulationRunV1<W, TemporalTraceConfigV2>,
        target: &CellJournalPartitionV1<TemporalTraceConfigV2>,
    ) -> Result<CellSequenceTypedReaderV1<'source>, CellExecutionError> {
        target.definition.semantic_digest()?;
        if target.source_frontier != self.source_frontier {
            return Err(CellExecutionError::StaleSource);
        }
        self.check_runtime(&target.definition.runtime)?;
        let genesis = run.check_split_projection(
            target,
            self.head_digest(),
            self.global_width,
            &self.indices,
        )?;
        Ok(CellSequenceTypedReaderV1 {
            profile: self,
            binding: ReaderBinding::Split {
                genesis,
                scope: target.scope.clone(),
            },
        })
    }

    fn check_runtime(&self, config: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        let actual = NeuronModelRuntimeTupleV1 {
            model_id: config.model_id.clone(),
            model_manifest_digest: config.model_manifest_digest,
            weights_digest: config.weights_digest,
            tokenizer_digest: config.tokenizer_digest,
            preprocessor_digest: config.preprocessor_digest,
            quantization_digest: config.quantization_digest,
            runtime_digest: config.runtime_digest,
            device_digest: config.device_digest,
        };
        let identity = &self.provider.sequence.identity().base;
        if actual != self.runtime
            || config.head_digest != self.head_digest()
            || config.encoder_digest != identity.encoder_digest
            || config.normalization_digest != identity.normalizer_digest
            || config.generation != identity.generation
            || config.input_feature_dimension != self.provider.sequence.values_q24().len()
            || config.state_width != self.output_width()
        {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        Ok(())
    }

    fn encode<K: CellKernelV1>(
        &self,
        request: &CellEncodingRequestV1<'_, K>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.encode_bytes(request.source_frontier, request.encoder_digest, request.observation)
    }

    fn encode_bytes(
        &self,
        source_frontier: Digest32,
        encoder_digest: Digest32,
        observation: &[u8],
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        // The same complete canonical V1 bytes are compared before allocating
        // a feature vector. No replacement checkpoint is constructed: this
        // stateless source encoder leaves the original typed checkpoint to K.
        const MAX_BYTES: usize = 8 + 32 + 8 + 4 + 512 * 8 + 256 * 13;
        let identity = &self.provider.sequence.identity().base;
        if observation.len() > MAX_BYTES
            || source_frontier != self.source_frontier
            || encoder_digest != identity.encoder_digest
            || observation != self.observation_bytes()
        {
            return Err(CellExecutionError::EncodingMismatch);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: identity.encoder_digest,
            feature_vector_q24: self.provider.sequence.values_q24().to_vec(),
            consumed_bytes: observation.len(),
            truncated_bytes: 0,
        })
    }
}

enum ReaderBinding {
    Global,
    Split { genesis: Digest32, scope: CellScopeV1 },
}

/// A fixed profile bound either to the full global coordinate table or to an
/// original TemporalV2 split journal. Neither variant grants write/effect power.
pub struct CellSequenceTypedReaderV1<'source> {
    profile: CellSequenceProjectedProfileV1<'source>,
    binding: ReaderBinding,
}

impl<'source> CellSequenceTypedReaderV1<'source> {
    pub fn global(
        provider: &'source SequenceReaderProviderV1,
        width: usize,
        drive_index: usize,
        source_frontier: Digest32,
    ) -> Result<Self, SequenceProviderErrorV1> {
        // Bound before collecting the identity projection.
        CellSequenceReadoutV1::new(width, drive_index)?;
        Ok(Self {
            profile: CellSequenceProjectedProfileV1::bind(
                provider,
                width,
                drive_index,
                (0..width).collect(),
                source_frontier,
            )?,
            binding: ReaderBinding::Global,
        })
    }

    pub fn profile(&self) -> &CellSequenceProjectedProfileV1<'source> {
        &self.profile
    }

    pub fn typed_encoder<K: CellKernelV1>(&self) -> CellSequenceTypedEncoderV1<'_, 'source, K> {
        CellSequenceTypedEncoderV1 { reader: self, kernel: PhantomData }
    }

    pub(crate) fn source_binding(&self) -> Digest32 {
        match &self.binding {
            ReaderBinding::Global => self.profile.source_binding,
            ReaderBinding::Split { genesis, scope } => Digest32::of_parts(&[
                b"hepta.cell-sequence.original-genesis-source.v1\0",
                self.profile.source_binding.as_array(),
                genesis.as_array(),
                scope.digest().as_array(),
            ]),
        }
    }

    pub(crate) fn require_global(&self) -> Result<(), CellExecutionError> {
        match &self.binding {
            ReaderBinding::Global => Ok(()),
            ReaderBinding::Split { .. } => Err(CellExecutionError::IncompatibleBundle),
        }
    }

    pub(crate) fn require_split<W: AnchorWitnessStore>(
        &self,
        run: &CellPopulationRunV1<W, TemporalTraceConfigV2>,
        scope: &CellScopeV1,
    ) -> Result<(), CellExecutionError> {
        let ReaderBinding::Split { genesis, scope: original } = &self.binding else {
            return Err(CellExecutionError::IncompatibleBundle);
        };
        if original != scope || run.split_genesis_receipt()?.genesis_digest != *genesis {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        Ok(())
    }

    pub(crate) fn validate_prepared<K: CellKernelV1>(
        &self,
        prepared: &CellPreparedDispatchV1<K>,
    ) -> Result<(), CellExecutionError> {
        self.profile.check_runtime(prepared.runtime())?;
        self.validate_request(&prepared.feature_request())
            .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
        let input = prepared.input();
        let encoded = self.profile.encode_bytes(
            input.source_frontier,
            prepared.runtime().encoder_digest,
            &input.observation,
        )?;
        if prepared.encoded_input() != &encoded {
            return Err(CellExecutionError::EncodingMismatch);
        }
        Ok(())
    }
}

/// Explicit typed borrow; existing `CellSequenceReaderV1: CellInputEncoderV1`
/// stays Sparse-default and its original implementation/source bytes stay intact.
pub struct CellSequenceTypedEncoderV1<'a, 'source, K: CellKernelV1> {
    reader: &'a CellSequenceTypedReaderV1<'source>,
    kernel: PhantomData<fn() -> K>,
}

impl<K: CellKernelV1> CellInputEncoderV1<K> for CellSequenceTypedEncoderV1<'_, '_, K> {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, K>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.reader.profile.encode(request)
    }
}
