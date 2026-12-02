//! One real Encoder owner serves a bounded compatible group of cold heads.
//! This does not add durable admission, cross-generation reuse or source trust.

use codex_hepta_types::Digest32;

use crate::CellActionHeadBindingV1;
use crate::CellActionHeadErrorV1;
use crate::CellHeadArtifactV1;
use crate::MAX_CELL_HEAD_ACTION_WIDTH_V1;
use crate::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use crate::MAX_CELL_HEAD_INPUT_WIDTH_V1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderOwnerV1;
use crate::cell_action_head::validate_spec;
use crate::cell_action_head_batch_types::*;

pub struct FrozenCellActionHeadBatchV1<D> {
    binding: CellActionHeadBatchBindingV1,
    artifacts: Vec<CellHeadArtifactV1>,
    encoder: SharedEncoderOwnerV1<D>,
    last_attempt: Option<CellActionHeadBatchAttemptV1>,
}

impl<D: SharedEncoderDriver> FrozenCellActionHeadBatchV1<D> {
    /// All borrowed byte/count/spec limits precede decoding and copying. Any
    /// incompatible member refuses the whole group before Encoder work.
    /// Cold-load/validation costs are outside the execute receipt and budget.
    pub fn from_bytes(
        entries: &[CellActionHeadBatchEntryV1<'_>],
        source: CellActionHeadBatchSourceV1,
        budget: CellActionHeadBatchBudgetV1,
        encoder: SharedEncoderOwnerV1<D>,
    ) -> Result<Self, CellActionHeadErrorV1> {
        let max_products = (MAX_CELL_ACTION_HEAD_BATCH_HEADS_V1
            * MAX_CELL_HEAD_INPUT_WIDTH_V1
            * (MAX_CELL_HEAD_ACTION_WIDTH_V1 + 2)) as u64;
        if entries.is_empty()
            || entries.len() > MAX_CELL_ACTION_HEAD_BATCH_HEADS_V1
            || !(1..=max_products).contains(&budget.max_head_products)
        {
            return Err(CellActionHeadErrorV1::Binding);
        }
        let source_digest = source.digest()?;
        let first = entries[0].spec;
        let mut total_bytes = 0_usize;
        for entry in entries {
            total_bytes = total_bytes.checked_add(entry.artifact_bytes.len())
                .ok_or(CellActionHeadErrorV1::Binding)?;
            if entry.artifact_bytes.len() > MAX_CELL_HEAD_ARTIFACT_BYTES_V1
                || total_bytes > MAX_CELL_ACTION_HEAD_BATCH_BYTES_V1
            {
                return Err(CellActionHeadErrorV1::Binding);
            }
            validate_spec(entry.spec)?;
            if entry.spec.source_profile_digest != first.source_profile_digest
                || entry.spec.source_input_width != first.source_input_width
            {
                return Err(CellActionHeadErrorV1::Binding);
            }
        }
        let mut artifacts: Vec<CellHeadArtifactV1> = Vec::with_capacity(entries.len());
        let mut heads: Vec<CellActionHeadBindingV1> = Vec::with_capacity(entries.len());
        let mut products = 0_u64;
        for entry in entries {
            if Digest32::of_bytes(entry.artifact_bytes) != entry.spec.artifact_digest {
                return Err(CellActionHeadErrorV1::Binding);
            }
            let artifact = CellHeadArtifactV1::from_bytes(entry.artifact_bytes)
                .map_err(CellActionHeadErrorV1::Artifact)?;
            let head = artifact.head();
            if encoder.encoder_digest() != head.encoder_digest()
                || encoder.generation() != head.generation()
                || heads.iter().any(|b| b.head_cell_id == *head.cell_id()
                    || b.feature_width != head.input_width())
            {
                return Err(CellActionHeadErrorV1::Binding);
            }
            let bound = (head.input_width() as u64)
                .checked_mul((head.action_width() + 2) as u64)
                .ok_or(CellActionHeadErrorV1::Binding)?;
            products = products.checked_add(bound).ok_or(CellActionHeadErrorV1::Binding)?;
            if products > budget.max_head_products {
                return Err(CellActionHeadErrorV1::Binding);
            }
            heads.push(CellActionHeadBindingV1::for_head(
                entry.spec.clone(), head, encoder.generation(),
            )?);
            artifacts.push(artifact);
        }
        let bytes = serde_json::to_vec(&(
            CELL_ACTION_HEAD_BATCH_PROFILE_V1,
            "binding",
            source_digest.into_array(),
            budget.max_head_products,
            heads.iter().map(|h| h.binding_digest.into_array()).collect::<Vec<_>>(),
        )).map_err(|_| CellActionHeadErrorV1::Encoding)?;
        Ok(Self {
            binding: CellActionHeadBatchBindingV1 {
                source, heads, budget, binding_digest: Digest32::of_bytes(&bytes),
            },
            artifacts, encoder, last_attempt: None,
        })
    }

    pub fn binding(&self) -> &CellActionHeadBatchBindingV1 {
        &self.binding
    }

    /// This last-key receipt is process-local, not a history/deduplication ledger.
    pub fn last_attempt(&self) -> Option<&CellActionHeadBatchAttemptV1> {
        self.last_attempt.as_ref()
    }
}
