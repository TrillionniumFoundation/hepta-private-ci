//! Pure candidate construction; caller-declared addresses confer no authority.
//! A head is not a runtime bundle. This module does not verify a norm profile,
//! mutation policy, evaluator independence, selection or adoption permission.

use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_plasticity::ParameterDeltaV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;

/// Semantic row in the existing action/value/uncertainty layout.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum CellHeadRowV1 {
    Action(usize),
    Value,
    Uncertainty,
}

/// Explicit coordinate, interpreted only against the supplied, digest-bound head.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum CellHeadParameterAddressV1 {
    Weight { row: CellHeadRowV1, feature: usize },
    Bias { row: CellHeadRowV1 },
}

/// Declares a mapping; parameter/layer names are never parsed as coordinates.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadParameterEditV1 {
    pub address: CellHeadParameterAddressV1,
    pub delta: ParameterDeltaV2,
}

/// Immutable numerical candidate, without a publication or admission token.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadCandidateV1 {
    base_head_digest: Digest32,
    request_digest: Digest32,
    head: CellHeadV1,
}

impl CellHeadCandidateV1 {
    pub fn base_head_digest(&self) -> Digest32 {
        self.base_head_digest
    }

    pub fn request_digest(&self) -> Digest32 {
        self.request_digest
    }

    pub fn head(&self) -> &CellHeadV1 {
        &self.head
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadCandidateErrorV1 {
    BaseMismatch,
    GenerationMismatch,
    InvalidEditCount,
    DuplicateParameterId,
    DuplicateAddress,
    AddressOutOfBounds,
    InvalidDelta,
    NonExactDelta,
    ArithmeticOverflow,
    Head(CellHeadError),
}

impl fmt::Display for CellHeadCandidateErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for CellHeadCandidateErrorV1 {}

/// Materialize exactly the next generation, leaving the borrowed base unchanged.
///
/// Q32 increments must be exactly representable in Q24 (raw divisible by 256).
/// Bounds constrain each increment, not the resulting parameter. No rounding or
/// clipping occurs. IDs are globally unique, and distinct IDs cannot alias an
/// address. Input order is irrelevant: canonical order is weights then biases,
/// with action rows in index order, then value and uncertainty, then features.
/// The request digest binds the complete base preimage, next generation, typed
/// addresses and every original delta field, including bounds and evidence.
/// Evidence is checked for nonzero identity only; this is not authentication.
pub fn materialize_cell_head_candidate_v1(
    base: &CellHeadV1,
    expected_base_head_digest: Digest32,
    candidate_generation: Generation,
    edits: &[CellHeadParameterEditV1],
) -> Result<CellHeadCandidateV1, CellHeadCandidateErrorV1> {
    use CellHeadCandidateErrorV1 as E;
    if base.head_digest() != expected_base_head_digest {
        return Err(E::BaseMismatch);
    }
    if base.generation().next().ok() != Some(candidate_generation) {
        return Err(E::GenerationMismatch);
    }
    if edits.is_empty() || edits.len() > base.weights_q24().len() + base.bias_q24().len() {
        return Err(E::InvalidEditCount);
    }
    let mut ordered: Vec<_> = edits.iter().collect();
    ordered.sort_unstable_by_key(|edit| edit.address);
    let mut parameter_ids = BTreeSet::new();
    let mut addresses = BTreeSet::new();
    let mut weights = base.weights_q24().to_vec();
    let mut bias = base.bias_q24().to_vec();
    let mut request = Digest32Builder::default();
    request.update(b"hepta.intelligence.cell-head-candidate.v1");
    let base_bytes = base.canonical_bytes();
    request.update(&(base_bytes.len() as u64).to_be_bytes());
    request.update(&base_bytes);
    request.update(expected_base_head_digest.as_array());
    request.update(&candidate_generation.get().to_be_bytes());
    request.update(&(edits.len() as u64).to_be_bytes());
    for edit in ordered {
        let delta = &edit.delta;
        if !parameter_ids.insert(&delta.parameter_id) {
            return Err(E::DuplicateParameterId);
        }
        if !addresses.insert(edit.address) {
            return Err(E::DuplicateAddress);
        }
        let semantic_row = match edit.address {
            CellHeadParameterAddressV1::Weight { row, .. }
            | CellHeadParameterAddressV1::Bias { row } => row,
        };
        let row = match semantic_row {
            CellHeadRowV1::Action(index) if index < base.action_width() => index,
            CellHeadRowV1::Action(_) => return Err(E::AddressOutOfBounds),
            CellHeadRowV1::Value => base.action_width(),
            CellHeadRowV1::Uncertainty => base.action_width() + 1,
        };
        let slot = match edit.address {
            CellHeadParameterAddressV1::Weight { feature, .. } => {
                if feature >= base.input_width() {
                    return Err(E::AddressOutOfBounds);
                }
                request.update(&[0]);
                request.update(&(feature as u64).to_be_bytes());
                &mut weights[row * base.input_width() + feature]
            }
            CellHeadParameterAddressV1::Bias { .. } => {
                request.update(&[1]);
                &mut bias[row]
            }
        };
        match semantic_row {
            CellHeadRowV1::Action(index) => {
                request.update(&[0]);
                request.update(&(index as u64).to_be_bytes());
            }
            CellHeadRowV1::Value => request.update(&[1]),
            CellHeadRowV1::Uncertainty => request.update(&[2]),
        }
        if delta.delta == FixedQ32::ZERO
            || delta.evidence_digest.is_zero()
            || delta.lower_bound > delta.upper_bound
            || delta.delta < delta.lower_bound
            || delta.delta > delta.upper_bound
        {
            return Err(E::InvalidDelta);
        }
        if delta.delta.raw() % 256 != 0 {
            return Err(E::NonExactDelta);
        }
        let value = i128::from(*slot)
            .checked_add(i128::from(delta.delta.raw() / 256))
            .ok_or(E::ArithmeticOverflow)?;
        *slot = i64::try_from(value).map_err(|_| E::ArithmeticOverflow)?;
        for id in [&delta.layer_id, &delta.parameter_id] {
            request.update(&(id.as_str().len() as u64).to_be_bytes());
            request.update(id.as_str().as_bytes());
        }
        for number in [delta.delta, delta.lower_bound, delta.upper_bound] {
            request.update(&number.raw().to_be_bytes());
        }
        request.update(delta.evidence_digest.as_array());
    }
    let head_digest = canonical_cell_head_digest_v1(
        base.cell_id(),
        candidate_generation,
        base.encoder_digest(),
        base.input_width(),
        base.action_width(),
        &weights,
        &bias,
        base.abstain_threshold_q24(),
    );
    let head = CellHeadV1::new(
        base.cell_id().clone(),
        candidate_generation,
        base.encoder_digest(),
        head_digest,
        base.input_width(),
        base.action_width(),
        weights,
        bias,
        base.abstain_threshold_q24(),
    )
    .map_err(E::Head)?;
    Ok(CellHeadCandidateV1 {
        base_head_digest: expected_base_head_digest,
        request_digest: request.finish(),
        head,
    })
}

#[cfg(test)]
#[path = "cell_head_candidate_tests.rs"]
mod tests;
