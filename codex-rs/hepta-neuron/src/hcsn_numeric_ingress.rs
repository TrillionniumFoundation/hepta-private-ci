//! Opt-in registered ingress for leased HCSN, stopped before backend dispatch.
//!
//! The original Cell owner performs preparation. This module does not supply a
//! model receipt, create pending work, sample or invent usage, or activate Agentd.
//! A real provider contract remains required: V1 feature requests do not carry
//! the recursive HCSN checkpoint, while the original kernel runs inside Cell.

use std::fmt;

use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::NumericConversionError;
use codex_hepta_types::NumericConversionReceiptV1;

use crate::AnchorWitnessStore;
use crate::CellDecisionReceiptV1;
use crate::CellDeferredPreparationV1;
use crate::CellDefinitionV1;
use crate::CellEncodedInputV1;
use crate::CellEncodingRequestV1;
use crate::CellExecutionError;
use crate::CellInputEncoderV1;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::CellPopulationRunV1;
use crate::CellPreparedDispatchV1;
use crate::CellStepInputV1;
use crate::HcsnLeasedCheckpointV1;
use crate::HcsnLeasedConfigV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_kernel::sealed;
use crate::hcsn_leased_numeric32_encoder_digest_v1;

#[path = "hcsn_numeric_profile.rs"]
mod profile;
pub use profile::HCSN_NUMERIC32_EVENT_BYTES_V1;
pub use profile::HcsnNumeric32BoundInputV1;
pub use profile::HcsnNumeric32ProfileV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum HcsnNumericIngressErrorV1 {
    Numeric(NumericConversionError),
    Cell(CellExecutionError),
    ProfileMismatch,
    InvalidEvent,
    InputBudget,
    BackendContractMissing,
}

impl fmt::Display for HcsnNumericIngressErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for HcsnNumericIngressErrorV1 {}
impl From<NumericConversionError> for HcsnNumericIngressErrorV1 {
    fn from(value: NumericConversionError) -> Self {
        Self::Numeric(value)
    }
}
impl From<CellExecutionError> for HcsnNumericIngressErrorV1 {
    fn from(value: CellExecutionError) -> Self {
        Self::Cell(value)
    }
}

/// Explicit new input profile over the unchanged leased dynamics/checkpoint.
/// It is not an adopted replacement for an existing Cell definition. The body
/// and operation identities bind this new profile during owner validation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnRegisteredNumeric32KernelV1 {
    kernel: HcsnLeasedConfigV1,
    profile: HcsnNumeric32ProfileV1,
    identity: Digest32,
}

impl HcsnRegisteredNumeric32KernelV1 {
    /// Construct a candidate definition only. Its original input budget must
    /// already cover the complete envelope; no budget is enlarged implicitly.
    /// The artifacts/product owners must independently admit the new bundle.
    pub fn bind_definition(
        definition: CellDefinitionV1<HcsnLeasedConfigV1>,
        profile: HcsnNumeric32ProfileV1,
    ) -> Result<CellDefinitionV1<Self>, HcsnNumericIngressErrorV1> {
        let original = definition.semantic_digest()?;
        if definition.max_input_bytes < HCSN_NUMERIC32_EVENT_BYTES_V1 {
            return Err(HcsnNumericIngressErrorV1::InputBudget);
        }
        if definition.runtime.normalization_digest != profile.target_schema().normalization_digest {
            return Err(HcsnNumericIngressErrorV1::ProfileMismatch);
        }
        let identity = Digest32::of_parts(&[
            b"hepta.cell.hcsn.registered-numeric32.kernel.v1\0",
            definition.native.digest().as_array(),
            profile.digest().as_array(),
        ]);
        let bundle_digest = Digest32::of_parts(&[
            b"hepta.cell.hcsn.registered-numeric32.candidate-bundle.v1\0",
            original.as_array(),
            profile.digest().as_array(),
        ]);
        let mut runtime = definition.runtime;
        runtime.encoder_digest = profile.encoder_digest();
        runtime.native_config_digest = identity;
        let output = CellDefinitionV1 {
            cell_id: definition.cell_id,
            bundle_digest,
            state_schema_digest: definition.state_schema_digest,
            runtime,
            native: Self {
                kernel: definition.native,
                profile,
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

    pub fn digest(&self) -> Digest32 {
        self.identity
    }
    pub fn input_profile(&self) -> &HcsnNumeric32ProfileV1 {
        &self.profile
    }
}

impl sealed::Kernel for HcsnRegisteredNumeric32KernelV1 {}

impl CellKernelV1 for HcsnRegisteredNumeric32KernelV1 {
    type Checkpoint = HcsnLeasedCheckpointV1;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        if runtime.encoder_digest != self.profile.encoder_digest()
            || runtime.native_config_digest != self.identity
            || runtime.normalization_digest != self.profile.target_schema().normalization_digest
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        // Validate the original numerical binding unchanged. Only this explicit
        // wrapper's codec/native identities differ; no provider is synthesized.
        let mut numerical = runtime.clone();
        numerical.encoder_digest = hcsn_leased_numeric32_encoder_digest_v1();
        numerical.native_config_digest = self.kernel.digest();
        self.kernel.validate_runtime(&numerical)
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

impl CellInputEncoderV1<HcsnRegisteredNumeric32KernelV1> for HcsnNumeric32ProfileV1 {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, HcsnRegisteredNumeric32KernelV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if request.encoder_digest != self.encoder_digest() {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let decoded = self
            .decode(request.observation)
            .map_err(|_| CellExecutionError::EncodingMismatch)?;
        Ok(CellEncodedInputV1 {
            encoder_digest: self.encoder_digest(),
            feature_vector_q24: decoded.signal.values,
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}

/// An opaque original Cell preparation. This adapter intentionally exposes no
/// admission/dispatch token while the matching provider contract is missing.
#[derive(Debug)]
pub struct HcsnNumeric32StagedV1 {
    prepared: CellPreparedDispatchV1<HcsnRegisteredNumeric32KernelV1>,
    conversion: NumericConversionReceiptV1,
    source_fact: Digest32,
}

impl HcsnNumeric32StagedV1 {
    pub fn feature_request(&self) -> NeuronFeatureRequestV1 {
        self.prepared.feature_request()
    }
    pub fn input(&self) -> &CellStepInputV1 {
        self.prepared.input()
    }
    pub fn conversion(&self) -> &NumericConversionReceiptV1 {
        &self.conversion
    }
    pub fn source_fact(&self) -> Digest32 {
        self.source_fact
    }

    /// This readiness gate does not imply that a version pin is authorization.
    /// A later real provider must define its execution/weight/state/cost binding
    /// before this adapter can yield a dispatchable token. No fallback exists.
    pub fn require_dispatch_ready(&self) -> Result<(), HcsnNumericIngressErrorV1> {
        Err(HcsnNumericIngressErrorV1::BackendContractMissing)
    }
}

#[derive(Debug)]
pub enum HcsnNumeric32StageV1 {
    Prepared(Box<HcsnNumeric32StagedV1>),
    Replayed(Box<CellDecisionReceiptV1>),
}

impl HcsnNumeric32ProfileV1 {
    /// Run the real enter/encode/frontier checks, borrowing the owner read-only.
    /// No Cell pending, inference-control intent, witness acknowledgement or
    /// model cost is created. Original completed retries may return old receipts.
    pub fn stage<W: AnchorWitnessStore>(
        &self,
        run: &CellPopulationRunV1<W, HcsnRegisteredNumeric32KernelV1>,
        event: &HcsnNumeric32BoundInputV1,
        now_micros: u64,
    ) -> Result<HcsnNumeric32StageV1, HcsnNumericIngressErrorV1> {
        let decoded = self.decode(&event.input.observation)?;
        if event.profile != self.digest()
            || decoded.source_fact != event.source_fact
            || decoded.conversion != event.conversion
        {
            return Err(HcsnNumericIngressErrorV1::InvalidEvent);
        }
        match run.prepare_deferred_step(self, event.input.clone(), now_micros)? {
            CellDeferredPreparationV1::Ready(prepared) => Ok(HcsnNumeric32StageV1::Prepared(
                Box::new(HcsnNumeric32StagedV1 {
                    prepared: *prepared,
                    conversion: decoded.conversion,
                    source_fact: decoded.source_fact,
                }),
            )),
            CellDeferredPreparationV1::Replayed(receipt) => {
                Ok(HcsnNumeric32StageV1::Replayed(receipt))
            }
        }
    }
}

#[cfg(test)]
#[path = "hcsn_numeric_ingress_tests.rs"]
mod tests;
