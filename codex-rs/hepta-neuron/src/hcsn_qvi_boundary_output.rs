//! Explicit all-eight-boundary output profile. No HCSNO001 interpretation changes.
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::HcsnQviInitialIdentityV1;
use crate::HcsnQviInitialInputV1;
use crate::HcsnQviInitialLawV1;
use crate::HcsnQviInitialStateEncoderV1;
use crate::HcsnQviInitialStateErrorV1;
use crate::HcsnQviObservedImageV1;
use crate::hcsn_qvi as qvi;

pub const HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2: usize = 7_208;
pub const HCSN_QVI_BOUNDARY_OUTPUT_EXITS_V2: [usize; 4] = [0, 16, 32, 64];
pub const HCSN_QVI_BOUNDARY_OUTPUT_UNIT_PRICE_V2: f64 = 0.0005;
pub const HCSN_QVI_BOUNDARY_OUTPUT_PROFILE_V2: &str = "hepta.hcsn.qvi.output.v2.HCSNO002.f64le.observed-checkerboard-64.encoder-5.reset-deposit.all-boundary-last8.dual-10-32";
pub const HCSN_QVI_BOUNDARY_READOUT_PROFILE_V2: &str =
    "hepta.hcsn.qvi.readout.v2.all-boundary-last8.f64.research";
const MAGIC: &[u8; 8] = b"HCSNO002";

/// Original F64 arrays for this explicit readout. The 48 affine initial weights
/// may be zero for identity initialization; they are never silently clipped.
#[derive(Clone, Debug, PartialEq)]
pub struct HcsnQviBoundaryOutputParametersV2 {
    pub checkpoint_digest: Digest32,
    pub source_checkpoint_digest: Digest32,
    pub observed_fit_mean: [f64; 64],
    pub encoder_weights: [[f64; 5]; 64],
    pub encoder_bias: [f64; 5],
    pub body: [f64; 76],
    pub initial_boundary: [[f64; 6]; 8],
    pub head_weights: [[f64; 42]; 8],
    pub head_bias: [f64; 42],
}

impl HcsnQviBoundaryOutputParametersV2 {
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
        bytes.extend_from_slice(&2_u32.to_be_bytes());
        bytes.extend_from_slice(&1_u32.to_be_bytes());
        bytes.extend_from_slice(self.checkpoint_digest.as_array());
        bytes.extend_from_slice(self.source_checkpoint_digest.as_array());
        for value in self.words() {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        bytes
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviBoundaryOutputErrorV2 {
    Envelope,
    Parameters,
    Normalization,
    Input,
    Exit,
    RandomVariate,
    NumericalFailure,
    Kernel(qvi::Error),
    Initial(HcsnQviInitialStateErrorV1),
}
impl std::fmt::Display for HcsnQviBoundaryOutputErrorV2 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "QVI all-boundary output rejected: {self:?}")
    }
}
impl std::error::Error for HcsnQviBoundaryOutputErrorV2 {}
impl From<qvi::Error> for HcsnQviBoundaryOutputErrorV2 {
    fn from(value: qvi::Error) -> Self {
        Self::Kernel(value)
    }
}
impl From<HcsnQviInitialStateErrorV1> for HcsnQviBoundaryOutputErrorV2 {
    fn from(value: HcsnQviInitialStateErrorV1) -> Self {
        Self::Initial(value)
    }
}

/// A separate numerical owner, not a type alias or an old-controller adapter.
#[derive(Clone, Debug)]
pub struct HcsnQviBoundaryOutputModelV2 {
    parameters: HcsnQviBoundaryOutputParametersV2,
    model: qvi::Model,
    initial: HcsnQviInitialStateEncoderV1,
    digest: Digest32,
}

fn visible(index: usize) -> bool {
    (index / 8 + index % 8).is_multiple_of(/*rhs*/ 2)
}

impl HcsnQviBoundaryOutputModelV2 {
    pub fn from_parameters(
        parameters: HcsnQviBoundaryOutputParametersV2,
    ) -> Result<Self, HcsnQviBoundaryOutputErrorV2> {
        if parameters.checkpoint_digest.is_zero()
            || parameters.source_checkpoint_digest.is_zero()
            || parameters.words().any(|v| !v.is_finite() || v.abs() > 16.0)
        {
            return Err(HcsnQviBoundaryOutputErrorV2::Parameters);
        }
        if parameters
            .observed_fit_mean
            .iter()
            .enumerate()
            .any(|(i, v)| !(0.0..=1.0).contains(v) || (!visible(i) && *v != 0.0))
        {
            return Err(HcsnQviBoundaryOutputErrorV2::Normalization);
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

    /// Exact HCSNO002 only; the readout tag is not the HCSNO001 arm field.
    pub fn decode(bytes: &[u8]) -> Result<Self, HcsnQviBoundaryOutputErrorV2> {
        if bytes.len() != HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2
            || &bytes[..8] != MAGIC
            || bytes[8..12] != 2_u32.to_be_bytes()
            || bytes[12..16] != 1_u32.to_be_bytes()
        {
            return Err(HcsnQviBoundaryOutputErrorV2::Envelope);
        }
        let mut checkpoint = [0; 32];
        checkpoint.copy_from_slice(&bytes[16..48]);
        let mut source = [0; 32];
        source.copy_from_slice(&bytes[48..80]);
        let values: Vec<_> = bytes[80..]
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
        Self::from_parameters(HcsnQviBoundaryOutputParametersV2 {
            checkpoint_digest: Digest32::from_array(checkpoint),
            source_checkpoint_digest: Digest32::from_array(source),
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
    pub fn parameters(&self) -> &HcsnQviBoundaryOutputParametersV2 {
        &self.parameters
    }
}

/// Eight current normalized boundaries, with a complete paired-output law.
/// This type cannot be passed as the legacy upper-mean/last8 output.
#[derive(Clone, Debug)]
pub struct HcsnQviBoundaryPairedOutputV2 {
    pub model_digest: Digest32,
    pub checkpoint_digest: Digest32,
    pub source_checkpoint_digest: Digest32,
    pub source_digest: Digest32,
    pub input_digest: Digest32,
    pub initial_identity: HcsnQviInitialIdentityV1,
    pub encoded: [f64; 5],
    pub state: qvi::State,
    pub boundary_features: [f64; 8],
    pub logits: [f64; 42],
    pub token_probabilities: [f64; 10],
    pub image: [f64; 64],
    pub image_u8: [u8; 64],
    pub exit_depth: usize,
    pub executed_ticks: usize,
    pub charged_units: usize,
    pub event_count: [f64; 8],
    pub maximum_mass_error: f64,
    pub authority: AuthorityPosture,
}

impl HcsnQviBoundaryPairedOutputV2 {
    pub fn sample_token(&self, unit_uniform: f64) -> Result<u8, HcsnQviBoundaryOutputErrorV2> {
        if !unit_uniform.is_finite() || !(0.0..1.0).contains(&unit_uniform) {
            return Err(HcsnQviBoundaryOutputErrorV2::RandomVariate);
        }
        let mut total = 0.0;
        for (index, probability) in self.token_probabilities.iter().enumerate() {
            total += probability;
            if unit_uniform < total {
                return Ok(index as u8);
            }
        }
        Ok(9)
    }
}

#[path = "hcsn_qvi_boundary_execution.rs"]
mod execution;
pub(crate) use execution::BoundaryCursor;

#[cfg(test)]
#[path = "hcsn_qvi_boundary_output_tests.rs"]
mod tests;
