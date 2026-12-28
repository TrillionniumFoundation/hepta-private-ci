//! Actual owner-loaded parameters and bounded numerical candidates for the
//! mem.direct-bias-quarter.q24.v1 profile. No candidate is adopted here.
use codex_hepta_agentd::AgentdCellParameterErrorV1;
use codex_hepta_agentd::AgentdCellParameterReaderV1;
use codex_hepta_neuron::CELL_MEM_CREDIT_HEAD_MAX_BYTES_V1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemCreditCandidateEncoderV1;
use codex_hepta_neuron::CellMemCreditParameterSourceV1;
use codex_hepta_neuron::CellMemCreditParameterV1;

use crate::LoadedSequenceHeadV1;
use crate::SequenceArtifactErrorV1;
use crate::mem_direct_arithmetic_v1::MemDirectArithmeticErrorV1;
use crate::mem_direct_arithmetic_v1::bias_quarter_candidate_q24;

#[path = "mem_direct_source_material_v1.rs"]
mod source_material;

#[derive(Debug)]
pub enum MemDirectParameterErrorV1 {
    Parameter(AgentdCellParameterErrorV1),
    Artifact(SequenceArtifactErrorV1),
    Cell(CellExecutionError),
    Binding,
    Capacity,
    InvalidNumericDomain,
    ArithmeticOverflow,
}
impl std::fmt::Display for MemDirectParameterErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "owned direct-writer parameters rejected: {self:?}")
    }
}
impl std::error::Error for MemDirectParameterErrorV1 {}

/// Retains the original checked selection, parameter/CAS owners and clock.
/// It never reloads CURRENT. Credit settlement uses the held original material.
pub struct MemDirectParameterV1 {
    reader: AgentdCellParameterReaderV1,
    material: CellMemCreditParameterV1,
    currentness_error: Option<AgentdCellParameterErrorV1>,
}

impl MemDirectParameterV1 {
    pub fn bind(
        mut reader: AgentdCellParameterReaderV1,
    ) -> Result<Self, MemDirectParameterErrorV1> {
        if reader.head_bytes().is_empty()
            || reader.head_bytes().len() > CELL_MEM_CREDIT_HEAD_MAX_BYTES_V1
            || [
                &reader.scope().agent_id,
                &reader.scope().cell_id,
                &reader.scope().run_id,
            ]
            .iter()
            .any(|id| id.as_str().len() > 256)
        {
            return Err(MemDirectParameterErrorV1::Capacity);
        }
        let artifact = LoadedSequenceHeadV1::decode(
            reader.head_bytes(),
            reader.bundle().head.artifact.content_digest,
        )
        .map_err(MemDirectParameterErrorV1::Artifact)?;
        if artifact.head().cell_id() != &reader.scope().cell_id {
            return Err(MemDirectParameterErrorV1::Binding);
        }
        let bias_q24 = checked_bias(artifact.head().bias_q24())?;
        let source = source_material::encode_source_material(&reader)?;
        let definition_digest = reader
            .definition()
            .semantic_digest()
            .map_err(MemDirectParameterErrorV1::Cell)?;
        let compatibility_digest = reader
            .compatibility()
            .digest()
            .map_err(|_| MemDirectParameterErrorV1::Binding)?;
        // Sample the retained clock after decoding/encoding; holding bytes did
        // not make their original selection current throughout the elapsed work.
        reader
            .require_current()
            .map_err(MemDirectParameterErrorV1::Parameter)?;
        let material = CellMemCreditParameterV1::new(
            reader.scope().clone(),
            definition_digest,
            compatibility_digest,
            reader.bundle().bundle_digest,
            artifact.artifact_digest(),
            source,
            reader.head_bytes().to_vec(),
            bias_q24,
        )
        .map_err(MemDirectParameterErrorV1::Cell)?;
        Ok(Self {
            reader,
            material,
            currentness_error: None,
        })
    }

    pub fn parameters(&self) -> &CellMemCreditParameterV1 {
        &self.material
    }

    /// Preserve the original cross-crate owner error behind the fail-closed
    /// Neuron trait error. This observation cannot clear invalidation.
    pub fn currentness_error(&self) -> Option<&AgentdCellParameterErrorV1> {
        self.currentness_error.as_ref()
    }
}

impl CellMemCreditParameterSourceV1 for MemDirectParameterV1 {
    fn parameters(&self) -> &CellMemCreditParameterV1 {
        &self.material
    }

    fn require_current(&mut self) -> Result<(), CellExecutionError> {
        match self.reader.require_current() {
            Ok(()) => Ok(()),
            Err(error) => {
                // Retain the first actual error; subsequent invalidation checks
                // do not overwrite the original reason or resurrect the reader.
                if self.currentness_error.is_none() {
                    self.currentness_error = Some(error);
                }
                Err(CellExecutionError::ModelBindingMismatch)
            }
        }
    }
}

/// Pure head encoder called by the owner after it checks actual native credit.
/// An arbitrary call to this encoder is numerical work, never a credit receipt.
#[derive(Clone, Copy, Debug, Default)]
pub struct MemDirectCandidateEncoderV1;

impl MemDirectCandidateEncoderV1 {
    pub fn encode_checked(
        &self,
        parameters: &CellMemCreditParameterV1,
        cumulative_credit_q24: i128,
        eta_q24: u32,
    ) -> Result<Vec<u8>, MemDirectParameterErrorV1> {
        let artifact =
            LoadedSequenceHeadV1::decode(parameters.head_bytes(), parameters.head_content_digest())
                .map_err(MemDirectParameterErrorV1::Artifact)?;
        if artifact.head().cell_id() != &parameters.parameter_scope().cell_id
            || checked_bias(artifact.head().bias_q24())? != parameters.bias_q24()
        {
            return Err(MemDirectParameterErrorV1::Binding);
        }
        let bias = bias_quarter_candidate_q24(
            i64::from(parameters.bias_q24()),
            cumulative_credit_q24,
            i64::from(eta_q24),
        )
        .map_err(|error| match error {
            MemDirectArithmeticErrorV1::Domain => MemDirectParameterErrorV1::InvalidNumericDomain,
            MemDirectArithmeticErrorV1::Overflow => MemDirectParameterErrorV1::ArithmeticOverflow,
        })?;
        artifact
            .with_bias_bytes(parameters.head_bytes(), bias)
            .map_err(MemDirectParameterErrorV1::Artifact)
    }
}

impl CellMemCreditCandidateEncoderV1 for MemDirectCandidateEncoderV1 {
    fn encode_candidate(
        &self,
        parameters: &CellMemCreditParameterV1,
        cumulative_credit_q24: i128,
        eta_q24: u32,
    ) -> Result<Vec<u8>, CellExecutionError> {
        self.encode_checked(parameters, cumulative_credit_q24, eta_q24)
            .map_err(|error| match error {
                MemDirectParameterErrorV1::Capacity
                | MemDirectParameterErrorV1::ArithmeticOverflow => {
                    CellExecutionError::CapacityExceeded
                }
                MemDirectParameterErrorV1::InvalidNumericDomain => CellExecutionError::InvalidInput,
                MemDirectParameterErrorV1::Cell(error) => error,
                _ => CellExecutionError::ModelBindingMismatch,
            })
    }
}

fn checked_bias(value: i64) -> Result<i32, MemDirectParameterErrorV1> {
    const Q: i64 = 1 << 24;
    if !(-Q..=Q).contains(&value) || value % 4 != 0 {
        return Err(MemDirectParameterErrorV1::InvalidNumericDomain);
    }
    i32::try_from(value).map_err(|_| MemDirectParameterErrorV1::InvalidNumericDomain)
}

#[cfg(test)]
#[path = "mem_direct_parameter_v1_tests.rs"]
mod tests;
