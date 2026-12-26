//! One real Encoder owner serves a bounded compatible group of cold heads.
//! This does not add durable admission, cross-generation reuse or source trust.

use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::CellActionHeadBindingV1;
use crate::CellActionHeadErrorV1;
use crate::CellActionHeadFeaturesV1;
use crate::CellHeadArtifactV1;
use crate::MAX_CELL_HEAD_ACTION_WIDTH_V1;
use crate::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use crate::MAX_CELL_HEAD_INPUT_WIDTH_V1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderError;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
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
            total_bytes = total_bytes
                .checked_add(entry.artifact_bytes.len())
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
                || heads.iter().any(|b| {
                    b.head_cell_id == *head.cell_id() || b.feature_width != head.input_width()
                })
            {
                return Err(CellActionHeadErrorV1::Binding);
            }
            let bound = (head.input_width() as u64)
                .checked_mul((head.action_width() + 2) as u64)
                .ok_or(CellActionHeadErrorV1::Binding)?;
            products = products
                .checked_add(bound)
                .ok_or(CellActionHeadErrorV1::Binding)?;
            if products > budget.max_head_products {
                return Err(CellActionHeadErrorV1::Binding);
            }
            heads.push(CellActionHeadBindingV1::for_head(
                entry.spec.clone(),
                head,
                encoder.generation(),
            )?);
            artifacts.push(artifact);
        }
        let bytes = serde_json::to_vec(&(
            CELL_ACTION_HEAD_BATCH_PROFILE_V1,
            "binding",
            source_digest.into_array(),
            budget.max_head_products,
            heads
                .iter()
                .map(|h| h.binding_digest.into_array())
                .collect::<Vec<_>>(),
        ))
        .map_err(|_| CellActionHeadErrorV1::Encoding)?;
        Ok(Self {
            binding: CellActionHeadBatchBindingV1 {
                source,
                heads,
                budget,
                binding_digest: Digest32::of_bytes(&bytes),
            },
            artifacts,
            encoder,
            last_attempt: None,
        })
    }

    pub fn binding(&self) -> &CellActionHeadBatchBindingV1 {
        &self.binding
    }

    /// This last-key receipt is process-local, not a history/deduplication ledger.
    pub fn last_attempt(&self) -> Option<&CellActionHeadBatchAttemptV1> {
        self.last_attempt.as_ref()
    }

    /// Execute one admitted group, sharing the genuine batch with all heads.
    /// Exact last-key replay returns the original cost, not another charge;
    /// replay validation itself is not free. Historical keys need the host's
    /// durable ledger. An indeterminate owner is permanently fenced here; cold
    /// construction does not establish that an older backend has quiesced.
    pub fn execute(
        &mut self,
        request: &CellActionHeadBatchRequestV1,
    ) -> CellActionHeadBatchAttemptV1 {
        let started = Instant::now();
        let mut validated = request.digest_for(&self.binding);
        let request_digest = validated.as_ref().ok().copied();
        if let Some(original) = &self.last_attempt {
            if request_digest.is_some() && request_digest == original.request_digest {
                return original.clone();
            }
            if matches!(
                &original.outcome,
                Err(CellActionHeadErrorV1::Encoder(SharedEncoderError::Driver(
                    SharedEncoderDriverError::Indeterminate
                )))
            ) {
                validated = Err(CellActionHeadErrorV1::DispatchFenced);
            } else if request.request_id == original.request_id {
                validated = Err(CellActionHeadErrorV1::Request);
            }
        }
        let mut cost = CellActionHeadBatchCostV1::default();
        let mut features = None;
        let outcome = validated.and_then(|shared_work_digest| {
            let first = &self.binding.heads[0];
            let input = SharedEncoderRequestV1 {
                request_id: request.request_id.clone(),
                generation: first.feature_generation,
                encoder_digest: first.feature_space_digest,
                input_digest: request.input_digest,
                input_features_q24: request.input_q24.clone(),
            };
            let cells = self
                .binding
                .heads
                .iter()
                .map(|h| h.head_cell_id.clone())
                .collect::<Vec<_>>();
            cost.encoder_owner_attempts += 1;
            let batch = self
                .encoder
                .encode_for_cells(&input, &cells)
                .map_err(CellActionHeadErrorV1::Encoder)?;
            features = Some(CellActionHeadFeaturesV1 {
                feature_digest: batch.feature_digest(),
                values_q24: batch.shared_feature_vector_q24(),
            });
            let mut results = Vec::with_capacity(self.artifacts.len());
            for (artifact, binding) in self.artifacts.iter().zip(&self.binding.heads) {
                let head = artifact.head();
                let head_products_bound = (head.input_width() * (head.action_width() + 2)) as u64;
                let head_started = Instant::now();
                cost.head_attempts += 1;
                cost.head_products_bound += head_products_bound;
                let outcome = head.evaluate(&batch);
                results.push(CellActionHeadBatchResultV1 {
                    binding_digest: binding.binding_digest,
                    shared_work_digest,
                    outcome,
                    head_attempts: 1,
                    head_products_bound,
                    elapsed_nanos: head_started.elapsed().as_nanos(),
                });
            }
            Ok(results)
        });
        cost.elapsed_nanos = started.elapsed().as_nanos();
        let attempt = CellActionHeadBatchAttemptV1 {
            profile: CELL_ACTION_HEAD_BATCH_PROFILE_V1,
            binding_digest: self.binding.binding_digest,
            request_id: request.request_id.clone(),
            request_digest,
            features,
            outcome,
            cost,
            authority: AuthorityPosture::DENY_ALL,
        };
        // Invalid/conflicting/fenced requests cannot erase a prior cost receipt.
        if attempt.cost.encoder_owner_attempts != 0 {
            self.last_attempt = Some(attempt.clone());
        }
        attempt
    }
}

#[cfg(test)]
#[path = "cell_action_head_batch_tests.rs"]
mod tests;
