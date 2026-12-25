//! Real owner-loaded head bytes feed the ordinary Reader and managed Cell stage.
//! External base/adapter bytes are retained references, not an encoder forward.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_agentd::AgentdCellParameterErrorV1;
use codex_hepta_agentd::AgentdCellParameterNextUseV1;
use codex_hepta_agentd::AgentdCellParameterReaderV1;
use codex_hepta_agentd::AgentdSequenceParameterLayoutV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellPopulationRunV1;
use codex_hepta_neuron::CellStepInputV1;

use super::CellSequenceReaderV1;
use super::CellSequenceReadoutV1;
use super::SequenceProviderErrorV1;
use super::SequenceReaderHostConfigV1;
use super::SequenceReaderPlanContextV1;
use super::SequenceReaderProviderV1;
use crate::AgentdSequenceCellOwnersV1;
use crate::AgentdSequenceCellStageV1;
use crate::CellSequenceBridgeErrorV1;
use crate::LoadedSequenceHeadV1;
use crate::SequenceArtifactErrorV1;
use crate::SequenceReaderHostV2;
use crate::SequenceReaderRuntimeV1;
use crate::neuron_microbatch::NeuronHostResourceSampleV1;

#[derive(Debug)]
pub enum SequenceParameterErrorV1 {
    Parameter(AgentdCellParameterErrorV1),
    Artifact(SequenceArtifactErrorV1),
    Provider(SequenceProviderErrorV1),
    Cell(CellSequenceBridgeErrorV1),
    Binding,
}
impl std::fmt::Display for SequenceParameterErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "owned sequence parameters rejected: {self:?}")
    }
}
impl std::error::Error for SequenceParameterErrorV1 {}

/// The remaining original owners. No placeholder provider or caller checkpoint
/// is accepted; the provider is built from the actual original CAS head bytes.
pub struct AgentdSequenceParameterStageOwnersV1<W: AnchorWitnessStore, K, S> {
    pub run: CellPopulationRunV1<W>,
    pub host: SequenceReaderHostV2,
    pub control: DurableInferenceControl,
    pub context: SequenceReaderPlanContextV1,
    pub attempt_file: File,
    pub resources: NeuronHostResourceSampleV1,
    pub step: CellStepInputV1,
    pub clock_micros: K,
    pub scorer: S,
}

/// Private actual provider/readout pair. Consuming it uses the same ordinary
/// stage constructor and retains the original parameter-currentness owner.
pub struct PreparedSequenceParameterCellV1 {
    provider: SequenceReaderProviderV1,
    readout: CellSequenceReadoutV1,
    parameters: SequenceParameterSourceV1,
}

/// Both modes retain the original reader. A cross-task selection additionally
/// checks its target-bound signature and original clock at every refresh.
pub(crate) enum SequenceParameterSourceV1 {
    Origin(Box<AgentdCellParameterReaderV1>),
    NextUse(Box<AgentdCellParameterNextUseV1>),
}

impl SequenceParameterSourceV1 {
    fn origin(&self) -> &AgentdCellParameterReaderV1 {
        match self {
            Self::Origin(origin) => origin,
            Self::NextUse(next) => next.origin(),
        }
    }

    pub(crate) fn require_current(&mut self) -> Result<(), AgentdCellParameterErrorV1> {
        match self {
            Self::Origin(origin) => origin.require_current(),
            Self::NextUse(next) => next.require_current(),
        }
    }
}

impl PreparedSequenceParameterCellV1 {
    pub fn bind(
        parameters: AgentdCellParameterReaderV1,
        sequence: Arc<ImmutableFeatureSequenceV3>,
        runtime: SequenceReaderRuntimeV1,
        config: SequenceReaderHostConfigV1,
        drive_index: usize,
    ) -> Result<Self, SequenceParameterErrorV1> {
        Self::bind_parameters(
            SequenceParameterSourceV1::Origin(Box::new(parameters)),
            sequence,
            runtime,
            config,
            drive_index,
        )
    }

    /// Reuse exact original-owner bytes under a separately signed target task.
    /// Stage construction still requires that task's actual published run and
    /// managed execution path; this method issues no RunStart or FinalUse.
    pub fn bind_next_use(
        parameters: AgentdCellParameterNextUseV1,
        sequence: Arc<ImmutableFeatureSequenceV3>,
        runtime: SequenceReaderRuntimeV1,
        config: SequenceReaderHostConfigV1,
        drive_index: usize,
    ) -> Result<Self, SequenceParameterErrorV1> {
        Self::bind_parameters(
            SequenceParameterSourceV1::NextUse(Box::new(parameters)),
            sequence,
            runtime,
            config,
            drive_index,
        )
    }

    fn bind_parameters(
        mut parameters: SequenceParameterSourceV1,
        sequence: Arc<ImmutableFeatureSequenceV3>,
        runtime: SequenceReaderRuntimeV1,
        config: SequenceReaderHostConfigV1,
        drive_index: usize,
    ) -> Result<Self, SequenceParameterErrorV1> {
        let origin = parameters.origin();
        let artifact = LoadedSequenceHeadV1::decode(
            origin.head_bytes(),
            origin.bundle().head.artifact.content_digest,
        )
        .map_err(SequenceParameterErrorV1::Artifact)?;
        let d = origin.definition();
        if artifact.head().cell_id() != &d.cell_id {
            return Err(SequenceParameterErrorV1::Binding);
        }
        let provider = SequenceReaderProviderV1::bind(artifact, sequence, runtime, config)
            .map_err(SequenceParameterErrorV1::Provider)?;
        let readout = CellSequenceReadoutV1::new(d.runtime.state_width, drive_index)
            .map_err(SequenceParameterErrorV1::Provider)?;
        let source = provider.sequence.identity();
        let reader = CellSequenceReaderV1::bind(
            &provider,
            readout.clone(),
            source.base.source_frontier_digest,
        )
        .map_err(SequenceParameterErrorV1::Provider)?;
        let actual = reader.runtime();
        let c = &origin.compatibility().components;
        let layout = AgentdSequenceParameterLayoutV1 {
            weights_digest: provider.artifact.head().digest(),
            input_width: provider.sequence.shape().1 as u64,
            output_width: d.runtime.state_width as u64,
            drive_index: drive_index as u64,
            source_encodings: [
                source.base.encoder_digest,
                source.base.tokenizer_digest,
                source.base.normalizer_digest,
                source.base.quantization_digest,
                source.preprocessing_digest,
                source.adapter_digest,
            ],
        };
        if layout
            .composition_digest(origin.bundle(), c.output_schema, c.state_schema)
            .map_err(SequenceParameterErrorV1::Parameter)?
            != c.composition
            || c.encoder != source.base.encoder_digest
            || c.normalizer != source.base.normalizer_digest
            || c.tokenizer != source.base.tokenizer_digest
            || c.numeric_profile != source.base.quantization_digest
            || source.base.generation != d.runtime.generation
            || source.base.encoder_digest != d.runtime.encoder_digest
            || provider.sequence.values_q24().len() != d.runtime.input_feature_dimension
            || actual.model_id != d.runtime.model_id
            || actual.model_manifest_digest != d.runtime.model_manifest_digest
            || actual.weights_digest != d.runtime.weights_digest
            || reader.head_digest() != d.runtime.head_digest
            || actual.tokenizer_digest != d.runtime.tokenizer_digest
            || actual.preprocessor_digest != d.runtime.preprocessor_digest
            || actual.quantization_digest != d.runtime.quantization_digest
            || actual.runtime_digest != d.runtime.runtime_digest
            || actual.device_digest != d.runtime.device_digest
        {
            return Err(SequenceParameterErrorV1::Binding);
        }
        parameters
            .require_current()
            .map_err(SequenceParameterErrorV1::Parameter)?;
        Ok(Self {
            provider,
            readout,
            parameters,
        })
    }

    pub fn into_stage<W: AnchorWitnessStore, K, S>(
        self,
        owners: AgentdSequenceParameterStageOwnersV1<W, K, S>,
    ) -> Result<AgentdSequenceCellStageV1<W, K, S>, SequenceParameterErrorV1> {
        let ordinary = AgentdSequenceCellOwnersV1 {
            run: owners.run,
            definition: self.parameters.origin().definition().clone(),
            provider: self.provider,
            readout: self.readout,
            host: owners.host,
            control: owners.control,
            context: owners.context,
            attempt_file: owners.attempt_file,
            resources: owners.resources,
            step: owners.step,
            clock_micros: owners.clock_micros,
            scorer: owners.scorer,
        };
        match self.parameters {
            SequenceParameterSourceV1::Origin(origin) => {
                AgentdSequenceCellStageV1::new_with_parameters(ordinary, *origin)
            }
            SequenceParameterSourceV1::NextUse(next) => {
                AgentdSequenceCellStageV1::new_with_next_use_parameters(ordinary, *next)
            }
        }
        .map_err(SequenceParameterErrorV1::Cell)
    }
}
