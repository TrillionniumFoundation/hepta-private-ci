//! Separate HCSNC002 owner for the trained all-eight-boundary A/B controller.
use codex_hepta_types::Digest32;

use crate::HcsnQviBoundaryOutputErrorV2;
use crate::HcsnQviBoundaryOutputModelV2;

pub const HCSN_QVI_ALL_BOUNDARY_CONTROL_BYTES_V2: usize = 648;
pub const HCSN_QVI_ALL_BOUNDARY_CONTROL_BUDGET_V2: usize = 38;
pub const HCSN_QVI_ALL_BOUNDARY_CONTROL_TICKS_V2: usize = 16;
pub const HCSN_QVI_ALL_BOUNDARY_CONTROL_PROFILE_V2: &str =
    "hepta.hcsn.qvi.control.v2.HCSNC002.f64le.all-boundary-last8.actor15.AB16.budget38";
const MAGIC: &[u8; 8] = b"HCSNC002";
const DRIVER_OFFSET: f64 = 0.25;
const ETA: f64 = 4.0;
const UNIT_PRICE: f64 = 0.0005;

/// The caller supplies these expected identities from independently checked originals.
/// Digest equality binds bytes; it does not establish training or evaluation claims.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnQviAllBoundaryControlBindingV2 {
    pub checkpoint_digest: Digest32,
    pub previous_checkpoint_digest: Digest32,
    pub run_identity_digest: Digest32,
    pub output_model_digest: Digest32,
}

#[derive(Clone, Debug, PartialEq)]
pub struct HcsnQviAllBoundaryControlParametersV2 {
    pub binding: HcsnQviAllBoundaryControlBindingV2,
    pub driver_raw: [[f64; 5]; 2],
    pub actor_weights: [[f64; 3]; 15],
    pub actor_bias: [f64; 3],
}

impl HcsnQviAllBoundaryControlParametersV2 {
    fn words(&self) -> impl Iterator<Item = &f64> {
        self.driver_raw
            .iter()
            .flatten()
            .chain(self.actor_weights.iter().flatten())
            .chain(&self.actor_bias)
    }

    fn encode(&self) -> Vec<u8> {
        let mut bytes = MAGIC.to_vec();
        bytes.extend_from_slice(&2_u32.to_be_bytes());
        bytes.extend_from_slice(&1_u32.to_be_bytes());
        for digest in [
            self.binding.checkpoint_digest,
            self.binding.previous_checkpoint_digest,
            self.binding.run_identity_digest,
            self.binding.output_model_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [38_u32, 16, 2, 0] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        for value in [DRIVER_OFFSET, ETA, UNIT_PRICE] {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        for value in self.words() {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        bytes
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviAllBoundaryControlErrorV2 {
    Envelope,
    Parameters,
    Binding,
    RandomVariate,
    Budget,
    NumericalFailure,
    Output(HcsnQviBoundaryOutputErrorV2),
}
impl std::fmt::Display for HcsnQviAllBoundaryControlErrorV2 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "QVI all-boundary control rejected: {self:?}")
    }
}
impl std::error::Error for HcsnQviAllBoundaryControlErrorV2 {}
impl From<HcsnQviBoundaryOutputErrorV2> for HcsnQviAllBoundaryControlErrorV2 {
    fn from(value: HcsnQviBoundaryOutputErrorV2) -> Self {
        Self::Output(value)
    }
}

/// Numerical research owner. It grants no production or deployment authority.
#[derive(Clone, Debug)]
pub struct HcsnQviAllBoundaryControlModelV2 {
    parameters: HcsnQviAllBoundaryControlParametersV2,
    output: HcsnQviBoundaryOutputModelV2,
    digest: Digest32,
}

impl HcsnQviAllBoundaryControlModelV2 {
    pub fn from_parameters(
        output: HcsnQviBoundaryOutputModelV2,
        parameters: HcsnQviAllBoundaryControlParametersV2,
        expected: HcsnQviAllBoundaryControlBindingV2,
    ) -> Result<Self, HcsnQviAllBoundaryControlErrorV2> {
        if parameters.binding != expected
            || [
                expected.checkpoint_digest,
                expected.previous_checkpoint_digest,
                expected.run_identity_digest,
                expected.output_model_digest,
            ]
            .iter()
            .any(|digest| digest.is_zero())
            || expected.output_model_digest != output.digest()
            || expected.checkpoint_digest != output.parameters().checkpoint_digest
            || expected.previous_checkpoint_digest != output.parameters().source_checkpoint_digest
        {
            return Err(HcsnQviAllBoundaryControlErrorV2::Binding);
        }
        if parameters.words().any(|v| !v.is_finite() || v.abs() > 16.0) {
            return Err(HcsnQviAllBoundaryControlErrorV2::Parameters);
        }
        Ok(Self {
            digest: Digest32::of_bytes(&parameters.encode()),
            parameters,
            output,
        })
    }

    /// Decode only HCSNC002 with the exact finite-budget all-boundary profile.
    pub fn decode(
        output: HcsnQviBoundaryOutputModelV2,
        bytes: &[u8],
        expected: HcsnQviAllBoundaryControlBindingV2,
    ) -> Result<Self, HcsnQviAllBoundaryControlErrorV2> {
        if bytes.len() != HCSN_QVI_ALL_BOUNDARY_CONTROL_BYTES_V2
            || &bytes[..8] != MAGIC
            || bytes[8..12] != 2_u32.to_be_bytes()
            || bytes[12..16] != 1_u32.to_be_bytes()
        {
            return Err(HcsnQviAllBoundaryControlErrorV2::Envelope);
        }
        for (chunk, value) in bytes[144..160]
            .chunks_exact(/*chunk_size*/ 4)
            .zip([38_u32, 16, 2, 0])
        {
            if chunk != value.to_be_bytes() {
                return Err(HcsnQviAllBoundaryControlErrorV2::Envelope);
            }
        }
        for (chunk, value) in
            bytes[160..184]
                .chunks_exact(/*chunk_size*/ 8)
                .zip([DRIVER_OFFSET, ETA, UNIT_PRICE])
        {
            if chunk != value.to_le_bytes() {
                return Err(HcsnQviAllBoundaryControlErrorV2::Envelope);
            }
        }
        let digests: Vec<_> = bytes[16..144]
            .chunks_exact(/*chunk_size*/ 32)
            .map(|chunk| {
                let mut word = [0; 32];
                word.copy_from_slice(chunk);
                Digest32::from_array(word)
            })
            .collect();
        let values: Vec<_> = bytes[184..]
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
        Self::from_parameters(
            output,
            HcsnQviAllBoundaryControlParametersV2 {
                binding: HcsnQviAllBoundaryControlBindingV2 {
                    checkpoint_digest: digests[0],
                    previous_checkpoint_digest: digests[1],
                    run_identity_digest: digests[2],
                    output_model_digest: digests[3],
                },
                driver_raw: std::array::from_fn(|_| std::array::from_fn(|_| next())),
                actor_weights: std::array::from_fn(|_| std::array::from_fn(|_| next())),
                actor_bias: std::array::from_fn(|_| next()),
            },
            expected,
        )
    }

    pub fn encode(&self) -> Vec<u8> {
        self.parameters.encode()
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn parameters(&self) -> &HcsnQviAllBoundaryControlParametersV2 {
        &self.parameters
    }
    pub fn output_model(&self) -> &HcsnQviBoundaryOutputModelV2 {
        &self.output
    }
}

#[path = "hcsn_qvi_all_boundary_execution.rs"]
mod execution;
pub use execution::HcsnQviAllBoundaryActionV2;
pub use execution::HcsnQviAllBoundaryDecisionV2;
pub use execution::HcsnQviAllBoundaryExecutionKindV2;
pub use execution::HcsnQviAllBoundaryExecutionV2;
pub use execution::HcsnQviAllBoundaryRouteV2;
pub use execution::HcsnQviAllBoundarySelectionV2;

#[cfg(test)]
#[path = "hcsn_qvi_all_boundary_control_tests.rs"]
mod tests;
