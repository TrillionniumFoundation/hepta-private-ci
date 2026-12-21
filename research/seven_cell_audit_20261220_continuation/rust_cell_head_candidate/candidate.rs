use std::collections::BTreeSet;
use std::sync::Arc;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::MAX_CELL_HEAD_Q24_V1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::codec::HeadAdapterError;
use crate::codec::MAX_ACTION;
use crate::codec::MAX_INPUT;
use crate::codec::decode_head_v1;
use crate::codec::encode_head_v1;

/// Coordinates name only action rows; value, uncertainty, and bias are excluded.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct ActionWeightV1 {
    pub action: usize,
    pub feature: usize,
}

impl ActionWeightV1 {
    pub fn parameter_id(self) -> Result<StableId, HeadAdapterError> {
        if self.action >= MAX_ACTION || self.feature >= MAX_INPUT {
            return Err(HeadAdapterError::Mask);
        }
        StableId::new(format!(
            "head.action-weight.r{}.c{}",
            self.action, self.feature
        ))
        .map_err(|_| HeadAdapterError::Identity)
    }
}

/// Immutable bytes and typed head. No qualification or publication capability.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadCandidateV1 {
    head: CellHeadV1,
    payload: Arc<[u8]>,
    payload_digest: Digest32,
    source_payload_digest: Digest32,
    source_head_digest: Digest32,
    trainable_mask_digest: Digest32,
    changed_parameters: Arc<[StableId]>,
}

impl HeadCandidateV1 {
    pub fn head(&self) -> &CellHeadV1 {
        &self.head
    }
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
    pub fn payload_digest(&self) -> Digest32 {
        self.payload_digest
    }
    pub fn source_payload_digest(&self) -> Digest32 {
        self.source_payload_digest
    }
    pub fn source_head_digest(&self) -> Digest32 {
        self.source_head_digest
    }
    pub fn trainable_mask_digest(&self) -> Digest32 {
        self.trainable_mask_digest
    }
    pub fn changed_parameters(&self) -> &[StableId] {
        &self.changed_parameters
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum HeadConstructionV1 {
    NoUpdate {
        source_payload_digest: Digest32,
        source_head_digest: Digest32,
        generation: Generation,
    },
    Candidate(Box<HeadCandidateV1>),
}

/// Same ordered length framing as product propose_cell_update's mask check.
pub fn action_mask_digest_v1(mask: &[ActionWeightV1]) -> Result<Digest32, HeadAdapterError> {
    if mask.is_empty() || mask.len() > 256 {
        return Err(HeadAdapterError::Mask);
    }
    let mut seen = BTreeSet::new();
    let mut bytes = b"hepta.cell.trainable-mask.v1".to_vec();
    for coordinate in mask {
        if !seen.insert(coordinate) {
            return Err(HeadAdapterError::Mask);
        }
        let id = coordinate.parameter_id()?;
        bytes.extend_from_slice(&(id.as_str().len() as u32).to_be_bytes());
        bytes.extend_from_slice(id.as_str().as_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
}

/// Construct from externally pinned source bytes and final Q24 weight values.
/// This does not fit data, grant adoption, or create a successor for NoUpdate.
pub fn construct_action_candidate_v1(
    source_payload: &[u8],
    expected_source_pin: Digest32,
    mask: &[ActionWeightV1],
    expected_mask_digest: Digest32,
    proposed_q24: &[i64],
) -> Result<HeadConstructionV1, HeadAdapterError> {
    let source = decode_head_v1(source_payload, expected_source_pin)?;
    let mask_digest = action_mask_digest_v1(mask)?;
    if expected_mask_digest != mask_digest || proposed_q24.len() != mask.len() {
        return Err(HeadAdapterError::Mask);
    }
    let mut weights = source.weights_q24().to_vec();
    let mut changed = Vec::new();
    for (coordinate, &value) in mask.iter().zip(proposed_q24) {
        if coordinate.action >= source.action_width() || coordinate.feature >= source.input_width()
        {
            return Err(HeadAdapterError::Mask);
        }
        if !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(&value) {
            return Err(HeadAdapterError::ParameterRange);
        }
        let index = coordinate.action * source.input_width() + coordinate.feature;
        if weights[index] != value {
            changed.push(coordinate.parameter_id()?);
            weights[index] = value;
        }
    }
    if changed.is_empty() {
        return Ok(HeadConstructionV1::NoUpdate {
            source_payload_digest: expected_source_pin,
            source_head_digest: source.head_digest(),
            generation: source.generation(),
        });
    }
    let generation = source
        .generation()
        .next()
        .map_err(|_| HeadAdapterError::GenerationOverflow)?;
    let digest = canonical_cell_head_digest_v1(
        source.cell_id(),
        generation,
        source.encoder_digest(),
        source.input_width(),
        source.action_width(),
        &weights,
        source.bias_q24(),
        source.abstain_threshold_q24(),
    );
    let head = CellHeadV1::new(
        source.cell_id().clone(),
        generation,
        source.encoder_digest(),
        digest,
        source.input_width(),
        source.action_width(),
        weights,
        source.bias_q24().to_vec(),
        source.abstain_threshold_q24(),
    )
    .map_err(HeadAdapterError::Head)?;
    let payload = encode_head_v1(&head)?;
    Ok(HeadConstructionV1::Candidate(Box::new(HeadCandidateV1 {
        head,
        payload_digest: Digest32::of_bytes(&payload),
        payload: Arc::from(payload),
        source_payload_digest: expected_source_pin,
        source_head_digest: source.head_digest(),
        trainable_mask_digest: mask_digest,
        changed_parameters: Arc::from(changed),
    })))
}
