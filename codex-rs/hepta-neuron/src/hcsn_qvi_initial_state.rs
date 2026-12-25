//! Input-conditioned initial laws for the existing HCSNQ001 research kernel.
//! Uses the actual boundary/active/FIFO-age/escape state and unchanged QVI
//! transport/reset operators. Grants no selection, dispatch or publication.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::hcsn_qvi as qvi;

pub const HCSN_QVI_INITIAL_FEATURES_V1: usize = 5;
pub const HCSN_QVI_INITIAL_MASSES_V1: usize = qvi::ACTIVE + qvi::AGE + 1;
const AFFINE_WIDTH: usize = HCSN_QVI_INITIAL_FEATURES_V1 + 1;
const BOUNDARY_PARAMETERS: usize = qvi::CELLS * AFFINE_WIDTH;
pub const HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1: usize =
    BOUNDARY_PARAMETERS + qvi::CELLS * HCSN_QVI_INITIAL_MASSES_V1 * AFFINE_WIDTH;
pub const HCSN_QVI_INITIAL_STATE_PROFILE_V1: &str =
    "hepta.hcsn.qvi.initial-state.v1.f64.5-features.8-cells.2400-affine-parameters";

/// ResetDeposit starts at reset in the encoded boundary frame. FullSimplex is
/// a legal population law, not a claim of reachability from a reset cold start.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviInitialLawV1 {
    ResetDeposit,
    FullSimplex,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviInitialStateErrorV1 {
    NonfiniteParameter,
    InvalidFeatures,
    EmptySourceDigest,
    EncoderDrift,
    ModelDrift,
    InvalidCotangent,
    NumericalFailure,
    Qvi(qvi::Error),
}

impl std::fmt::Display for HcsnQviInitialStateErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "HCSNQ001 initial-state encoder rejected: {self:?}")
    }
}
impl std::error::Error for HcsnQviInitialStateErrorV1 {}
impl From<qvi::Error> for HcsnQviInitialStateErrorV1 {
    fn from(error: qvi::Error) -> Self {
        Self::Qvi(error)
    }
}

/// The caller owns feature extraction and source provenance. Exact feature
/// words are additionally hashed by this encoder.
#[derive(Clone, Debug)]
pub struct HcsnQviInitialInputV1 {
    pub source_digest: Digest32,
    pub features: [f64; HCSN_QVI_INITIAL_FEATURES_V1],
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnQviInitialIdentityV1 {
    pub model_digest: Digest32,
    pub encoder_digest: Digest32,
    pub source_digest: Digest32,
    pub features_digest: Digest32,
    pub state_digest: Digest32,
    pub law: HcsnQviInitialLawV1,
    pub authority: AuthorityPosture,
}

/// Immutable state and linearization point; no mutable state getter.
#[derive(Clone, Debug)]
pub struct HcsnQviEncodedInitialStateV1 {
    state: qvi::State,
    identity: HcsnQviInitialIdentityV1,
    features: [f64; HCSN_QVI_INITIAL_FEATURES_V1],
    boundary_slopes: [f64; qvi::CELLS],
}

impl HcsnQviEncodedInitialStateV1 {
    pub fn state(&self) -> &qvi::State {
        &self.state
    }

    pub fn identity(&self) -> &HcsnQviInitialIdentityV1 {
        &self.identity
    }
}

/// Euclidean derivatives of the independent initial state, before applying
/// the old fixed-initial-deposit chain rule. Not a probability distribution.
#[derive(Clone, Debug, PartialEq)]
pub struct HcsnQviStateCotangentV1 {
    pub boundary: [f64; qvi::CELLS],
    pub active: [[f64; qvi::ACTIVE]; qvi::CELLS],
    pub age: [[f64; qvi::AGE]; qvi::CELLS],
    pub escape: [f64; qvi::CELLS],
}

impl HcsnQviStateCotangentV1 {
    pub fn zero() -> Self {
        Self {
            boundary: [0.0; qvi::CELLS],
            active: [[0.0; qvi::ACTIVE]; qvi::CELLS],
            age: [[0.0; qvi::AGE]; qvi::CELLS],
            escape: [0.0; qvi::CELLS],
        }
    }
}

#[derive(Clone, Debug)]
pub struct HcsnQviInitialPullbackV1 {
    pub identity: HcsnQviInitialIdentityV1,
    pub encoder_parameters: [f64; HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1],
    pub input_features: [f64; HCSN_QVI_INITIAL_FEATURES_V1],
    /// Initial contribution only. Add direct dynamics/readout gradients once.
    /// Only entries 68..76 can be nonzero here.
    pub model_parameters: [f64; qvi::PARAMETERS],
}

/// Eight boundary affine rows followed by 8-by-49 mass affine rows. Each row
/// has five weights then one bias. Mass order: active[40], age[8], escape.
/// ResetDeposit ignores the mass rows; zero parameters give exact identity.
#[derive(Clone, Debug)]
pub struct HcsnQviInitialStateEncoderV1 {
    values: [f64; HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1],
    law: HcsnQviInitialLawV1,
    digest: Digest32,
}

impl HcsnQviInitialStateEncoderV1 {
    pub fn from_parameters(
        law: HcsnQviInitialLawV1,
        values: [f64; HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1],
    ) -> Result<Self, HcsnQviInitialStateErrorV1> {
        if values.iter().any(|value| !value.is_finite()) {
            return Err(HcsnQviInitialStateErrorV1::NonfiniteParameter);
        }
        let mut bytes = HCSN_QVI_INITIAL_STATE_PROFILE_V1.as_bytes().to_vec();
        bytes.push(match law {
            HcsnQviInitialLawV1::ResetDeposit => 0,
            HcsnQviInitialLawV1::FullSimplex => 1,
        });
        for value in values {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        Ok(Self {
            values,
            law,
            digest: Digest32::of_bytes(&bytes),
        })
    }

    pub fn parameters(&self) -> &[f64; HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1] {
        &self.values
    }

    pub fn encode(
        &self,
        model: &qvi::Model,
        input: &HcsnQviInitialInputV1,
    ) -> Result<HcsnQviEncodedInitialStateV1, HcsnQviInitialStateErrorV1> {
        if input.source_digest.is_zero() {
            return Err(HcsnQviInitialStateErrorV1::EmptySourceDigest);
        }
        if input.features.iter().any(|value| !value.is_finite()) {
            return Err(HcsnQviInitialStateErrorV1::InvalidFeatures);
        }
        let affine = |row: usize| {
            let start = row * AFFINE_WIDTH;
            self.values[start + HCSN_QVI_INITIAL_FEATURES_V1]
                + input
                    .features
                    .iter()
                    .enumerate()
                    .map(|(j, x)| self.values[start + j] * x)
                    .sum::<f64>()
        };
        let mut state = qvi::State {
            boundary: [0.0; qvi::CELLS],
            active: [[0.0; qvi::ACTIVE]; qvi::CELLS],
            age: [[0.0; qvi::AGE]; qvi::CELLS],
            escape: [0.0; qvi::CELLS],
        };
        let mut boundary_slopes = [0.0; qvi::CELLS];
        for cell in 0..qvi::CELLS {
            let logit = model.parameters()[68 + cell] + affine(cell);
            if !logit.is_finite() {
                return Err(HcsnQviInitialStateErrorV1::NumericalFailure);
            }
            let e = (-logit.abs()).exp();
            let probability = if logit >= 0.0 {
                1.0 / (1.0 + e)
            } else {
                e / (1.0 + e)
            };
            state.boundary[cell] = qvi::LOW + qvi::SPAN * probability;
            boundary_slopes[cell] = qvi::SPAN * e / (1.0 + e).powi(2);
            match self.law {
                HcsnQviInitialLawV1::ResetDeposit => {
                    state.active[cell] = qvi::deposit(state.boundary[cell])?;
                }
                HcsnQviInitialLawV1::FullSimplex => {
                    let logits: [f64; HCSN_QVI_INITIAL_MASSES_V1] = std::array::from_fn(|j| {
                        affine(qvi::CELLS + cell * HCSN_QVI_INITIAL_MASSES_V1 + j)
                    });
                    if logits.iter().any(|value| !value.is_finite()) {
                        return Err(HcsnQviInitialStateErrorV1::NumericalFailure);
                    }
                    let maximum = logits.iter().copied().fold(f64::NEG_INFINITY, f64::max);
                    let mass = logits.map(|value| (value - maximum).exp());
                    let total = mass.iter().sum::<f64>();
                    state.active[cell].copy_from_slice(&mass[..qvi::ACTIVE]);
                    state.age[cell].copy_from_slice(&mass[qvi::ACTIVE..qvi::ACTIVE + qvi::AGE]);
                    state.escape[cell] = mass[HCSN_QVI_INITIAL_MASSES_V1 - 1] / total;
                    for value in state.active[cell]
                        .iter_mut()
                        .chain(state.age[cell].iter_mut())
                    {
                        *value /= total;
                    }
                }
            }
        }
        state.validate()?;
        let mut feature_bytes = b"hepta.hcsn.qvi.initial-features.v1".to_vec();
        for value in input.features {
            feature_bytes.extend_from_slice(&value.to_le_bytes());
        }
        let mut state_bytes = b"hepta.hcsn.qvi.initial-state-words.v1".to_vec();
        for value in state
            .boundary
            .iter()
            .chain(state.active.iter().flatten())
            .chain(state.age.iter().flatten())
            .chain(state.escape.iter())
        {
            state_bytes.extend_from_slice(&value.to_le_bytes());
        }
        Ok(HcsnQviEncodedInitialStateV1 {
            identity: HcsnQviInitialIdentityV1 {
                model_digest: Digest32::of_bytes(&model.encode()),
                encoder_digest: self.digest,
                source_digest: input.source_digest,
                features_digest: Digest32::of_bytes(&feature_bytes),
                state_digest: Digest32::of_bytes(&state_bytes),
                law: self.law,
                authority: AuthorityPosture::DENY_ALL,
            },
            state,
            features: input.features,
            boundary_slopes,
        })
    }

    pub fn pullback(
        &self,
        model: &qvi::Model,
        initial: &HcsnQviEncodedInitialStateV1,
        cotangent: &HcsnQviStateCotangentV1,
    ) -> Result<HcsnQviInitialPullbackV1, HcsnQviInitialStateErrorV1> {
        if initial.identity.encoder_digest != self.digest {
            return Err(HcsnQviInitialStateErrorV1::EncoderDrift);
        }
        if initial.identity.model_digest != Digest32::of_bytes(&model.encode()) {
            return Err(HcsnQviInitialStateErrorV1::ModelDrift);
        }
        if cotangent
            .boundary
            .iter()
            .chain(cotangent.active.iter().flatten())
            .chain(cotangent.age.iter().flatten())
            .chain(cotangent.escape.iter())
            .any(|value| !value.is_finite())
        {
            return Err(HcsnQviInitialStateErrorV1::InvalidCotangent);
        }
        let mut row_bars = [0.0; HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1 / AFFINE_WIDTH];
        for cell in 0..qvi::CELLS {
            let mut boundary_bar = cotangent.boundary[cell];
            match self.law {
                HcsnQviInitialLawV1::ResetDeposit => {
                    let derivative = deposit_derivative(initial.state.boundary[cell])?;
                    boundary_bar += derivative
                        .iter()
                        .zip(&cotangent.active[cell])
                        .map(|(a, b)| a * b)
                        .sum::<f64>();
                }
                HcsnQviInitialLawV1::FullSimplex => {
                    let mass = initial.state.active[cell]
                        .iter()
                        .chain(initial.state.age[cell].iter())
                        .chain(std::iter::once(&initial.state.escape[cell]));
                    let bars = cotangent.active[cell]
                        .iter()
                        .chain(cotangent.age[cell].iter())
                        .chain(std::iter::once(&cotangent.escape[cell]));
                    let center = mass
                        .clone()
                        .zip(bars.clone())
                        .map(|(p, g)| p * g)
                        .sum::<f64>();
                    for (j, (p, g)) in mass.zip(bars).enumerate() {
                        row_bars[qvi::CELLS + cell * HCSN_QVI_INITIAL_MASSES_V1 + j] =
                            p * (g - center);
                    }
                }
            }
            row_bars[cell] = boundary_bar * initial.boundary_slopes[cell];
        }
        let mut result = HcsnQviInitialPullbackV1 {
            identity: initial.identity.clone(),
            encoder_parameters: [0.0; HCSN_QVI_INITIAL_ENCODER_PARAMETERS_V1],
            input_features: [0.0; HCSN_QVI_INITIAL_FEATURES_V1],
            model_parameters: [0.0; qvi::PARAMETERS],
        };
        result.model_parameters[68..76].copy_from_slice(&row_bars[..qvi::CELLS]);
        for (row, bar) in row_bars.iter().enumerate() {
            let start = row * AFFINE_WIDTH;
            result.encoder_parameters[start + HCSN_QVI_INITIAL_FEATURES_V1] = *bar;
            for (j, x) in initial.features.iter().enumerate() {
                result.encoder_parameters[start + j] = bar * x;
                result.input_features[j] += bar * self.values[start + j];
            }
        }
        if result
            .encoder_parameters
            .iter()
            .chain(result.input_features.iter())
            .chain(result.model_parameters.iter())
            .any(|value| !value.is_finite())
        {
            return Err(HcsnQviInitialStateErrorV1::NumericalFailure);
        }
        Ok(result)
    }
}

// Normalization derivative matches the existing research tangent.rs B3 rule,
// including grid knots. Forward deposition remains the original qvi::deposit.
fn deposit_derivative(boundary: f64) -> Result<[f64; qvi::ACTIVE], qvi::Error> {
    qvi::deposit(boundary)?;
    let coordinate = (qvi::RESET - boundary) / qvi::SPACING - 0.5;
    let base = coordinate.floor() as isize;
    let t = coordinate - base as f64;
    let weights = [
        (1.0 - t).powi(3) / 6.0,
        (3.0 * t.powi(3) - 6.0 * t.powi(2) + 4.0) / 6.0,
        (-3.0 * t.powi(3) + 3.0 * t.powi(2) + 3.0 * t + 1.0) / 6.0,
        t.powi(3) / 6.0,
    ];
    let slopes = [
        -(1.0 - t).powi(2) / 2.0,
        1.5 * t * t - 2.0 * t,
        -1.5 * t * t + t + 0.5,
        t * t / 2.0,
    ]
    .map(|value| -value / qvi::SPACING);
    let total = weights.iter().sum::<f64>();
    let derivative_total = slopes.iter().sum::<f64>();
    let mut result = [0.0; qvi::ACTIVE];
    for j in 0..4 {
        result[(base - 1 + j as isize) as usize] =
            (slopes[j] * total - weights[j] * derivative_total) / (total * total);
    }
    Ok(result)
}

#[cfg(test)]
#[path = "hcsn_qvi_initial_state_tests.rs"]
mod tests;
