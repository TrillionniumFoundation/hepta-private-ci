//! Local composition of 32 declared signed Q32 promises with one monotone step.
//! The probability law is the original physical Q16 law, never its utility tilt.
//! Promises have their own represented domain [-1,1]; this API does not round
//! rational thresholds or certify terminal quality, observability, a feasible
//! suffix policy, Bellman optimality, or any owner authority.

use std::collections::BTreeMap;
use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use crate::AffineYzStepErrorShadowV1;
use crate::MonotoneYzStepReceiptShadowV1;
use crate::MonotoneYzStepRequestShadowV1;
use crate::evaluate_monotone_yz_step_shadow_v1;

const S: i128 = 1_i128 << 16;
const Q: i128 = 1_i128 << 32;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Signed32MonotoneSuccessorShadowV1 {
    /// Must equal the atom_id at this exact position in the original law.
    pub atom_id: Digest32,
    /// Complete declared public successor bytes, not a hidden-atom identifier.
    /// Equality is checked on bytes; their actual observability is external.
    pub public_history_bytes: Vec<u8>,
    pub promise_q32: [FixedQ32; 32],
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Signed32MonotoneStepRequestShadowV1 {
    pub monotone: MonotoneYzStepRequestShadowV1,
    /// Commits the ordered rows, units, thresholds, scope and settlement rule.
    /// A digest is an equality commitment, not proof that these facts are true.
    pub promise_semantics_digest: Digest32,
    pub public_information_digest: Digest32,
    pub parent_promise_q32: [FixedQ32; 32],
    /// One per original atom in the same order, including zero-mass rows.
    /// The sum of these history byte lengths is at most 4096.
    pub successors: Vec<Signed32MonotoneSuccessorShadowV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Signed32MonotoneStepReceiptShadowV1 {
    /// The unmodified original receipt, including all four unknown error bounds.
    pub monotone: MonotoneYzStepReceiptShadowV1,
    /// Exact E[k_child] = numerator / physical_denominator; no Q32 rounding.
    pub physical_expected_numerators: [i128; 32],
    /// Exact E[k_child]-k_parent with that denominator; all are nonnegative.
    pub physical_margin_numerators: [i128; 32],
    pub physical_denominator: u64,
    pub public_successor_count: u16,
    pub profile_digest: Digest32,
    pub input_digest: Digest32,
    pub evidence_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Signed32MonotoneStepErrorShadowV1 {
    Step(AffineYzStepErrorShadowV1),
    Shape,
    MissingIdentity,
    AtomBinding,
    PromiseDomain,
    PublicSuccessorConflict,
    PromiseDecrease { row: u8 },
    Arithmetic,
}

impl fmt::Display for Signed32MonotoneStepErrorShadowV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for Signed32MonotoneStepErrorShadowV1 {}

use Signed32MonotoneStepErrorShadowV1 as E;

/// Read-only verification of this supplied local candidate, not its suffixes.
/// The original monotone validator runs first, retaining all law/fee priorities.
/// This wrapper does not normalize or clone input. A positive physical atom
/// with zero utility tilt still contributes to every promise.
pub fn evaluate_signed32_monotone_step_shadow_v1(
    request: &Signed32MonotoneStepRequestShadowV1,
) -> Result<Signed32MonotoneStepReceiptShadowV1, Signed32MonotoneStepErrorShadowV1> {
    let monotone = evaluate_monotone_yz_step_shadow_v1(&request.monotone).map_err(E::Step)?;
    let atoms = &request.monotone.affine.atoms;
    if request.successors.len() != atoms.len() {
        return Err(E::Shape);
    }
    let mut history_bytes = 0_usize;
    for successor in &request.successors {
        history_bytes = history_bytes
            .checked_add(successor.public_history_bytes.len())
            .ok_or(E::Arithmetic)?;
        if history_bytes > 4096 {
            return Err(E::Shape);
        }
    }
    let identities = [
        request.promise_semantics_digest,
        request.public_information_digest,
    ];
    if identities.iter().copied().any(Digest32::is_zero) {
        return Err(E::MissingIdentity);
    }
    if request
        .parent_promise_q32
        .iter()
        .any(|value| !(-Q..=Q).contains(&i128::from(value.raw())))
    {
        return Err(E::PromiseDomain);
    }
    let profile_digest = Digest32::of_bytes(b"hepta.ndu.signed32-monotone.local.q16-q32.v1\0");
    let mut bytes = b"hepta.ndu.signed32-monotone.request.shadow.v1\0".to_vec();
    bytes.extend_from_slice(profile_digest.as_array());
    bytes.extend_from_slice(monotone.input_digest.as_array());
    for identity in identities {
        bytes.extend_from_slice(identity.as_array());
    }
    for value in &request.parent_promise_q32 {
        bytes.extend_from_slice(&value.raw().to_be_bytes());
    }
    bytes.extend_from_slice(&(request.successors.len() as u32).to_be_bytes());
    let mut seen: BTreeMap<&[u8], usize> = BTreeMap::new();
    let mut expected = [0_i128; 32];
    for (index, (successor, atom)) in request.successors.iter().zip(atoms).enumerate() {
        if successor.atom_id != atom.atom_id {
            return Err(E::AtomBinding);
        }
        if successor
            .promise_q32
            .iter()
            .any(|value| !(-Q..=Q).contains(&i128::from(value.raw())))
        {
            return Err(E::PromiseDomain);
        }
        let history = successor.public_history_bytes.as_slice();
        if let Some(previous) = seen.get(history).copied() {
            if successor.promise_q32 != request.successors[previous].promise_q32
                || atom.continuation != atoms[previous].continuation
            {
                return Err(E::PublicSuccessorConflict);
            }
        } else {
            seen.insert(history, index);
        }
        // Original u32 probabilities were validated in [0,S], with sum S.
        // For |k_raw|<=Q: each partial sum is bounded by S*Q=2^48.
        for (total, value) in expected.iter_mut().zip(&successor.promise_q32) {
            let term = i128::from(atom.probability_q16)
                .checked_mul(i128::from(value.raw()))
                .ok_or(E::Arithmetic)?;
            *total = total.checked_add(term).ok_or(E::Arithmetic)?;
        }
        bytes.extend_from_slice(successor.atom_id.as_array());
        bytes.extend_from_slice(&(history.len() as u32).to_be_bytes());
        bytes.extend_from_slice(history);
        for value in &successor.promise_q32 {
            bytes.extend_from_slice(&value.raw().to_be_bytes());
        }
    }
    let mut margins = [0_i128; 32];
    for (row, (margin, parent)) in margins
        .iter_mut()
        .zip(&request.parent_promise_q32)
        .enumerate()
    {
        let threshold = S
            .checked_mul(i128::from(parent.raw()))
            .ok_or(E::Arithmetic)?;
        *margin = expected[row].checked_sub(threshold).ok_or(E::Arithmetic)?;
        // Both terms are bounded by 2^48, hence |margin|<=2^49.
        if *margin < 0 {
            return Err(E::PromiseDecrease { row: row as u8 });
        }
    }
    let public_successor_count = seen.len() as u16;
    let input_digest = Digest32::of_bytes(&bytes);
    let mut evidence = b"hepta.ndu.signed32-monotone.result.shadow.v1\0".to_vec();
    evidence.extend_from_slice(input_digest.as_array());
    evidence.extend_from_slice(monotone.evidence_digest.as_array());
    for value in expected.iter().chain(&margins) {
        evidence.extend_from_slice(&value.to_be_bytes());
    }
    evidence.extend_from_slice(&public_successor_count.to_be_bytes());
    Ok(Signed32MonotoneStepReceiptShadowV1 {
        monotone,
        physical_expected_numerators: expected,
        physical_margin_numerators: margins,
        physical_denominator: 1_u64 << 48,
        public_successor_count,
        profile_digest,
        input_digest,
        evidence_digest: Digest32::of_bytes(&evidence),
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "signed32_monotone_step_shadow_tests.rs"]
mod tests;
