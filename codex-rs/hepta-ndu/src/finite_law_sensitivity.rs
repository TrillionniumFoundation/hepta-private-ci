//! Local analytic JVP/VJP of an explicitly weighted finite population law.
//! This is an f64 numerical shadow, not AD of rounding or production authority.

use crate::AdmittedCovarianceProfileV1;
use crate::ConditionalMomentsV1;
use crate::CovarianceConventionV1;
use crate::CovarianceError;
use crate::FiniteConditionalLawAtomV1;
use crate::FiniteConditionalLawErrorV1;
use crate::FiniteConditionalLawReceiptV1;
use crate::ZEstimateV1;
use crate::conditional_moments::duration_seconds;
use crate::covariance::BackwardRegressionFactorV1;
use crate::covariance::solve_backward_regression_with_factor;
use crate::estimate_finite_conditional_law_moments_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

const MAX_SENSITIVITY_BOUND: f64 = 1e12;

type CenteredSamples = (Vec<Vec<f64>>, Vec<Vec<f64>>);

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct FiniteLawSensitivityBoundsV1 {
    /// Independent units: raw-weight/increment/utility/time directions and seeds.
    pub maximum_absolute_direction: f64,
    /// All returned tangent/cotangent components and intermediate linear solves.
    pub maximum_absolute_output: f64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct FiniteLawAtomDirectionV1 {
    pub raw_weight: f64,
    pub increment: Vec<f64>,
    pub utility: Vec<f64>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct FiniteLawMomentDirectionV1 {
    pub mean_increment: Vec<f64>,
    pub mean_utility: Vec<f64>,
    /// Same storage convention as the primal: C or C/h.
    pub covariance: Vec<Vec<f64>>,
    /// Always the increment cross moment B.
    pub cross_moment: Vec<Vec<f64>>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct FiniteLawCotangentV1 {
    pub mean_increment: Vec<f64>,
    pub mean_utility: Vec<f64>,
    /// Cotangent of the stored covariance C or C/h.
    pub covariance: Vec<Vec<f64>>,
    /// Cotangent of the increment cross moment B.
    pub cross_moment: Vec<Vec<f64>>,
    /// Cotangent of original-increment Z.
    pub z: Vec<Vec<f64>>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct FiniteLawJvpV1 {
    pub moments: FiniteLawMomentDirectionV1,
    pub z: Vec<Vec<f64>>,
    pub duration_seconds_direction: f64,
    pub maximum_relative_linear_residual: f64,
    pub primal_law_digest: Digest32,
    pub primal_estimate_digest: Digest32,
    pub direction_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, PartialEq)]
pub struct FiniteLawVjpV1 {
    pub atoms: Vec<FiniteLawAtomDirectionV1>,
    /// Explicit storage-time cotangent only. Physical x/y/p(h) chain is upstream.
    pub duration_seconds: f64,
    pub maximum_relative_linear_residual: f64,
    pub primal_law_digest: Digest32,
    pub primal_estimate_digest: Digest32,
    pub seed_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum FiniteLawSensitivityErrorV1 {
    Law(FiniteConditionalLawErrorV1),
    Covariance(CovarianceError),
    InvalidBounds,
    Dimension,
    NonFinite,
    DirectionBound,
    OutputBound,
    SupportChange,
    ScaledDirectionUnderflow,
    Arithmetic,
}
impl From<FiniteConditionalLawErrorV1> for FiniteLawSensitivityErrorV1 {
    fn from(error: FiniteConditionalLawErrorV1) -> Self {
        Self::Law(error)
    }
}
impl From<CovarianceError> for FiniteLawSensitivityErrorV1 {
    fn from(error: CovarianceError) -> Self {
        Self::Covariance(error)
    }
}
impl fmt::Display for FiniteLawSensitivityErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for FiniteLawSensitivityErrorV1 {}

/// Immutable, crate-constructed snapshot. No caller-supplied moment/factor pair.
/// Matching numeric digests do not authenticate a learned conditional law.
#[derive(Clone, Debug)]
pub struct FiniteLawLinearizationV1 {
    atoms: Vec<FiniteConditionalLawAtomV1>,
    moments: ConditionalMomentsV1,
    law_receipt: FiniteConditionalLawReceiptV1,
    estimate: ZEstimateV1,
    factor: BackwardRegressionFactorV1,
    convention: CovarianceConventionV1,
    duration_seconds: f64,
    bounds: FiniteLawSensitivityBoundsV1,
}

/// Build the existing weighted primal and its original full-rank solve exactly
/// once. The same factor is retained for subsequent JVPs/VJPs. Nothing is
/// registered with RunStart, artifact selection, scheduling or a consumer.
pub fn linearize_finite_conditional_law_v1(
    atoms: &[FiniteConditionalLawAtomV1],
    source_digest: Digest32,
    profile: &AdmittedCovarianceProfileV1,
    bounds: FiniteLawSensitivityBoundsV1,
) -> Result<FiniteLawLinearizationV1, FiniteLawSensitivityErrorV1> {
    for value in [
        bounds.maximum_absolute_direction,
        bounds.maximum_absolute_output,
    ] {
        if !value.is_finite() || value <= 0.0 || value > MAX_SENSITIVITY_BOUND {
            return Err(FiniteLawSensitivityErrorV1::InvalidBounds);
        }
    }
    let (moments, law_receipt) =
        estimate_finite_conditional_law_moments_v1(atoms, source_digest, profile)?;
    let (estimate, factor) = solve_backward_regression_with_factor(&moments, profile)?;
    let duration_seconds = duration_seconds(moments.duration_micros)?;
    Ok(FiniteLawLinearizationV1 {
        atoms: atoms.to_vec(),
        moments,
        law_receipt,
        estimate,
        factor,
        convention: profile.specification.convention,
        duration_seconds,
        bounds,
    })
}

impl FiniteLawLinearizationV1 {
    #[must_use]
    pub fn moments(&self) -> &ConditionalMomentsV1 {
        &self.moments
    }

    #[must_use]
    pub fn law_receipt(&self) -> &FiniteConditionalLawReceiptV1 {
        &self.law_receipt
    }

    #[must_use]
    pub fn estimate(&self) -> &ZEstimateV1 {
        &self.estimate
    }

    #[must_use]
    pub fn zero_cotangent(&self) -> FiniteLawCotangentV1 {
        let (d, u) = self.dimensions();
        FiniteLawCotangentV1 {
            mean_increment: vec![0.0; d],
            mean_utility: vec![0.0; u],
            covariance: vec![vec![0.0; d]; d],
            cross_moment: vec![vec![0.0; d]; u],
            z: vec![vec![0.0; d]; u],
        }
    }

    /// Real analytic tangent evaluated with ordinary f64 arithmetic.
    ///
    /// The input is a fixed-support tangent. A zero primal mass requires a zero
    /// raw-weight direction; one-sided support changes are not this V1 contract.
    /// The separate real-time direction is not a derivative of integer micros.
    pub fn jvp(
        &self,
        directions: &[FiniteLawAtomDirectionV1],
        duration_seconds_direction: f64,
    ) -> Result<FiniteLawJvpV1, FiniteLawSensitivityErrorV1> {
        let (d, u) = self.dimensions();
        if directions.len() != self.atoms.len() {
            return Err(FiniteLawSensitivityErrorV1::Dimension);
        }
        self.input(duration_seconds_direction)?;
        let mut scaled_directions = Vec::with_capacity(directions.len());
        let mut scaled_total_direction = Sum::default();
        for (atom, direction) in self.atoms.iter().zip(directions) {
            if direction.increment.len() != d || direction.utility.len() != u {
                return Err(FiniteLawSensitivityErrorV1::Dimension);
            }
            self.input(direction.raw_weight)?;
            for value in direction.increment.iter().chain(&direction.utility) {
                self.input(*value)?;
            }
            if atom.weight == 0.0 && direction.raw_weight != 0.0 {
                return Err(FiniteLawSensitivityErrorV1::SupportChange);
            }
            let scaled = finite(direction.raw_weight / self.law_receipt.maximum_weight)?;
            if direction.raw_weight != 0.0 && scaled == 0.0 {
                return Err(FiniteLawSensitivityErrorV1::ScaledDirectionUnderflow);
            }
            scaled_total_direction.add(scaled)?;
            scaled_directions.push(scaled);
        }
        let total_direction = scaled_total_direction.finish()?;
        // The maximum weight is a fixed numeric scale at this primal point.
        // Differentiate raw p_i = w_i / W. If the scale itself were varied,
        // its derivative cancels from this quotient; do not add a max-branch term.
        let p = &self.law_receipt.normalized_weights;
        let mut dp = Vec::with_capacity(p.len());
        for (probability, scaled) in p.iter().zip(&scaled_directions) {
            dp.push(finite(
                finite(*scaled - product(*probability, total_direction)?)?
                    / self.law_receipt.scaled_total_weight,
            )?);
        }
        let (a, b) = self.centered()?;
        let mut dmu = vec![0.0; d];
        let mut dnu = vec![0.0; u];
        for (j, value) in dmu.iter_mut().enumerate() {
            let mut sum = Sum::default();
            for i in 0..p.len() {
                sum.add(product(dp[i], a[i][j])?)?;
                sum.add(product(p[i], directions[i].increment[j])?)?;
            }
            *value = self.output(sum.finish()?)?;
        }
        for (j, value) in dnu.iter_mut().enumerate() {
            let mut sum = Sum::default();
            for i in 0..p.len() {
                sum.add(product(dp[i], b[i][j])?)?;
                sum.add(product(p[i], directions[i].utility[j])?)?;
            }
            *value = self.output(sum.finish()?)?;
        }
        let mut dc = vec![vec![0.0; d]; d];
        for j in 0..d {
            for k in 0..=j {
                let mut sum = Sum::default();
                for i in 0..p.len() {
                    sum.add(product(dp[i], product(a[i][j], a[i][k])?)?)?;
                    let changing_x = finite(
                        product(directions[i].increment[j], a[i][k])?
                            + product(a[i][j], directions[i].increment[k])?,
                    )?;
                    sum.add(product(p[i], changing_x)?)?;
                }
                let value = self.output(sum.finish()?)?;
                dc[j][k] = value;
                dc[k][j] = value;
            }
        }
        let mut db = vec![vec![0.0; d]; u];
        for (j, row) in db.iter_mut().enumerate() {
            for (k, value) in row.iter_mut().enumerate() {
                let mut sum = Sum::default();
                for i in 0..p.len() {
                    sum.add(product(dp[i], product(b[i][j], a[i][k])?)?)?;
                    let changing_xy = finite(
                        product(directions[i].utility[j], a[i][k])?
                            + product(b[i][j], directions[i].increment[k])?,
                    )?;
                    sum.add(product(p[i], changing_xy)?)?;
                }
                *value = self.output(sum.finish()?)?;
            }
        }
        let mut rhs = db.clone();
        for j in 0..u {
            for k in 0..d {
                let mut sum = Sum::default();
                for (l, row) in dc.iter().enumerate() {
                    sum.add(product(self.estimate.z[j][l], row[k])?)?;
                }
                rhs[j][k] = finite(db[j][k] - sum.finish()?)?;
            }
        }
        let (z, maximum_relative_linear_residual) = self
            .factor
            .solve_increment_rows(&rhs, self.bounds.maximum_absolute_output)?;
        let mut stored_covariance_direction = dc;
        if self.convention == CovarianceConventionV1::RatePerSecond {
            for (j, row) in stored_covariance_direction.iter_mut().enumerate() {
                for (k, value) in row.iter_mut().enumerate() {
                    *value = self.output(finite(
                        *value / self.duration_seconds
                            - product(self.moments.covariance[j][k], duration_seconds_direction)?
                                / self.duration_seconds,
                    )?)?;
                }
            }
        }
        let mut words = Vec::new();
        words.push(duration_seconds_direction);
        for direction in directions {
            words.push(direction.raw_weight);
            words.extend_from_slice(&direction.increment);
            words.extend_from_slice(&direction.utility);
        }
        Ok(FiniteLawJvpV1 {
            moments: FiniteLawMomentDirectionV1 {
                mean_increment: dmu,
                mean_utility: dnu,
                covariance: stored_covariance_direction,
                cross_moment: db,
            },
            z,
            duration_seconds_direction,
            maximum_relative_linear_residual,
            primal_law_digest: self.law_receipt.law_digest,
            primal_estimate_digest: self.estimate.evidence_digest,
            direction_digest: self.evidence(b"hepta.ndu.finite-law.jvp.v1\0", &words),
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    /// Cotangents of mean_x, mean_y, stored covariance, increment B, and Z.
    /// Seeds are held fixed by this local VJP; other C0/state paths are added
    /// once by the existing outer reverse graph. This is not a Hessian API.
    pub fn vjp(
        &self,
        seed: &FiniteLawCotangentV1,
    ) -> Result<FiniteLawVjpV1, FiniteLawSensitivityErrorV1> {
        let (d, u) = self.dimensions();
        if seed.mean_increment.len() != d
            || seed.mean_utility.len() != u
            || seed.covariance.len() != d
            || seed.cross_moment.len() != u
            || seed.z.len() != u
            || seed
                .covariance
                .iter()
                .chain(&seed.cross_moment)
                .chain(&seed.z)
                .any(|row| row.len() != d)
        {
            return Err(FiniteLawSensitivityErrorV1::Dimension);
        }
        let words: Vec<f64> = seed
            .mean_increment
            .iter()
            .chain(&seed.mean_utility)
            .chain(seed.covariance.iter().flatten())
            .chain(seed.cross_moment.iter().flatten())
            .chain(seed.z.iter().flatten())
            .copied()
            .collect();
        for value in &words {
            self.input(*value)?;
        }
        let (k, maximum_relative_linear_residual) = self
            .factor
            .solve_increment_rows(&seed.z, self.bounds.maximum_absolute_output)?;
        let time = match self.convention {
            CovarianceConventionV1::Increment => 1.0,
            CovarianceConventionV1::RatePerSecond => self.duration_seconds,
        };
        let mut unsym_a = vec![vec![0.0; d]; d];
        for (i, row) in unsym_a.iter_mut().enumerate() {
            for (j, value) in row.iter_mut().enumerate() {
                let mut sum = Sum::default();
                for (l, solution) in k.iter().enumerate() {
                    sum.add(product(self.estimate.z[l][i], solution[j])?)?;
                }
                *value = finite(seed.covariance[i][j] / time - sum.finish()?)?;
            }
        }
        let mut a_bar = vec![vec![0.0; d]; d];
        for i in 0..d {
            for j in 0..=i {
                let value = finite(finite(unsym_a[i][j] + unsym_a[j][i])? / 2.0)?;
                a_bar[i][j] = value;
                a_bar[j][i] = value;
            }
        }
        let mut b_bar = seed.cross_moment.clone();
        for i in 0..u {
            for j in 0..d {
                b_bar[i][j] = finite(b_bar[i][j] + k[i][j])?;
            }
        }
        let (a, b) = self.centered()?;
        let p = &self.law_receipt.normalized_weights;
        let mut bar_p = Vec::with_capacity(p.len());
        let mut result_atoms = Vec::with_capacity(p.len());
        for i in 0..p.len() {
            let mut aa = vec![0.0; d];
            let mut da = vec![0.0; u];
            let mut dtb = vec![0.0; d];
            for j in 0..d {
                let mut s = Sum::default();
                for l in 0..d {
                    s.add(product(a_bar[j][l], a[i][l])?)?;
                }
                aa[j] = s.finish()?;
                let mut s = Sum::default();
                for l in 0..u {
                    s.add(product(b_bar[l][j], b[i][l])?)?;
                }
                dtb[j] = s.finish()?;
            }
            for j in 0..u {
                let mut s = Sum::default();
                for l in 0..d {
                    s.add(product(b_bar[j][l], a[i][l])?)?;
                }
                da[j] = s.finish()?;
            }
            let mut bp = Sum::default();
            for j in 0..d {
                bp.add(product(a[i][j], aa[j])?)?;
                bp.add(product(seed.mean_increment[j], a[i][j])?)?;
            }
            for j in 0..u {
                bp.add(product(b[i][j], da[j])?)?;
                bp.add(product(seed.mean_utility[j], b[i][j])?)?;
            }
            bar_p.push(bp.finish()?);
            let mut increment = Vec::with_capacity(d);
            for j in 0..d {
                increment.push(self.output(product(
                    p[i],
                    finite(finite(product(2.0, aa[j])? + dtb[j])? + seed.mean_increment[j])?,
                )?)?);
            }
            let mut utility = Vec::with_capacity(u);
            for (j, &delta) in da.iter().enumerate() {
                utility.push(self.output(product(p[i], finite(delta + seed.mean_utility[j])?)?)?);
            }
            result_atoms.push(FiniteLawAtomDirectionV1 {
                raw_weight: 0.0,
                increment,
                utility,
            });
        }
        let mut mean_bp = Sum::default();
        for (pi, value) in p.iter().zip(&bar_p) {
            mean_bp.add(product(*pi, *value)?)?;
        }
        let mean_bp = mean_bp.finish()?;
        for (atom, value) in result_atoms.iter_mut().zip(&bar_p) {
            let numerator = finite(*value - mean_bp)?;
            atom.raw_weight = self.output(finite(
                numerator / self.law_receipt.scaled_total_weight / self.law_receipt.maximum_weight,
            )?)?;
            if numerator != 0.0 && atom.raw_weight == 0.0 {
                return Err(FiniteLawSensitivityErrorV1::ScaledDirectionUnderflow);
            }
        }
        let mut duration_bar = Sum::default();
        if self.convention == CovarianceConventionV1::RatePerSecond {
            for i in 0..d {
                for j in 0..d {
                    duration_bar.add(finite(
                        -product(seed.covariance[i][j], self.moments.covariance[i][j])?
                            / self.duration_seconds,
                    )?)?;
                }
            }
        }
        Ok(FiniteLawVjpV1 {
            atoms: result_atoms,
            duration_seconds: self.output(duration_bar.finish()?)?,
            maximum_relative_linear_residual,
            primal_law_digest: self.law_receipt.law_digest,
            primal_estimate_digest: self.estimate.evidence_digest,
            seed_digest: self.evidence(b"hepta.ndu.finite-law.vjp.v1\0", &words),
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    fn dimensions(&self) -> (usize, usize) {
        (
            self.moments.mean_increment.len(),
            self.moments.mean_utility.len(),
        )
    }

    fn centered(&self) -> Result<CenteredSamples, FiniteLawSensitivityErrorV1> {
        let mut a = Vec::with_capacity(self.atoms.len());
        let mut b = Vec::with_capacity(self.atoms.len());
        for atom in &self.atoms {
            a.push(
                atom.sample
                    .increment
                    .iter()
                    .zip(&self.moments.mean_increment)
                    .map(|(v, mean)| finite(*v - mean))
                    .collect::<Result<Vec<_>, _>>()?,
            );
            b.push(
                atom.sample
                    .utility
                    .iter()
                    .zip(&self.moments.mean_utility)
                    .map(|(v, mean)| finite(*v - mean))
                    .collect::<Result<Vec<_>, _>>()?,
            );
        }
        Ok((a, b))
    }

    fn input(&self, value: f64) -> Result<(), FiniteLawSensitivityErrorV1> {
        if !value.is_finite() {
            return Err(FiniteLawSensitivityErrorV1::NonFinite);
        }
        if value.abs() > self.bounds.maximum_absolute_direction {
            return Err(FiniteLawSensitivityErrorV1::DirectionBound);
        }
        Ok(())
    }

    fn output(&self, value: f64) -> Result<f64, FiniteLawSensitivityErrorV1> {
        let value = finite(value)?;
        if value.abs() > self.bounds.maximum_absolute_output {
            return Err(FiniteLawSensitivityErrorV1::OutputBound);
        }
        Ok(value)
    }

    fn evidence(&self, label: &[u8], words: &[f64]) -> Digest32 {
        let mut bytes = label.to_vec();
        bytes.extend_from_slice(self.law_receipt.law_digest.as_array());
        bytes.extend_from_slice(self.estimate.evidence_digest.as_array());
        for value in [
            self.bounds.maximum_absolute_direction,
            self.bounds.maximum_absolute_output,
        ]
        .iter()
        .chain(words)
        {
            bytes.extend_from_slice(&value.to_bits().to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

#[derive(Clone, Copy, Default)]
struct Sum {
    sum: f64,
    correction: f64,
}
impl Sum {
    fn add(&mut self, value: f64) -> Result<(), FiniteLawSensitivityErrorV1> {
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

    fn finish(self) -> Result<f64, FiniteLawSensitivityErrorV1> {
        finite(self.sum + self.correction)
    }
}

fn finite(value: f64) -> Result<f64, FiniteLawSensitivityErrorV1> {
    if value.is_finite() {
        Ok(value)
    } else {
        Err(FiniteLawSensitivityErrorV1::Arithmetic)
    }
}
fn product(left: f64, right: f64) -> Result<f64, FiniteLawSensitivityErrorV1> {
    finite(left * right)
}

#[cfg(test)]
#[path = "finite_law_sensitivity_tests.rs"]
mod tests;
