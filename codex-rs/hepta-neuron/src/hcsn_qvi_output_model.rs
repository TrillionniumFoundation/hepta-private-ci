//! Frozen F64 encoder, true QVI cold-start dynamics, and paired output heads.
//! This qualification profile owns no production dispatch or MP1 authority.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::HcsnQviInitialIdentityV1;
use crate::HcsnQviInitialInputV1;
use crate::HcsnQviInitialLawV1;
use crate::HcsnQviInitialStateEncoderV1;
use crate::HcsnQviInitialStateErrorV1;
use crate::hcsn_qvi as qvi;

pub const HCSN_QVI_OUTPUT_MODEL_BYTES_V1: usize = 7_176;
pub const HCSN_QVI_OUTPUT_EXITS_V1: [usize; 4] = [0, 16, 32, 64];
pub const HCSN_QVI_OUTPUT_UNIT_PRICE_V1: f64 = 0.0005;
pub const HCSN_QVI_OUTPUT_PROFILE_V1: &str = "hepta.hcsn.qvi.output.v1.HCSNO001.f64le.observed-checkerboard-64.encoder-5.reset-deposit.dual-10-32";
const MAGIC: &[u8; 8] = b"HCSNO001";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviOutputArmV1 {
    FixedInitial,
    ConditionedInitial,
}

/// Owned training export. All matrices are row-major; initial rows end in bias.
#[derive(Clone, Debug, PartialEq)]
pub struct HcsnQviOutputParametersV1 {
    pub checkpoint_digest: Digest32,
    pub arm: HcsnQviOutputArmV1,
    pub observed_fit_mean: [f64; 64],
    pub encoder_weights: [[f64; 5]; 64],
    pub encoder_bias: [f64; 5],
    pub body: [f64; 76],
    pub initial_boundary: [[f64; 6]; 8],
    pub head_weights: [[f64; 42]; 8],
    pub head_bias: [f64; 42],
}

impl HcsnQviOutputParametersV1 {
    fn words(&self) -> impl Iterator<Item = &f64> {
        self.observed_fit_mean
            .iter()
            .chain(self.encoder_weights.iter().flatten())
            .chain(&self.encoder_bias)
            .chain(&self.body)
            .chain(self.initial_boundary.iter().flatten())
            .chain(self.head_weights.iter().flatten())
            .chain(&self.head_bias)
    }

    fn encode(&self) -> Vec<u8> {
        let mut bytes = MAGIC.to_vec();
        bytes.extend_from_slice(&1_u32.to_be_bytes());
        let arm = match self.arm {
            HcsnQviOutputArmV1::FixedInitial => 0_u32,
            HcsnQviOutputArmV1::ConditionedInitial => 1_u32,
        };
        bytes.extend_from_slice(&arm.to_be_bytes());
        bytes.extend_from_slice(self.checkpoint_digest.as_array());
        for value in self.words() {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        bytes
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviOutputErrorV1 {
    Envelope,
    Parameters,
    Normalization,
    FixedInitialParameters,
    Input,
    Exit,
    RandomVariate,
    NumericalFailure,
    Kernel(qvi::Error),
    Initial(HcsnQviInitialStateErrorV1),
}

impl std::fmt::Display for HcsnQviOutputErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "QVI output qualification rejected: {self:?}")
    }
}
impl std::error::Error for HcsnQviOutputErrorV1 {}
impl From<qvi::Error> for HcsnQviOutputErrorV1 {
    fn from(value: qvi::Error) -> Self {
        Self::Kernel(value)
    }
}
impl From<HcsnQviInitialStateErrorV1> for HcsnQviOutputErrorV1 {
    fn from(value: HcsnQviInitialStateErrorV1) -> Self {
        Self::Initial(value)
    }
}

/// Exactly 32 observed checkerboard pixels in [0,1]; unobserved entries are zero.
/// No target label, missing-pixel answer, reward or future state is accepted.
#[derive(Clone, Debug, PartialEq)]
pub struct HcsnQviObservedImageV1 {
    pub source_digest: Digest32,
    pub pixels: [f64; 64],
}

#[derive(Clone, Debug)]
pub struct HcsnQviOutputModelV1 {
    parameters: HcsnQviOutputParametersV1,
    model: qvi::Model,
    initial: HcsnQviInitialStateEncoderV1,
    digest: Digest32,
}

impl HcsnQviOutputModelV1 {
    pub fn from_parameters(
        parameters: HcsnQviOutputParametersV1,
    ) -> Result<Self, HcsnQviOutputErrorV1> {
        if parameters.checkpoint_digest.is_zero()
            || parameters.words().any(|v| !v.is_finite() || v.abs() > 16.0)
        {
            return Err(HcsnQviOutputErrorV1::Parameters);
        }
        if parameters
            .observed_fit_mean
            .iter()
            .enumerate()
            .any(|(i, v)| !(0.0..=1.0).contains(v) || (!visible(i) && *v != 0.0))
        {
            return Err(HcsnQviOutputErrorV1::Normalization);
        }
        if parameters.arm == HcsnQviOutputArmV1::FixedInitial
            && parameters
                .initial_boundary
                .iter()
                .flatten()
                .any(|v| *v != 0.0)
        {
            return Err(HcsnQviOutputErrorV1::FixedInitialParameters);
        }
        let mut body = [0.0; qvi::PARAMETERS];
        body[..76].copy_from_slice(&parameters.body);
        let mut initial_parameters = [0.0; 2400];
        for (target, value) in initial_parameters
            .iter_mut()
            .zip(parameters.initial_boundary.iter().flatten())
        {
            *target = *value;
        }
        Ok(Self {
            digest: Digest32::of_bytes(&parameters.encode()),
            model: qvi::Model::from_parameters(body)?,
            initial: HcsnQviInitialStateEncoderV1::from_parameters(
                HcsnQviInitialLawV1::ResetDeposit,
                initial_parameters,
            )?,
            parameters,
        })
    }

    /// Parse exact F64LE words. No JSON number roundtrip or Q24 conversion.
    pub fn decode(bytes: &[u8]) -> Result<Self, HcsnQviOutputErrorV1> {
        if bytes.len() != HCSN_QVI_OUTPUT_MODEL_BYTES_V1
            || &bytes[..8] != MAGIC
            || bytes[8..12] != 1_u32.to_be_bytes()
        {
            return Err(HcsnQviOutputErrorV1::Envelope);
        }
        let arm = match &bytes[12..16] {
            [0, 0, 0, 0] => HcsnQviOutputArmV1::FixedInitial,
            [0, 0, 0, 1] => HcsnQviOutputArmV1::ConditionedInitial,
            _ => return Err(HcsnQviOutputErrorV1::Envelope),
        };
        let mut checkpoint = [0; 32];
        checkpoint.copy_from_slice(&bytes[16..48]);
        let values: Vec<_> = bytes[48..]
            .chunks_exact(/*chunk_size*/ 8)
            .map(|chunk| {
                let mut word = [0; 8];
                word.copy_from_slice(chunk);
                f64::from_le_bytes(word)
            })
            .collect();
        let mut cursor = 0;
        let mut next = || {
            let value = values[cursor];
            cursor += 1;
            value
        };
        Self::from_parameters(HcsnQviOutputParametersV1 {
            checkpoint_digest: Digest32::from_array(checkpoint),
            arm,
            observed_fit_mean: std::array::from_fn(|_| next()),
            encoder_weights: std::array::from_fn(|_| std::array::from_fn(|_| next())),
            encoder_bias: std::array::from_fn(|_| next()),
            body: std::array::from_fn(|_| next()),
            initial_boundary: std::array::from_fn(|_| std::array::from_fn(|_| next())),
            head_weights: std::array::from_fn(|_| std::array::from_fn(|_| next())),
            head_bias: std::array::from_fn(|_| next()),
        })
    }

    pub fn encode(&self) -> Vec<u8> {
        self.parameters.encode()
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn parameters(&self) -> &HcsnQviOutputParametersV1 {
        &self.parameters
    }

    /// Execute exactly the registered prefix, then both output heads once.
    /// The returned tariff is 1 encoder + depth ticks + 2 heads, not MACs.
    pub fn infer_at_exit(
        &self,
        input: &HcsnQviObservedImageV1,
        depth: usize,
    ) -> Result<HcsnQviPairedOutputV1, HcsnQviOutputErrorV1> {
        if !HCSN_QVI_OUTPUT_EXITS_V1.contains(&depth) {
            return Err(HcsnQviOutputErrorV1::Exit);
        }
        if input.source_digest.is_zero()
            || input.pixels.iter().enumerate().any(|(i, v)| {
                !v.is_finite() || !(0.0..=1.0).contains(v) || (!visible(i) && *v != 0.0)
            })
        {
            return Err(HcsnQviOutputErrorV1::Input);
        }
        let mut input_bytes = b"hepta.hcsn.qvi.observed-checkerboard.v1".to_vec();
        for value in input.pixels {
            input_bytes.extend_from_slice(&value.to_le_bytes());
        }
        let encoded = std::array::from_fn(|j| {
            let sum = input
                .pixels
                .iter()
                .enumerate()
                .map(|(i, value)| {
                    (value - self.parameters.observed_fit_mean[i])
                        * self.parameters.encoder_weights[i][j]
                })
                .sum::<f64>();
            (sum + self.parameters.encoder_bias[j]).tanh()
        });
        let initial = self.initial.encode(
            &self.model,
            &HcsnQviInitialInputV1 {
                source_digest: input.source_digest,
                features: encoded,
            },
        )?;
        let mut state = initial.state().clone();
        let mut readout_sum = [0.0; 4];
        let mut event_count = [0.0; 8];
        let mut maximum_mass_error = (0..8)
            .map(|i| (state.mass(i) - 1.0).abs())
            .fold(/*init*/ 0.0_f64, f64::max);
        for _ in 0..depth {
            let tick = self.model.step(&state, encoded)?;
            state = tick.state;
            for (i, total) in readout_sum.iter_mut().enumerate() {
                *total += 2.0 * (state.boundary[4 + i] - qvi::LOW) / qvi::SPAN - 1.0;
            }
            for (i, total) in event_count.iter_mut().enumerate() {
                *total += tick.events[i];
                maximum_mass_error = maximum_mass_error.max((state.mass(i) - 1.0).abs());
            }
        }
        let features = std::array::from_fn(|i| {
            if i < 4 && depth > 0 {
                readout_sum[i] / depth as f64
            } else {
                2.0 * (state.boundary[4 + i % 4] - qvi::LOW) / qvi::SPAN - 1.0
            }
        });
        let logits: [f64; 42] = std::array::from_fn(|j| {
            features
                .iter()
                .enumerate()
                .map(|(i, f)| f * self.parameters.head_weights[i][j])
                .sum::<f64>()
                + self.parameters.head_bias[j]
        });
        if logits.iter().any(|v| !v.is_finite()) {
            return Err(HcsnQviOutputErrorV1::NumericalFailure);
        }
        let maximum = logits[..10]
            .iter()
            .copied()
            .fold(f64::NEG_INFINITY, f64::max);
        let mut token_probabilities: [f64; 10] =
            std::array::from_fn(|i| (logits[i] - maximum).exp());
        let total = token_probabilities.iter().sum::<f64>();
        for probability in &mut token_probabilities {
            *probability /= total;
        }
        let mut image = input.pixels;
        let mut missing = 0;
        for (i, value) in image.iter_mut().enumerate() {
            if !visible(i) {
                let logit = logits[10 + missing];
                let e = (-logit.abs()).exp();
                *value = if logit >= 0.0 {
                    1.0 / (1.0 + e)
                } else {
                    e / (1.0 + e)
                };
                missing += 1;
            }
        }
        let image_u8 = image.map(|v| (v * 255.0).round_ties_even() as u8);
        Ok(HcsnQviPairedOutputV1 {
            model_digest: self.digest,
            checkpoint_digest: self.parameters.checkpoint_digest,
            source_digest: input.source_digest,
            input_digest: Digest32::of_bytes(&input_bytes),
            initial_identity: initial.identity().clone(),
            encoded,
            state,
            readout_sum,
            features,
            logits,
            token_probabilities,
            image,
            image_u8,
            exit_depth: depth,
            executed_ticks: depth,
            charged_units: 3 + depth,
            event_count,
            maximum_mass_error,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

fn visible(index: usize) -> bool {
    (index / 8 + index % 8).is_multiple_of(/*rhs*/ 2)
}

/// Actual paired output law. Token sampling remains categorical; image is
/// deterministic conditional on the input and this executed exit prefix.
#[derive(Clone, Debug)]
pub struct HcsnQviPairedOutputV1 {
    pub model_digest: Digest32,
    pub checkpoint_digest: Digest32,
    pub source_digest: Digest32,
    pub input_digest: Digest32,
    pub initial_identity: HcsnQviInitialIdentityV1,
    pub encoded: [f64; 5],
    pub state: qvi::State,
    pub readout_sum: [f64; 4],
    pub features: [f64; 8],
    pub logits: [f64; 42],
    pub token_probabilities: [f64; 10],
    pub image: [f64; 64],
    /// Row-major 8x8 mode-L pixels, ties-to-even quantization of all 64 entries.
    pub image_u8: [u8; 64],
    pub exit_depth: usize,
    pub executed_ticks: usize,
    pub charged_units: usize,
    /// Expected renewal events, not first-ever-event probabilities.
    pub event_count: [f64; 8],
    pub maximum_mass_error: f64,
    pub authority: AuthorityPosture,
}

impl HcsnQviPairedOutputV1 {
    /// Caller supplies an independent U[0,1) variate; no hidden RNG or argmax.
    pub fn sample_token(&self, unit_uniform: f64) -> Result<u8, HcsnQviOutputErrorV1> {
        if !unit_uniform.is_finite() || !(0.0..1.0).contains(&unit_uniform) {
            return Err(HcsnQviOutputErrorV1::RandomVariate);
        }
        let mut cumulative = 0.0;
        for (i, probability) in self.token_probabilities.iter().enumerate() {
            cumulative += probability;
            if unit_uniform < cumulative {
                return Ok(i as u8);
            }
        }
        Ok(9)
    }
}

#[cfg(test)]
#[path = "hcsn_qvi_output_model_tests.rs"]
mod tests;
