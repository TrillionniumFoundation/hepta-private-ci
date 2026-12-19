//! Bounded conditional scalar operators; caller-supplied facts, no authority.
//!
//! This is a one-step numerical reference, not a general BSDE solver. All fees
//! settle at the step's right endpoint before aggregation. Unknown fees are not
//! zero. Composing steps additionally requires one law/filtration and consistent
//! profiles, cashflow dates and continuation provenance; hashes do not prove them.

use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;

use crate::InformationContextV1;
use crate::InformationCostErrorV1;
use crate::InformationCostObservationV1;

const SCALE: u64 = 1_u64 << 32;
const MAX_ATOMS: usize = 128;
const MAX_HISTORY_BYTES: usize = 4096;
const MAX_STEP_MICROS: u64 = 1_000_000;
const MAX_MAGNITUDE: f64 = 64.0;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ConditionalNduProfileShadowV1 {
    AdditiveExpected,
    /// Fixed eta across a recursive composition; admitted range [1/256, 16].
    EntropicFixedEta {
        eta: FixedQ32,
    },
    /// Analytic g(t,y,z) = -beta*y, beta in [0,16] per second, no running cash.
    LinearYDiscountedExpected {
        beta: FixedQ32,
    },
}

#[derive(Clone, Debug, PartialEq)]
pub struct ConditionalNduAtomShadowV1 {
    /// Distinct row identity, including zero-probability rows.
    pub atom_id: Digest32,
    pub weight: ProbabilityQ32,
    /// Scalar right-end continuation, before this row's right-end fee.
    pub continuation: f64,
    pub terminal_fee: InformationCostObservationV1,
}

#[derive(Clone, Debug, PartialEq)]
pub struct ConditionalNduRequestShadowV1 {
    pub context: InformationContextV1,
    /// Full visible conditioning bytes, whose hash must equal information_state_digest.
    pub history_bytes: Vec<u8>,
    /// Caller-declared common maximize utility units/normalization, not a registry grant.
    pub scalar_units_digest: Digest32,
    pub conditional_law_digest: Digest32,
    pub accounting_manifest_digest: Digest32,
    /// Equality binding to declared complete fee evidence; authenticity remains external.
    pub complete_fee_evidence_digest: Digest32,
    pub duration_micros: u64,
    pub profile: ConditionalNduProfileShadowV1,
    pub atoms: Vec<ConditionalNduAtomShadowV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct ConditionalNduReceiptShadowV1 {
    pub value: f64,
    pub conditional_mean_net: f64,
    pub profile_digest: Digest32,
    pub input_digest: Digest32,
    pub evidence_digest: Digest32,
    /// This f64 reference has no certified rounding bound.
    pub rounding_error_upper: Option<f64>,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ConditionalNduErrorShadowV1 {
    Shape,
    Context(InformationCostErrorV1),
    MissingIdentity,
    HistoryMismatch,
    Profile,
    DuplicateAtom,
    UnknownFee,
    NumericDomain,
    ProbabilityMass,
    Arithmetic,
}

impl fmt::Display for ConditionalNduErrorShadowV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for ConditionalNduErrorShadowV1 {}

/// Evaluate the declared conditional law, without sampling or policy selection.
/// Pending/Unknown fees, including those in zero-weight rows, reject the result.
/// Measured is the existing caller-reported tag, not independently authenticated
/// metering; this function neither observes a process nor mutates a cost journal.
pub fn evaluate_conditional_ndu_shadow_v1(
    request: &ConditionalNduRequestShadowV1,
) -> Result<ConditionalNduReceiptShadowV1, ConditionalNduErrorShadowV1> {
    use ConditionalNduErrorShadowV1 as E;
    if !(1..=MAX_ATOMS).contains(&request.atoms.len())
        || request.history_bytes.len() > MAX_HISTORY_BYTES
        || !(1..=MAX_STEP_MICROS).contains(&request.duration_micros)
    {
        return Err(E::Shape);
    }
    let context_digest = request.context.digest().map_err(E::Context)?;
    let identities = [
        request.scalar_units_digest,
        request.conditional_law_digest,
        request.accounting_manifest_digest,
        request.complete_fee_evidence_digest,
    ];
    if identities.iter().copied().any(Digest32::is_zero) {
        return Err(E::MissingIdentity);
    }
    if Digest32::of_bytes(&request.history_bytes) != request.context.information_state_digest {
        return Err(E::HistoryMismatch);
    }
    let (tag, parameter) = match request.profile {
        ConditionalNduProfileShadowV1::AdditiveExpected => (0_u8, FixedQ32::ZERO),
        ConditionalNduProfileShadowV1::EntropicFixedEta { eta } => {
            if eta.raw() < (1_i64 << 24) || eta.raw() > (16_i64 << 32) {
                return Err(E::Profile);
            }
            (1, eta)
        }
        ConditionalNduProfileShadowV1::LinearYDiscountedExpected { beta } => {
            if beta.raw() < 0 || beta.raw() > (16_i64 << 32) {
                return Err(E::Profile);
            }
            (2, beta)
        }
    };
    let mut profile_bytes = b"hepta.ndu.conditional-terminal-net.f64.shadow.v1\0".to_vec();
    profile_bytes.push(tag);
    profile_bytes.extend_from_slice(&parameter.raw().to_be_bytes());
    let profile_digest = Digest32::of_bytes(&profile_bytes);
    let mut bytes = b"hepta.ndu.conditional-request.shadow.v1\0".to_vec();
    bytes.extend_from_slice(context_digest.as_array());
    for identity in identities {
        bytes.extend_from_slice(identity.as_array());
    }
    bytes.extend_from_slice(profile_digest.as_array());
    bytes.extend_from_slice(&request.duration_micros.to_be_bytes());
    bytes.extend_from_slice(&(request.history_bytes.len() as u64).to_be_bytes());
    bytes.extend_from_slice(&request.history_bytes);
    bytes.extend_from_slice(&(request.atoms.len() as u64).to_be_bytes());
    let mut seen = BTreeSet::new();
    let mut mass = 0_u64;
    let mut net = Vec::with_capacity(request.atoms.len());
    let mut mean = 0.0;
    let mut minimum = f64::INFINITY;
    for atom in &request.atoms {
        if atom.atom_id.is_zero() {
            return Err(E::MissingIdentity);
        }
        if !seen.insert(atom.atom_id) {
            return Err(E::DuplicateAtom);
        }
        let fee = match atom.terminal_fee {
            InformationCostObservationV1::Measured(fee) => fee,
            InformationCostObservationV1::Pending | InformationCostObservationV1::Unknown => {
                return Err(E::UnknownFee);
            }
        };
        if !atom.continuation.is_finite()
            || atom.continuation.abs() > MAX_MAGNITUDE
            || fee.raw() < 0
            || fee.raw() > (64_i64 << 32)
        {
            return Err(E::NumericDomain);
        }
        mass = mass.checked_add(atom.weight.raw()).ok_or(E::Arithmetic)?;
        let value = atom.continuation - fee.raw() as f64 / SCALE as f64;
        let probability = atom.weight.raw() as f64 / SCALE as f64;
        if atom.weight.raw() != 0 {
            minimum = minimum.min(value);
        }
        mean += probability * value;
        net.push((probability, value));
        bytes.extend_from_slice(atom.atom_id.as_array());
        bytes.extend_from_slice(&atom.weight.raw().to_be_bytes());
        bytes.extend_from_slice(&atom.continuation.to_bits().to_be_bytes());
        bytes.extend_from_slice(&fee.raw().to_be_bytes());
    }
    if mass != SCALE {
        return Err(E::ProbabilityMass);
    }
    let parameter = parameter.raw() as f64 / SCALE as f64;
    let value = match request.profile {
        ConditionalNduProfileShadowV1::AdditiveExpected => mean,
        ConditionalNduProfileShadowV1::EntropicFixedEta { .. } => {
            // Minimum over positive weights avoids selecting an impossible row as
            // the log-sum-exp anchor; at least one positive term is >= 2^-32.
            let partition: f64 = net
                .iter()
                .filter(|(probability, _)| *probability > 0.0)
                .map(|(probability, value)| *probability * (-parameter * (*value - minimum)).exp())
                .sum();
            minimum - partition.ln() / parameter
        }
        ConditionalNduProfileShadowV1::LinearYDiscountedExpected { .. } => {
            let seconds = request.duration_micros as f64 / 1_000_000.0;
            (-parameter * seconds).exp() * mean
        }
    };
    if !value.is_finite() || !mean.is_finite() {
        return Err(E::Arithmetic);
    }
    let input_digest = Digest32::of_bytes(&bytes);
    let mut evidence = b"hepta.ndu.conditional-result.shadow.v1\0".to_vec();
    evidence.extend_from_slice(input_digest.as_array());
    evidence.extend_from_slice(&mean.to_bits().to_be_bytes());
    evidence.extend_from_slice(&value.to_bits().to_be_bytes());
    Ok(ConditionalNduReceiptShadowV1 {
        value,
        conditional_mean_net: mean,
        profile_digest,
        input_digest,
        evidence_digest: Digest32::of_bytes(&evidence),
        rounding_error_upper: None,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "conditional_operator_shadow_tests.rs"]
mod tests;
