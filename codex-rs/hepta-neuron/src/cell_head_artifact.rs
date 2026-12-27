//! Canonical frozen dense heads. This codec grants no adoption or owner authority.

use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::CellHeadError;
use crate::CellHeadV1;

pub const CELL_HEAD_ARTIFACT_PROFILE_V1: &str = "cell-head-affine-q24-v1";
/// Wire byte limit, not an allocator or process RSS limit.
pub const MAX_CELL_HEAD_ARTIFACT_BYTES_V1: usize = 1_048_576;

/// An immutable dense head, separate from the diagonal readout artifact family.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadArtifactV1 {
    head: CellHeadV1,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct WireHead {
    profile: String,
    cell_id: String,
    generation: u64,
    encoder_digest: [u8; 32],
    head_digest: [u8; 32],
    input_width: usize,
    action_width: usize,
    weights_q24: Vec<i64>,
    bias_q24: Vec<i64>,
    abstain_threshold_q24: i64,
}

impl CellHeadArtifactV1 {
    pub fn from_head(head: CellHeadV1) -> Self {
        Self { head }
    }

    pub fn head(&self) -> &CellHeadV1 {
        &self.head
    }

    pub fn into_head(self) -> CellHeadV1 {
        self.head
    }

    pub fn to_bytes(&self) -> Result<Vec<u8>, CellHeadArtifactError> {
        let head = &self.head;
        let wire = WireHead {
            profile: CELL_HEAD_ARTIFACT_PROFILE_V1.to_owned(),
            cell_id: head.cell_id().as_str().to_owned(),
            generation: head.generation().get(),
            encoder_digest: *head.encoder_digest().as_array(),
            head_digest: *head.head_digest().as_array(),
            input_width: head.input_width(),
            action_width: head.action_width(),
            weights_q24: head.weights_q24().to_vec(),
            bias_q24: head.bias_q24().to_vec(),
            abstain_threshold_q24: head.abstain_threshold_q24(),
        };
        let bytes = serde_json::to_vec(&wire).map_err(|_| CellHeadArtifactError::Encoding)?;
        if bytes.len() > MAX_CELL_HEAD_ARTIFACT_BYTES_V1 {
            return Err(CellHeadArtifactError::ByteLimit);
        }
        Ok(bytes)
    }

    /// Decode only canonical bytes; all head invariants are rechecked by the
    /// original constructor. A valid digest proves content, not provenance.
    pub fn from_bytes(bytes: &[u8]) -> Result<Self, CellHeadArtifactError> {
        if bytes.len() > MAX_CELL_HEAD_ARTIFACT_BYTES_V1 {
            return Err(CellHeadArtifactError::ByteLimit);
        }
        let wire: WireHead =
            serde_json::from_slice(bytes).map_err(|_| CellHeadArtifactError::Encoding)?;
        if wire.profile != CELL_HEAD_ARTIFACT_PROFILE_V1 {
            return Err(CellHeadArtifactError::Profile);
        }
        let head = CellHeadV1::new(
            StableId::new(wire.cell_id).map_err(|_| CellHeadArtifactError::Identity)?,
            Generation::new(wire.generation).map_err(|_| CellHeadArtifactError::Identity)?,
            Digest32::from_array(wire.encoder_digest),
            Digest32::from_array(wire.head_digest),
            wire.input_width,
            wire.action_width,
            wire.weights_q24,
            wire.bias_q24,
            wire.abstain_threshold_q24,
        )
        .map_err(CellHeadArtifactError::Head)?;
        let artifact = Self { head };
        if artifact.to_bytes()? != bytes {
            return Err(CellHeadArtifactError::NonCanonical);
        }
        Ok(artifact)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadArtifactError {
    ByteLimit,
    Encoding,
    Profile,
    Identity,
    NonCanonical,
    Head(CellHeadError),
}

impl fmt::Display for CellHeadArtifactError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for CellHeadArtifactError {}

#[cfg(test)]
#[path = "cell_head_artifact_tests.rs"]
mod tests;
