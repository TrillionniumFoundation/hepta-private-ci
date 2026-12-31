//! Explicit two-model binding: authorized affine provider -> local leased HCSN.
//! The frozen registered-ingress V1 readiness gate is deliberately unchanged.

use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_types::Digest32;

use crate::CellDefinitionV1;
use crate::CellEncodedInputV1;
use crate::CellEncodingRequestV1;
use crate::CellExecutionError;
use crate::CellInputEncoderV1;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::HCSN_NUMERIC32_EVENT_BYTES_V1;
use crate::HcsnLeasedCheckpointV1;
use crate::HcsnLeasedConfigV1;
use crate::HcsnNumeric32ProfileV1;
use crate::HcsnNumericIngressErrorV1;
use crate::HcsnRegisteredNumeric32KernelV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_kernel::sealed;
use crate::hcsn_leased_numeric32_encoder_digest_v1;

#[path = "hcsn_numeric_affine.rs"]
mod affine;
pub use affine::HcsnQ24Affine32V1;

/// Frozen data binding for a NEW candidate cohort. No existing definition,
/// receipt or checkpoint is relabelled, and no live adoption is performed.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnProjectedNumeric32KernelV1 {
    kernel: HcsnLeasedConfigV1,
    projection: HcsnQ24Affine32V1,
    provider: NeuronModelRuntimeTupleV1,
    identity: Digest32,
}

impl HcsnProjectedNumeric32KernelV1 {
    pub fn bind_definition(
        definition: CellDefinitionV1<HcsnLeasedConfigV1>,
        projection: HcsnQ24Affine32V1,
        provider: NeuronModelRuntimeTupleV1,
    ) -> Result<CellDefinitionV1<Self>, HcsnNumericIngressErrorV1> {
        let original = definition.semantic_digest()?;
        if definition.max_input_bytes < HCSN_NUMERIC32_EVENT_BYTES_V1 {
            return Err(HcsnNumericIngressErrorV1::InputBudget);
        }
        if provider.weights_digest != projection.weights_digest()
            || definition.runtime.normalization_digest
                != projection
                    .output_profile()
                    .target_schema()
                    .normalization_digest
        {
            return Err(HcsnNumericIngressErrorV1::ProfileMismatch);
        }
        let mut bytes = b"hepta.cell.hcsn.projected-numeric32.kernel.v1\0".to_vec();
        bytes.extend_from_slice(&(provider.model_id.as_str().len() as u64).to_be_bytes());
        bytes.extend_from_slice(provider.model_id.as_str().as_bytes());
        for digest in [
            definition.native.digest(),
            projection.head_digest(),
            provider.model_manifest_digest,
            provider.weights_digest,
            provider.tokenizer_digest,
            provider.preprocessor_digest,
            provider.quantization_digest,
            provider.runtime_digest,
            provider.device_digest,
        ] {
            if digest.is_zero() {
                return Err(HcsnNumericIngressErrorV1::ProfileMismatch);
            }
            bytes.extend_from_slice(digest.as_array());
        }
        let identity = Digest32::of_bytes(&bytes);
        let bundle_digest = Digest32::of_parts(&[
            b"hepta.cell.hcsn.projected-numeric32.candidate-bundle.v1\0",
            original.as_array(),
            identity.as_array(),
        ]);
        let mut runtime = definition.runtime;
        runtime.model_id = provider.model_id.clone();
        runtime.model_manifest_digest = provider.model_manifest_digest;
        runtime.weights_digest = provider.weights_digest;
        runtime.tokenizer_digest = provider.tokenizer_digest;
        runtime.preprocessor_digest = provider.preprocessor_digest;
        runtime.quantization_digest = provider.quantization_digest;
        runtime.runtime_digest = provider.runtime_digest;
        runtime.device_digest = provider.device_digest;
        runtime.encoder_digest = projection.input_profile().encoder_digest();
        runtime.head_digest = projection.head_digest();
        runtime.native_config_digest = identity;
        let output = CellDefinitionV1 {
            cell_id: definition.cell_id,
            bundle_digest,
            state_schema_digest: definition.state_schema_digest,
            runtime,
            native: Self {
                kernel: definition.native,
                projection,
                provider,
                identity,
            },
            candidates: definition.candidates,
            max_input_bytes: definition.max_input_bytes,
            max_queue_age_micros: definition.max_queue_age_micros,
            max_resident_bytes: definition.max_resident_bytes,
        };
        output.semantic_digest()?;
        Ok(output)
    }

    pub fn projection(&self) -> &HcsnQ24Affine32V1 {
        &self.projection
    }
    pub fn recurrent_kernel(&self) -> &HcsnLeasedConfigV1 {
        &self.kernel
    }
    pub fn provider_runtime(&self) -> &NeuronModelRuntimeTupleV1 {
        &self.provider
    }
    pub fn digest(&self) -> Digest32 {
        self.identity
    }
}

impl sealed::Kernel for HcsnProjectedNumeric32KernelV1 {}

impl CellKernelV1 for HcsnProjectedNumeric32KernelV1 {
    type Checkpoint = HcsnLeasedCheckpointV1;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        let provider = NeuronModelRuntimeTupleV1 {
            model_id: runtime.model_id.clone(),
            model_manifest_digest: runtime.model_manifest_digest,
            weights_digest: runtime.weights_digest,
            tokenizer_digest: runtime.tokenizer_digest,
            preprocessor_digest: runtime.preprocessor_digest,
            quantization_digest: runtime.quantization_digest,
            runtime_digest: runtime.runtime_digest,
            device_digest: runtime.device_digest,
        };
        if provider != self.provider
            || runtime.native_config_digest != self.identity
            || runtime.encoder_digest != self.projection.input_profile().encoder_digest()
            || runtime.head_digest != self.projection.head_digest()
            || runtime.input_feature_dimension != 32
            || runtime.normalization_digest
                != self
                    .projection
                    .output_profile()
                    .target_schema()
                    .normalization_digest
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        // The external tuple names actual affine work. The local recurrence is
        // independently frozen and checked using its own original weights/head.
        let mut recurrent = runtime.clone();
        recurrent.encoder_digest = hcsn_leased_numeric32_encoder_digest_v1();
        recurrent.head_digest = self.kernel.model().readout_digest();
        recurrent.weights_digest = self.kernel.model().digest();
        recurrent.native_config_digest = self.kernel.digest();
        self.kernel.validate_runtime(&recurrent)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(), CellExecutionError> {
        self.kernel.validate_frontier(frontier, previous)
    }

    fn step(
        &self,
        input: &CellKernelTickV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(Self::Checkpoint, CellKernelSignalV1), CellExecutionError> {
        self.kernel.step(input, previous)
    }
}

impl CellInputEncoderV1<HcsnProjectedNumeric32KernelV1> for HcsnNumeric32ProfileV1 {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, HcsnProjectedNumeric32KernelV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        <Self as CellInputEncoderV1<HcsnRegisteredNumeric32KernelV1>>::encode(
            self,
            &CellEncodingRequestV1 {
                scope: request.scope,
                source_frontier: request.source_frontier,
                encoder_digest: request.encoder_digest,
                observation: request.observation,
                checkpoint: request.checkpoint,
            },
        )
    }
}

#[cfg(test)]
#[path = "hcsn_numeric_projected_tests.rs"]
mod tests;
