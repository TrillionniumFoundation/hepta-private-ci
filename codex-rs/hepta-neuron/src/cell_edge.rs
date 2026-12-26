//! One immutable numerical edge, separate from TaskFlow and model adoption.
//! Features are the actual base vector followed by ReLU of a pinned Cell's
//! actual action logits. Direct mode has no upstream Cell to execute.

use std::error::Error;
use std::fmt;
use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellHeadArtifactV1;
use crate::CellHeadV1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_shared_encoder_feature_digest_v1;

pub const CELL_EDGE_PROFILE_V1: &str = "cell-edge-base-plus-relu-q24-v1";

/// Source definition; a caller never supplies an interchangeable edge digest.
pub enum CellEdgeSourceV1 {
    Direct { input_width: usize },
    Relu { artifact_bytes: Vec<u8> },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellEdgeBindingV1 {
    pub encoder_digest: Digest32,
    pub base_encoder_digest: Digest32,
    pub base_generation: Generation,
    pub upstream_artifact_digest: Option<Digest32>,
    pub upstream_head_digest: Option<Digest32>,
    pub upstream_cell_id: Option<StableId>,
    pub input_width: usize,
    pub output_width: usize,
}

/// Wall time covers successful and failed calls, including hashing and copying.
/// Owner/head attempts are calls, not successful forwards; affine products are
/// full-shape upper bounds, including attempts that fail before all rows finish.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct CellEdgeCostV1 {
    pub calls: u64,
    pub base_owner_attempts: u64,
    pub upstream_head_attempts: u64,
    pub upstream_affine_products_bound: u64,
    pub relu_values: u64,
    pub produced_feature_words: u64,
    pub failed_calls: u64,
    pub construction_nanos: u128,
    pub elapsed_nanos: u128,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellEdgeError {
    Artifact,
    Binding,
    Width,
}

impl fmt::Display for CellEdgeError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for CellEdgeError {}

/// A host-owned feature driver over the existing Encoder and CellHead kernels.
/// This binds immutable content, not a live registry, teacher truth or consent.
pub struct CellEdgeEncoderV1<D> {
    base: SharedEncoderOwnerV1<D>,
    upstream: Option<CellHeadV1>,
    base_cell: StableId,
    binding: CellEdgeBindingV1,
    cost: CellEdgeCostV1,
}

impl<D: SharedEncoderDriver> CellEdgeEncoderV1<D> {
    pub fn new(
        base: SharedEncoderOwnerV1<D>,
        source: CellEdgeSourceV1,
    ) -> Result<Self, CellEdgeError> {
        let started = Instant::now();
        let (width, upstream, artifact_digest) = match source {
            CellEdgeSourceV1::Direct { input_width } => (input_width, None, None),
            CellEdgeSourceV1::Relu { artifact_bytes } => {
                let head = CellHeadArtifactV1::from_bytes(&artifact_bytes)
                    .map_err(|_| CellEdgeError::Artifact)?
                    .into_head();
                if head.encoder_digest() != base.encoder_digest()
                    || head.generation() != base.generation()
                {
                    return Err(CellEdgeError::Binding);
                }
                (
                    head.input_width(),
                    Some(head),
                    Some(Digest32::of_bytes(&artifact_bytes)),
                )
            }
        };
        let output_width = width + upstream.as_ref().map_or(0, CellHeadV1::action_width);
        if width == 0 || output_width > 64 {
            return Err(CellEdgeError::Width);
        }
        let base_cell = if let Some(head) = &upstream {
            head.cell_id().clone()
        } else {
            StableId::new("cell-edge-base-input").map_err(|_| CellEdgeError::Binding)?
        };
        let encoder_digest = Digest32::of_parts(&[
            CELL_EDGE_PROFILE_V1.as_bytes(),
            base.encoder_digest().as_array(),
            &base.generation().get().to_be_bytes(),
            &(width as u64).to_be_bytes(),
            &(output_width as u64).to_be_bytes(),
            artifact_digest.unwrap_or(Digest32::ZERO).as_array(),
        ]);
        let binding = CellEdgeBindingV1 {
            encoder_digest,
            base_encoder_digest: base.encoder_digest(),
            base_generation: base.generation(),
            upstream_artifact_digest: artifact_digest,
            upstream_head_digest: upstream.as_ref().map(CellHeadV1::head_digest),
            upstream_cell_id: upstream.as_ref().map(|head| head.cell_id().clone()),
            input_width: width,
            output_width,
        };
        Ok(Self {
            base,
            upstream,
            base_cell,
            binding,
            cost: CellEdgeCostV1 {
                construction_nanos: started.elapsed().as_nanos(),
                ..CellEdgeCostV1::default()
            },
        })
    }

    pub fn binding(&self) -> &CellEdgeBindingV1 {
        &self.binding
    }

    pub fn cost(&self) -> &CellEdgeCostV1 {
        &self.cost
    }

    /// Makes a fresh owner for the downstream generation; never relabels a batch.
    pub fn into_owner(
        self,
        generation: Generation,
    ) -> Result<SharedEncoderOwnerV1<Self>, SharedEncoderError> {
        SharedEncoderOwnerV1::new(self.binding.encoder_digest, generation, self)
    }
}

impl<D: SharedEncoderDriver> SharedEncoderDriver for CellEdgeEncoderV1<D> {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        let started = Instant::now();
        let products = self
            .upstream
            .as_ref()
            .map_or(0, |head| head.input_width() * (head.action_width() + 2));
        let additions = [
            (self.cost.calls, 1),
            (self.cost.base_owner_attempts, 1),
            (self.cost.upstream_head_attempts, 1),
            (self.cost.failed_calls, 1),
            (self.cost.upstream_affine_products_bound, products as u64),
            (self.cost.relu_values, self.binding.output_width as u64),
            (
                self.cost.produced_feature_words,
                self.binding.output_width as u64,
            ),
        ];
        if additions
            .into_iter()
            .any(|(current, increment)| current.checked_add(increment).is_none())
        {
            return Err(SharedEncoderDriverError::Rejected);
        }
        self.cost.calls += 1;
        let result = (|| {
            if request.encoder_digest != self.binding.encoder_digest {
                return Err(SharedEncoderDriverError::Rejected);
            }
            let inner = SharedEncoderRequestV1 {
                request_id: request.request_id.clone(),
                encoder_digest: self.base.encoder_digest(),
                generation: self.base.generation(),
                input_digest: request.input_digest,
                input_features_q24: request.input_features_q24.clone(),
            };
            self.cost.base_owner_attempts += 1;
            let batch = self
                .base
                .encode_for_cells(&inner, std::slice::from_ref(&self.base_cell))
                .map_err(|error| match error {
                    // Preserve backend uncertainty so the surrounding action
                    // owner can retain its original attempt and fence reuse.
                    SharedEncoderError::Driver(error) => error,
                    SharedEncoderError::EmptyDigest(_)
                    | SharedEncoderError::RequestBindingMismatch
                    | SharedEncoderError::InputDigestMismatch
                    | SharedEncoderError::EncoderBindingMismatch
                    | SharedEncoderError::GenerationMismatch
                    | SharedEncoderError::EmptyInput
                    | SharedEncoderError::InputLimitExceeded(_)
                    | SharedEncoderError::EmptyCells
                    | SharedEncoderError::CellLimitExceeded(_)
                    | SharedEncoderError::DuplicateCellId(_)
                    | SharedEncoderError::OutputDigestMismatch
                    | SharedEncoderError::EmptyOutput
                    | SharedEncoderError::OutputLimitExceeded(_)
                    | SharedEncoderError::InputRangeViolation
                    | SharedEncoderError::OutputRangeViolation
                    | SharedEncoderError::InvalidFeatureWidth(_)
                    | SharedEncoderError::OutputWidthMismatch { .. } => {
                        SharedEncoderDriverError::Rejected
                    }
                })?;
            let mut values = batch.feature_vector_q24().to_vec();
            if values.len() != self.binding.input_width {
                return Err(SharedEncoderDriverError::Rejected);
            }
            if let Some(head) = &self.upstream {
                self.cost.upstream_head_attempts += 1;
                self.cost.upstream_affine_products_bound +=
                    (head.input_width() * (head.action_width() + 2)) as u64;
                let output = head
                    .evaluate(&batch)
                    .map_err(|_| SharedEncoderDriverError::Rejected)?;
                if output.abstain {
                    return Err(SharedEncoderDriverError::Rejected);
                }
                values.extend(output.action_logits_q24.iter().map(|value| (*value).max(0)));
                self.cost.relu_values += head.action_width() as u64;
            }
            self.cost.produced_feature_words += values.len() as u64;
            Ok(SharedEncoderOutputV1 {
                request_id: request.request_id.clone(),
                generation: request.generation,
                encoder_digest: self.binding.encoder_digest,
                input_digest: request.input_digest,
                feature_digest: canonical_shared_encoder_feature_digest_v1(&values),
                feature_vector_q24: values,
            })
        })();
        self.cost.failed_calls += u64::from(result.is_err());
        self.cost.elapsed_nanos += started.elapsed().as_nanos();
        result
    }
}

#[cfg(test)]
#[path = "cell_edge_tests.rs"]
mod tests;
