//! A different checkpoint origin with the same full numerical state extent.
//! These private shape helpers do not authenticate a normal return, a clock
//! domain or adoption. Only a separately validated genesis may install one.

use super::CHECKPOINT_BYTES;
use super::CellGaussianCheckpointV1;
use super::HEADER_BYTES;
use super::digest;
use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellGaussianKernelV1;
use crate::GaussianPriorMigrationReplyV1;
use crate::GaussianPriorMigrationRequestV1;
use codex_hepta_types::Digest32;

const MIGRATION_MAGIC: &[u8; 8] = b"HPTAGM01";

pub(crate) struct GaussianMigrationCheckpointInputV1<'a> {
    pub target: &'a CellGaussianKernelV1,
    pub target_body: Digest32,
    pub proposal: Digest32,
    pub source: &'a CellGaussianCheckpointV1,
    pub request: &'a GaussianPriorMigrationRequestV1,
    pub reply: &'a GaussianPriorMigrationReplyV1,
}

impl CellGaussianCheckpointV1 {
    /// Preserve the original observation clock as data. In particular this
    /// does not prove that two hosts, reboots or clock objects share its epoch.
    pub(crate) fn capture_migrated_numeric(
        input: &GaussianMigrationCheckpointInputV1<'_>,
    ) -> Result<Self, CellExecutionError> {
        let identity = input.request.identity();
        input
            .reply
            .verify_request(input.request)
            .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
        if identity.old_frame_digest != input.source.frame.digest()
            || identity.old_model_digest != input.source.complete_model_digest()
            || identity.new_model_digest != input.target.complete_model_digest()
            || identity.observation_clock_micros != input.source.monotonic_micros()
            || identity.target_generation != input.target.generation().get()
            || input.source.frame.generation().checked_add(1) != Some(identity.target_generation)
            || input.request.as_bytes()[64..1776]
                != input.source.bytes[HEADER_BYTES..HEADER_BYTES + 1712]
            || &input.request.as_bytes()[1776..3488] != input.target.model()
            || &input.request.as_bytes()[3488..] != input.source.frame.as_bytes()
            || input.target_body.is_zero()
            || input.proposal.is_zero()
        {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        let mut bytes = Vec::with_capacity(CHECKPOINT_BYTES);
        bytes.extend_from_slice(MIGRATION_MAGIC);
        for value in [
            input.target.digest(),
            digest(&input.source.bytes, 40),
            digest(&input.source.bytes, 72),
            input.target_body,
            input.proposal,
            input.source.digest(),
        ] {
            bytes.extend_from_slice(value.as_array());
        }
        // Numeric sequence is cursor+1, not the new journal's revision.
        bytes.extend_from_slice(&input.source.sequence().to_be_bytes());
        bytes.extend_from_slice(&input.source.monotonic_micros().to_be_bytes());
        bytes.extend_from_slice(input.target.model());
        bytes.extend_from_slice(input.reply.numeric_frame().as_bytes());
        Ok(Self {
            bytes: bytes.into_boxed_slice(),
            frame: input.reply.numeric_frame().clone(),
        })
    }

    /// A retained Migrate payload must match the full original proposal.
    /// Old decode_retained remains HPTAGC01-only; no RETURN record can select
    /// this parser merely by presenting a different checkpoint magic.
    pub(crate) fn decode_migrated_retained(
        input: &GaussianMigrationCheckpointInputV1<'_>,
        bytes: &[u8],
    ) -> Result<Self, CellExecutionError> {
        if bytes.len() != CHECKPOINT_BYTES || &bytes[..8] != MIGRATION_MAGIC {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let checkpoint = Self::capture_migrated_numeric(input)?;
        if checkpoint.bytes.as_ref() != bytes {
            return Err(CellExecutionError::JournalCorrupt);
        }
        Ok(checkpoint)
    }
}
