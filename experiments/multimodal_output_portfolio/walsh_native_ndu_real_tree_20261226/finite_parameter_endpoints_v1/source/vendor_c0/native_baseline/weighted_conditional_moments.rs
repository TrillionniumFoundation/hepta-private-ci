//! Explicit finite-law population moments, not an iid sample estimate.
//! Raw mass words define w_i/sum(w). Numeric receipts grant no authority.

use crate::AdmittedCovarianceProfileV1;
use crate::ConditionalMomentSampleV1;
use crate::ConditionalMomentsV1;
use crate::CovarianceConventionV1;
use crate::CovarianceError;
use crate::conditional_moments::duration_seconds;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

#[derive(Clone, Debug, PartialEq)]
pub struct FiniteConditionalLawAtomV1 {
    /// Unnormalized nonnegative finite mass. Signed zero means zero.
    pub weight: f64,
    pub sample: ConditionalMomentSampleV1,
}

/// Numeric provenance, not source authentication or statistical effective size.
#[derive(Clone, Debug, PartialEq)]
pub struct FiniteConditionalLawReceiptV1 {
    pub source_digest: Digest32,
    pub law_digest: Digest32,
    pub profile_digest: Digest32,
    pub support_count: usize,
    pub positive_support_count: usize,
    pub maximum_weight: f64,
    pub scaled_total_weight: f64,
    /// Rounded diagnostic probabilities, not substituted original law words.
    pub normalized_weights: Vec<f64>,
    /// Ordinary f64 diagnostic, not an outward probability error bound.
    pub normalization_residual: f64,
    pub moments_digest: Digest32,
    pub receipt_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum FiniteConditionalLawErrorV1 {
    Covariance(CovarianceError),
    InvalidWeight,
    ZeroMass,
    PositiveMassUnderflow,
    Arithmetic,
}
impl From<CovarianceError> for FiniteConditionalLawErrorV1 {
    fn from(error: CovarianceError) -> Self {
        Self::Covariance(error)
    }
}
impl fmt::Display for FiniteConditionalLawErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for FiniteConditionalLawErrorV1 {}

/// Centered population Sigma/B for 2..512 explicitly weighted atoms.
///
/// Every atom (including zero mass) must satisfy the existing bounded sample
/// contract. Degenerate covariance is left for the unchanged full-rank solver
/// to reject. The legacy sample_count denotes supplied support size here, never
/// an iid count. source_digest binds the complete weighted law and caller source.
///
/// Positive mass lost during scaling/normalization rejects. Other operations
/// are ordinary f64: this is not a PSD, calibration or outward-error proof.
/// Upstream must authenticate actual law and pre-boundary conditioning.
pub fn estimate_finite_conditional_law_moments_v1(
    atoms: &[FiniteConditionalLawAtomV1],
    source_digest: Digest32,
    profile: &AdmittedCovarianceProfileV1,
) -> Result<(ConditionalMomentsV1, FiniteConditionalLawReceiptV1), FiniteConditionalLawErrorV1> {
    use FiniteConditionalLawErrorV1 as E;
    if !(2..=512).contains(&atoms.len()) {
        return Err(CovarianceError::SampleCount.into());
    }
    let first = &atoms[0].sample;
    if source_digest.is_zero() || first.conditioning_digest.is_zero() {
        return Err(CovarianceError::MissingDigest.into());
    }
    let dt = duration_seconds(first.duration_micros)?;
    let spec = &profile.specification;
    let (d, u) = (spec.driver_dimension, spec.utility_dimension);
    let mut maximum_weight: f64 = 0.0;
    let mut positive_support_count = 0;
    for atom in atoms {
        if !atom.weight.is_finite() || atom.weight < 0.0 {
            return Err(E::InvalidWeight);
        }
        maximum_weight = maximum_weight.max(atom.weight);
        positive_support_count += usize::from(atom.weight > 0.0);
        let sample = &atom.sample;
        if sample.conditioning_digest != first.conditioning_digest {
            return Err(CovarianceError::ConditioningMismatch.into());
        }
        if sample.duration_micros != first.duration_micros {
            return Err(CovarianceError::Duration.into());
        }
        if sample.increment.len() != d || sample.utility.len() != u {
            return Err(CovarianceError::Dimension.into());
        }
        for value in sample.increment.iter().chain(&sample.utility) {
            if !value.is_finite() {
                return Err(CovarianceError::NonFinite.into());
            }
            if value.abs() > spec.maximum_absolute_sample {
                return Err(CovarianceError::SampleBound.into());
            }
        }
    }
    if positive_support_count == 0 {
        return Err(E::ZeroMass);
    }
    let mut scaled = Vec::with_capacity(atoms.len());
    let mut total = CompensatedSum::default();
    for atom in atoms {
        let weight = atom.weight / maximum_weight;
        if atom.weight > 0.0 && weight == 0.0 {
            return Err(E::PositiveMassUnderflow);
        }
        total.add(weight)?;
        scaled.push(weight);
    }
    let scaled_total_weight = total.finish()?;
    if scaled_total_weight <= 0.0 {
        return Err(E::Arithmetic);
    }
    let mut normalized_weights = Vec::with_capacity(atoms.len());
    let mut normalized_sum = CompensatedSum::default();
    for weight in &scaled {
        let probability = weight / scaled_total_weight;
        if *weight > 0.0 && probability == 0.0 {
            return Err(E::PositiveMassUnderflow);
        }
        normalized_sum.add(probability)?;
        normalized_weights.push(probability);
    }
    let normalization_residual = finite(normalized_sum.finish()? - 1.0)?.abs();
    let anchor = &atoms[atoms
        .iter()
        .position(|atom| atom.weight > 0.0)
        .ok_or(E::ZeroMass)?]
    .sample;
    let mean_increment = centered_mean(
        scaled
            .iter()
            .copied()
            .zip(atoms.iter().map(|atom| atom.sample.increment.as_slice())),
        &anchor.increment,
        scaled_total_weight,
    )?;
    let mean_utility = centered_mean(
        scaled
            .iter()
            .copied()
            .zip(atoms.iter().map(|atom| atom.sample.utility.as_slice())),
        &anchor.utility,
        scaled_total_weight,
    )?;
    let covariance_time = match spec.convention {
        CovarianceConventionV1::Increment => 1.0,
        CovarianceConventionV1::RatePerSecond => dt,
    };
    let mut covariance = vec![vec![0.0; d]; d];
    for i in 0..d {
        for j in 0..=i {
            let mut sum = CompensatedSum::default();
            for (atom, weight) in atoms.iter().zip(&scaled) {
                if *weight == 0.0 {
                    continue;
                }
                let left = finite(atom.sample.increment[i] - mean_increment[i])?;
                let right = finite(atom.sample.increment[j] - mean_increment[j])?;
                sum.add(product(product(left, right)?, *weight)?)?;
            }
            let value = finite(sum.finish()? / scaled_total_weight / covariance_time)?;
            covariance[i][j] = value;
            covariance[j][i] = value;
        }
    }
    let mut cross_moment = vec![vec![0.0; d]; u];
    for (i, row) in cross_moment.iter_mut().enumerate() {
        for (j, value) in row.iter_mut().enumerate() {
            let mut sum = CompensatedSum::default();
            for (atom, weight) in atoms.iter().zip(&scaled) {
                if *weight == 0.0 {
                    continue;
                }
                let left = finite(atom.sample.utility[i] - mean_utility[i])?;
                let right = finite(atom.sample.increment[j] - mean_increment[j])?;
                sum.add(product(product(left, right)?, *weight)?)?;
            }
            *value = finite(sum.finish()? / scaled_total_weight)?;
        }
    }
    let mut law_bytes = b"hepta.ndu.finite-law.mass-words.normalized.v1\0".to_vec();
    for digest in [source_digest, profile.digest, first.conditioning_digest] {
        law_bytes.extend_from_slice(digest.as_array());
    }
    law_bytes.extend_from_slice(&first.duration_micros.to_be_bytes());
    law_bytes.extend_from_slice(&(atoms.len() as u64).to_be_bytes());
    for atom in atoms {
        for value in std::iter::once(&atom.weight)
            .chain(&atom.sample.increment)
            .chain(&atom.sample.utility)
        {
            law_bytes.extend_from_slice(&value.to_bits().to_be_bytes());
        }
    }
    let law_digest = Digest32::of_bytes(&law_bytes);
    let moments = ConditionalMomentsV1 {
        profile_digest: profile.digest,
        conditioning_digest: first.conditioning_digest,
        source_digest: law_digest,
        duration_micros: first.duration_micros,
        sample_count: atoms.len(),
        mean_increment,
        mean_utility,
        covariance,
        cross_moment,
    };
    let mut moment_bytes = b"hepta.ndu.finite-law.moments.v1\0".to_vec();
    moment_bytes.extend_from_slice(law_digest.as_array());
    for value in moments
        .mean_increment
        .iter()
        .chain(&moments.mean_utility)
        .chain(moments.covariance.iter().flatten())
        .chain(moments.cross_moment.iter().flatten())
    {
        moment_bytes.extend_from_slice(&value.to_bits().to_be_bytes());
    }
    let moments_digest = Digest32::of_bytes(&moment_bytes);
    let mut receipt_bytes = b"hepta.ndu.finite-law.receipt.v1\0".to_vec();
    receipt_bytes.extend_from_slice(law_digest.as_array());
    receipt_bytes.extend_from_slice(moments_digest.as_array());
    receipt_bytes.extend_from_slice(&(positive_support_count as u64).to_be_bytes());
    for value in [maximum_weight, scaled_total_weight, normalization_residual]
        .iter()
        .chain(&normalized_weights)
    {
        receipt_bytes.extend_from_slice(&value.to_bits().to_be_bytes());
    }
    Ok((
        moments,
        FiniteConditionalLawReceiptV1 {
            source_digest,
            law_digest,
            profile_digest: profile.digest,
            support_count: atoms.len(),
            positive_support_count,
            maximum_weight,
            scaled_total_weight,
            normalized_weights,
            normalization_residual,
            moments_digest,
            receipt_digest: Digest32::of_bytes(&receipt_bytes),
            authority: AuthorityPosture::DENY_ALL,
        },
    ))
}

fn centered_mean<'a>(
    values: impl Iterator<Item = (f64, &'a [f64])>,
    anchor: &[f64],
    total: f64,
) -> Result<Vec<f64>, FiniteConditionalLawErrorV1> {
    let mut sums = vec![CompensatedSum::default(); anchor.len()];
    for (weight, row) in values {
        if weight == 0.0 {
            continue;
        }
        for (i, value) in row.iter().enumerate() {
            sums[i].add(product(weight, finite(*value - anchor[i])?)?)?;
        }
    }
    sums.into_iter()
        .zip(anchor)
        .map(|(sum, origin)| finite(*origin + sum.finish()? / total))
        .collect()
}

#[derive(Clone, Copy, Default)]
struct CompensatedSum {
    sum: f64,
    correction: f64,
}
impl CompensatedSum {
    fn add(&mut self, value: f64) -> Result<(), FiniteConditionalLawErrorV1> {
        let next = finite(self.sum + value)?;
        let correction = if self.sum.abs() >= value.abs() {
            (self.sum - next) + value
        } else {
            (value - next) + self.sum
        };
        self.correction = finite(self.correction + correction)?;
        self.sum = next;
        Ok(())
    }
    fn finish(self) -> Result<f64, FiniteConditionalLawErrorV1> {
        finite(self.sum + self.correction)
    }
}
fn finite(value: f64) -> Result<f64, FiniteConditionalLawErrorV1> {
    if value.is_finite() {
        Ok(value)
    } else {
        Err(FiniteConditionalLawErrorV1::Arithmetic)
    }
}
fn product(left: f64, right: f64) -> Result<f64, FiniteConditionalLawErrorV1> {
    finite(left * right)
}

#[cfg(test)]
#[path = "weighted_conditional_moments_tests.rs"]
mod tests;
