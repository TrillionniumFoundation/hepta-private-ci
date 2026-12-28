//! Bounded parameter material for the direct-bias MEM credit profile.
//! The real parameter owner is retained by the worker adapter, outside Neuron.
//! Structural checks and a digest do not authenticate a head's parameter source.

use codex_hepta_types::Digest32;

use crate::CellExecutionError;
use crate::CellScopeV1;

pub const CELL_MEM_CREDIT_HEAD_MAX_BYTES_V1: usize = 65_536;
pub const CELL_MEM_CREDIT_SOURCE_MAX_BYTES_V1: usize = 16_384;
pub(crate) const CREDIT_Q24: i32 = 1 << 24;

/// Immutable complete parent material supplied by the host's owned adapter.
/// `source_material` is the profile's canonical bundle/selection-receipt wire.
/// This crate retains it but cannot certify its cross-crate authority or infer
/// the bias from opaque head bytes; the actual worker decoder establishes that.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemCreditParameterV1 {
    parameter_scope: CellScopeV1,
    definition_digest: Digest32,
    compatibility_digest: Digest32,
    bundle_digest: Digest32,
    head_content_digest: Digest32,
    source_material: Vec<u8>,
    head_bytes: Vec<u8>,
    bias_q24: i32,
    identity: Digest32,
}

impl CellMemCreditParameterV1 {
    /// Check bounded representation and the direct-quarter numeric domain.
    /// Calling this constructor alone grants no parameter, dispatch or use rights.
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        parameter_scope: CellScopeV1,
        definition_digest: Digest32,
        compatibility_digest: Digest32,
        bundle_digest: Digest32,
        head_content_digest: Digest32,
        source_material: Vec<u8>,
        head_bytes: Vec<u8>,
        bias_q24: i32,
    ) -> Result<Self, CellExecutionError> {
        if source_material.is_empty()
            || source_material.len() > CELL_MEM_CREDIT_SOURCE_MAX_BYTES_V1
            || head_bytes.is_empty()
            || head_bytes.len() > CELL_MEM_CREDIT_HEAD_MAX_BYTES_V1
            || [
                &parameter_scope.agent_id,
                &parameter_scope.cell_id,
                &parameter_scope.run_id,
            ]
            .iter()
            .any(|id| id.as_str().len() > 256)
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        if parameter_scope.principal_digest.is_zero()
            || [
                definition_digest,
                compatibility_digest,
                bundle_digest,
                head_content_digest,
            ]
            .iter()
            .any(|digest| digest.is_zero())
            || !(-CREDIT_Q24..=CREDIT_Q24).contains(&bias_q24)
            || bias_q24 % 4 != 0
        {
            return Err(CellExecutionError::InvalidInput);
        }
        if Digest32::of_bytes(&head_bytes) != head_content_digest {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        let mut wire = b"hepta.cell.mem-direct-bias-quarter.parameters.v1\0".to_vec();
        for digest in [
            parameter_scope.digest(),
            definition_digest,
            compatibility_digest,
            bundle_digest,
            head_content_digest,
        ] {
            wire.extend_from_slice(digest.as_array());
        }
        wire.extend_from_slice(&bias_q24.to_be_bytes());
        for bytes in [&source_material, &head_bytes] {
            wire.extend_from_slice(&(bytes.len() as u64).to_be_bytes());
            wire.extend_from_slice(bytes);
        }
        let identity = Digest32::of_bytes(&wire);
        Ok(Self {
            parameter_scope,
            definition_digest,
            compatibility_digest,
            bundle_digest,
            head_content_digest,
            source_material,
            head_bytes,
            bias_q24,
            identity,
        })
    }

    pub fn parameter_scope(&self) -> &CellScopeV1 {
        &self.parameter_scope
    }

    pub fn definition_digest(&self) -> Digest32 {
        self.definition_digest
    }

    pub fn compatibility_digest(&self) -> Digest32 {
        self.compatibility_digest
    }

    pub fn bundle_digest(&self) -> Digest32 {
        self.bundle_digest
    }

    pub fn head_content_digest(&self) -> Digest32 {
        self.head_content_digest
    }

    pub fn source_material(&self) -> &[u8] {
        &self.source_material
    }

    pub fn head_bytes(&self) -> &[u8] {
        &self.head_bytes
    }

    pub fn bias_q24(&self) -> i32 {
        self.bias_q24
    }

    pub fn identity(&self) -> Digest32 {
        self.identity
    }
}

/// A host adapter retaining the real original parameter/CAS owners.
/// The production worker implements this using its owned parameter reader.
/// It must not reload a newer selection, replace the clock, or rebuild authority.
/// The credit owner borrows and measures material before making its retained copy;
/// it checks the complete material remains equal across currentness calls.
pub trait CellMemCreditParameterSourceV1 {
    fn parameters(&self) -> &CellMemCreditParameterV1;

    /// Sample the original retained owner clock and require its current binding.
    /// Used for new dispatch, not for replaying a previously recorded result.
    fn require_current(&mut self) -> Result<(), CellExecutionError>;
}

/// Deterministic, side-effect-free head encoding for a checked cumulative credit.
/// The worker decodes the original parent, applies the fixed Q24/grid4 rule, and
/// re-decodes the candidate while preserving every other decoded parameter.
/// This callback cannot grant adoption or mutate CURRENT. The owner retains the
/// complete returned bytes before acknowledging consume; cold duplicate reads
/// return those original bytes without another native call or another addition.
pub trait CellMemCreditCandidateEncoderV1 {
    fn encode_candidate(
        &self,
        parameters: &CellMemCreditParameterV1,
        cumulative_credit_q24: i128,
        eta_q24: u32,
    ) -> Result<Vec<u8>, CellExecutionError>;
}
