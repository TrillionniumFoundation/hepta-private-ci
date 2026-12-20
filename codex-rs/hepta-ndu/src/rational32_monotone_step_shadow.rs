//! Local verification of 32 rational signed promises and one monotone step.
//! Each row uses one exact denominator in 1..=2^96; utility remains Q32.
//! Physical Q16 probabilities are never replaced by the utility tilt.
//! No serde/transport or floating conversion is introduced. Terminal truth,
//! observability, suffix feasibility and owner authority remain external.

use std::collections::BTreeMap;
use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::AffineYzStepErrorShadowV1;
use crate::MonotoneYzStepReceiptShadowV1;
use crate::MonotoneYzStepRequestShadowV1;
use crate::evaluate_monotone_yz_step_shadow_v1;

const S: i128 = 1_i128 << 16;
const MAX_D: u128 = 1_u128 << 96;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Rational32MonotoneSuccessorShadowV1 {
    /// Must match the original atom at this position, including zero mass.
    pub atom_id: Digest32,
    /// Complete declared public successor bytes; observability is not inferred.
    pub public_history_bytes: Vec<u8>,
    /// Row r represents numerator / request.row_denominators[r] in [-1,1].
    pub promise_numerators: [i128; 32],
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Rational32MonotoneStepRequestShadowV1 {
    pub monotone: MonotoneYzStepRequestShadowV1,
    /// Binds ordered rows, original rational thresholds, units, scope and
    /// settlement rule. Equality of this digest is not proof of those facts.
    pub promise_semantics_digest: Digest32,
    pub public_information_digest: Digest32,
    /// Shared across parent and every successor; never rounded or normalized.
    pub row_denominators: [u128; 32],
    pub parent_promise_numerators: [i128; 32],
    /// Original atom order, with at most 4096 total successor history bytes.
    pub successors: Vec<Rational32MonotoneSuccessorShadowV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Rational32MonotoneStepReceiptShadowV1 {
    /// Native receipt unchanged, including the four unknown error bounds.
    pub monotone: MonotoneYzStepReceiptShadowV1,
    /// Exact E[k_child], with the corresponding physical_denominators entry.
    pub physical_expected_numerators: [i128; 32],
    /// Exact E[k_child]-k_parent; all entries are nonnegative on success.
    pub physical_margin_numerators: [i128; 32],
    /// Entry r is 65536*D_r, not D_r; expectations need not lie on the D_r grid.
    pub physical_denominators: [u128; 32],
    pub public_successor_count: u16,
    pub profile_digest: Digest32,
    pub input_digest: Digest32,
    pub evidence_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Rational32MonotoneStepErrorShadowV1 {
    Step(AffineYzStepErrorShadowV1),
    Shape,
    MissingIdentity,
    AtomBinding,
    DenominatorDomain { row: u8 },
    PromiseDomain,
    PublicSuccessorConflict,
    PromiseDecrease { row: u8 },
    Arithmetic,
}

impl fmt::Display for Rational32MonotoneStepErrorShadowV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for Rational32MonotoneStepErrorShadowV1 {}

use Rational32MonotoneStepErrorShadowV1 as E;

/// Verify a supplied local composition without mutating or cloning it.
/// The native evaluator runs first, preserving original law/fee error priority.
/// Positive physical mass with zero utility tilt still enters all 32 rows.
/// This does not certify the promised suffixes or convert rational floors to Q32.
pub fn evaluate_rational32_monotone_step_shadow_v1(
    request: &Rational32MonotoneStepRequestShadowV1,
) -> Result<Rational32MonotoneStepReceiptShadowV1, Rational32MonotoneStepErrorShadowV1> {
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
    let mut bounds = [0_i128; 32];
    let mut physical_denominators = [0_u128; 32];
    for (row, (denominator, parent)) in request
        .row_denominators
        .iter()
        .zip(&request.parent_promise_numerators)
        .enumerate()
    {
        if !(1..=MAX_D).contains(denominator) {
            return Err(E::DenominatorDomain { row: row as u8 });
        }
        let bound = i128::try_from(*denominator).map_err(|_| E::Arithmetic)?;
        if !(-bound..=bound).contains(parent) {
            return Err(E::PromiseDomain);
        }
        bounds[row] = bound;
        physical_denominators[row] = denominator
            .checked_mul(1_u128 << 16)
            .ok_or(E::Arithmetic)?;
    }
    let profile_digest = Digest32::of_bytes(b"hepta.ndu.rational32-monotone.q16-den96.v1\0");
    let mut bytes = b"hepta.ndu.rational32-monotone.request.shadow.v1\0".to_vec();
    bytes.extend_from_slice(profile_digest.as_array());
    bytes.extend_from_slice(monotone.input_digest.as_array());
    for identity in identities {
        bytes.extend_from_slice(identity.as_array());
    }
    for denominator in &request.row_denominators {
        bytes.extend_from_slice(&denominator.to_be_bytes());
    }
    for value in &request.parent_promise_numerators {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes.extend_from_slice(&(request.successors.len() as u32).to_be_bytes());
    let mut seen: BTreeMap<&[u8], usize> = BTreeMap::new();
    let mut expected = [0_i128; 32];
    for (index, (successor, atom)) in request.successors.iter().zip(atoms).enumerate() {
        if successor.atom_id != atom.atom_id {
            return Err(E::AtomBinding);
        }
        if successor
            .promise_numerators
            .iter()
            .zip(&bounds)
            .any(|(value, bound)| !(-*bound..=*bound).contains(value))
        {
            return Err(E::PromiseDomain);
        }
        let history = successor.public_history_bytes.as_slice();
        if let Some(previous) = seen.get(history).copied() {
            if successor.promise_numerators != request.successors[previous].promise_numerators
                || atom.continuation != atoms[previous].continuation
            {
                return Err(E::PublicSuccessorConflict);
            }
        } else {
            seen.insert(history, index);
        }
        // Native probabilities are nonnegative and sum to S. Every partial
        // sum has |E_r|<=S*D_r<=2^112, not 128 times that bound.
        for (total, value) in expected.iter_mut().zip(&successor.promise_numerators) {
            let term = i128::from(atom.probability_q16)
                .checked_mul(*value)
                .ok_or(E::Arithmetic)?;
            *total = total.checked_add(term).ok_or(E::Arithmetic)?;
        }
        bytes.extend_from_slice(successor.atom_id.as_array());
        bytes.extend_from_slice(&(history.len() as u32).to_be_bytes());
        bytes.extend_from_slice(history);
        for value in &successor.promise_numerators {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
    }
    let mut margins = [0_i128; 32];
    for (row, (margin, parent)) in margins
        .iter_mut()
        .zip(&request.parent_promise_numerators)
        .enumerate()
    {
        let threshold = S.checked_mul(*parent).ok_or(E::Arithmetic)?;
        *margin = expected[row].checked_sub(threshold).ok_or(E::Arithmetic)?;
        // |E_r-S*b_r|<=2^113. No division, abs(i128::MIN), or Q32 conversion.
        if *margin < 0 {
            return Err(E::PromiseDecrease { row: row as u8 });
        }
    }
    let public_successor_count = seen.len() as u16;
    let input_digest = Digest32::of_bytes(&bytes);
    let mut evidence = b"hepta.ndu.rational32-monotone.result.shadow.v1\0".to_vec();
    evidence.extend_from_slice(input_digest.as_array());
    evidence.extend_from_slice(monotone.evidence_digest.as_array());
    for value in expected.iter().chain(&margins) {
        evidence.extend_from_slice(&value.to_be_bytes());
    }
    for denominator in &physical_denominators {
        evidence.extend_from_slice(&denominator.to_be_bytes());
    }
    evidence.extend_from_slice(&public_successor_count.to_be_bytes());
    Ok(Rational32MonotoneStepReceiptShadowV1 {
        monotone,
        physical_expected_numerators: expected,
        physical_margin_numerators: margins,
        physical_denominators,
        public_successor_count,
        profile_digest,
        input_digest,
        evidence_digest: Digest32::of_bytes(&evidence),
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "rational32_monotone_step_shadow_tests.rs"]
mod tests;
