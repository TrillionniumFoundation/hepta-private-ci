//! Canonical HCSN Pen result bytes for an existing task settlement commitment.
//!
//! The producer binds the task, model, manifest and input together with the
//! original numeric output. Parsing verifies representation only. These bytes
//! do not establish that inference occurred, authorize an effect, or approve
//! payment; those decisions remain with the existing owners and consumers.

use std::fmt;

use crate::Sha256Digest;

/// Exact length of the version-one wire representation.
pub const HCSN_PEN_TASK_RESULT_BYTES_V1: usize = 276;

const MAGIC: &[u8; 8] = b"HCPENR01";
const OUTPUT_ENCODING: u16 = 1;
const OUTPUT_OFFSET: usize = 234;

/// A bounded result commitment; every digest is its raw 32-byte value.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnPenTaskResultV1 {
    pub network: [u8; 32],
    pub parameters: [u8; 32],
    pub task_id: [u8; 32],
    /// SHA-256 of the artifact's exact stable-ID UTF-8 bytes, without a newline.
    pub artifact_id_sha256: [u8; 32],
    pub model_sha256: [u8; 32],
    pub manifest_sha256: [u8; 32],
    pub input_sha256: [u8; 32],
    /// Ten finite f32 logits in little-endian order, then one little-endian u16
    /// spike count. Signed zero is preserved; NaN and infinity are rejected.
    pub output: [u8; 42],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnPenTaskResultErrorV1 {
    Length,
    Schema,
    OutputEncoding,
    NonFiniteLogit(usize),
}

impl fmt::Display for HcsnPenTaskResultErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Length => f.write_str("HCSN Pen task result requires exactly 276 bytes"),
            Self::Schema => f.write_str("unsupported HCSN Pen task result schema"),
            Self::OutputEncoding => f.write_str("unsupported HCSN Pen output encoding"),
            Self::NonFiniteLogit(index) => write!(f, "non-finite HCSN Pen logit at index {index}"),
        }
    }
}

impl std::error::Error for HcsnPenTaskResultErrorV1 {}

impl HcsnPenTaskResultV1 {
    /// Encode the versioned, fixed-width representation in field declaration
    /// order. A consumer can use its SHA-256 as the existing task output digest.
    pub fn encode(&self) -> Result<[u8; HCSN_PEN_TASK_RESULT_BYTES_V1], HcsnPenTaskResultErrorV1> {
        self.validate_output()?;
        let mut wire = [0_u8; HCSN_PEN_TASK_RESULT_BYTES_V1];
        wire[..8].copy_from_slice(MAGIC);
        let mut cursor = 8;
        for digest in [
            &self.network,
            &self.parameters,
            &self.task_id,
            &self.artifact_id_sha256,
            &self.model_sha256,
            &self.manifest_sha256,
            &self.input_sha256,
        ] {
            wire[cursor..cursor + 32].copy_from_slice(digest);
            cursor += 32;
        }
        wire[cursor..OUTPUT_OFFSET].copy_from_slice(&OUTPUT_ENCODING.to_le_bytes());
        wire[OUTPUT_OFFSET..].copy_from_slice(&self.output);
        Ok(wire)
    }

    /// Decode exactly one result. Truncation, trailing bytes, unknown versions,
    /// unknown output encodings and non-finite logits are rejected.
    pub fn decode(wire: &[u8]) -> Result<Self, HcsnPenTaskResultErrorV1> {
        if wire.len() != HCSN_PEN_TASK_RESULT_BYTES_V1 {
            return Err(HcsnPenTaskResultErrorV1::Length);
        }
        if &wire[..8] != MAGIC {
            return Err(HcsnPenTaskResultErrorV1::Schema);
        }
        if wire[232..OUTPUT_OFFSET] != OUTPUT_ENCODING.to_le_bytes() {
            return Err(HcsnPenTaskResultErrorV1::OutputEncoding);
        }
        let mut digests = [[0_u8; 32]; 7];
        for (digest, source) in digests.iter_mut().zip(wire[8..232].chunks_exact(32)) {
            digest.copy_from_slice(source);
        }
        let [
            network,
            parameters,
            task_id,
            artifact_id_sha256,
            model_sha256,
            manifest_sha256,
            input_sha256,
        ] = digests;
        let mut output = [0_u8; 42];
        output.copy_from_slice(&wire[OUTPUT_OFFSET..]);
        let result = Self {
            network,
            parameters,
            task_id,
            artifact_id_sha256,
            model_sha256,
            manifest_sha256,
            input_sha256,
            output,
        };
        result.validate_output()?;
        Ok(result)
    }

    /// Commit the complete canonical representation, including all context.
    pub fn commitment(&self) -> Result<Sha256Digest, HcsnPenTaskResultErrorV1> {
        Ok(Sha256Digest::for_bytes(&self.encode()?))
    }

    fn validate_output(&self) -> Result<(), HcsnPenTaskResultErrorV1> {
        for (index, bytes) in self.output[..40].chunks_exact(4).enumerate() {
            let value = f32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]);
            if !value.is_finite() {
                return Err(HcsnPenTaskResultErrorV1::NonFiniteLogit(index));
            }
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "hcsn_pen_task_result_tests.rs"]
mod tests;
