//! Source-derived comparison family for the registered four-Cell feedback map.
//!
//! Reads actual immutable HMCELL3 tensors, fixes lambda=1/4 and the centered
//! outer encoder, and includes state-dependent routing terms. This numerical
//! result grants no source, owner, publication, learning or utility authority.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::Digest32;

use super::MEMORY_CELL_Q12_PROFILE_V1;
use super::MemoryCellArtifactV1;
use crate::WeightedGainErrorV1;
use crate::WeightedGainProfileV1;

const Q: u64 = 1 << 24;
const S: u64 = 4096;
const DIM: usize = 8;
const HEADS: usize = 4;
const SUPPORTS: [[usize; 2]; 4] = [[1, 2], [2, 3], [3, 0], [0, 1]];

pub const MEMORY_FEEDBACK_GAIN_PROFILE_V1: &[u8] = b"hepta.memory-feedback.gain.v1:domain=[0,1]^8;outer=2*x-1;q12=half-up;heads=0,1,2,3;drive=clip(raw,-Q,Q)/Q;anchor=Q24;lambda=1/4;feature=+-own-ready/4;temperature=1;supports=12,23,30,01;proof-gains=ceil;norm-words=Q;physical-norm-weights=1;target=111/128";
pub const MEMORY_FEEDBACK_GAIN_KAPPA_Q24_V1: u32 = 111 * (1 << 24) / 128;
pub const MEMORY_FEEDBACK_ERROR_DENOMINATOR_V1: u128 =
    128 * (Q as u128) * (Q as u128) * (S as u128);

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum MemoryFeedbackGainErrorV1 {
    InputDimension {
        actual: usize,
    },
    OutputHeads {
        actual: usize,
    },
    AnchorDomain {
        head: usize,
    },
    LocalDomain {
        cell: usize,
    },
    LocalGain {
        cell: usize,
    },
    TensorGain {
        head: usize,
        sum: u64,
    },
    TensorNoise {
        head: usize,
        sum: u64,
    },
    ArithmeticOverflow,
    CommonProfile(WeightedGainErrorV1),
    Vertex {
        index: usize,
        source: WeightedGainErrorV1,
    },
}

impl fmt::Display for MemoryFeedbackGainErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for MemoryFeedbackGainErrorV1 {}

/// Derived data bound to the actual borrowed artifact and copied function inputs.
///
/// All sixteen matrices have already passed the same native common-profile
/// check. Bit i of the vertex index selects peer 0 or 1 for Cell i. Feature and
/// Memory route-variation terms remain in every vertex. A weight word Q means
/// physical weight one, so the physical errors below must not be divided by Q
/// again. The actual quantized program is compared with a continuous proxy.
#[derive(Debug)]
pub struct MemoryFeedbackGainV1<'a> {
    artifact: &'a MemoryCellArtifactV1,
    coefficients: [[u32; 5]; HEADS],
    anchor_q24: [i32; HEADS],
    function_digest: Digest32,
    products: [[u64; DIM]; HEADS],
    noise: [u64; HEADS],
    matrices_q24: Vec<[u64; DIM * DIM]>,
    profile: WeightedGainProfileV1,
    physical_error_numerators: [u128; DIM],
}

fn add(a: u64, b: u64) -> Result<u64, MemoryFeedbackGainErrorV1> {
    a.checked_add(b)
        .ok_or(MemoryFeedbackGainErrorV1::ArithmeticOverflow)
}

fn mul(a: u64, b: u64) -> Result<u64, MemoryFeedbackGainErrorV1> {
    a.checked_mul(b)
        .ok_or(MemoryFeedbackGainErrorV1::ArithmeticOverflow)
}

fn upward(numerator: u128, denominator: u128) -> Result<u64, MemoryFeedbackGainErrorV1> {
    let shifted = numerator
        .checked_add(denominator - 1)
        .ok_or(MemoryFeedbackGainErrorV1::ArithmeticOverflow)?;
    u64::try_from(shifted / denominator).map_err(|_| MemoryFeedbackGainErrorV1::ArithmeticOverflow)
}

impl<'a> MemoryFeedbackGainV1<'a> {
    pub fn derive(
        artifact: &'a MemoryCellArtifactV1,
        coefficients: [[u32; 5]; HEADS],
        anchor_q24: [i32; HEADS],
    ) -> Result<Self, MemoryFeedbackGainErrorV1> {
        use MemoryFeedbackGainErrorV1 as E;
        if artifact.input_dimension != DIM {
            return Err(E::InputDimension {
                actual: artifact.input_dimension,
            });
        }
        if artifact.output_bits < HEADS {
            return Err(E::OutputHeads {
                actual: artifact.output_bits,
            });
        }
        for (head, value) in anchor_q24.iter().enumerate() {
            if u64::from(value.unsigned_abs()) > Q {
                return Err(E::AnchorDomain { head });
            }
        }
        for (cell, words) in coefficients.iter().enumerate() {
            let [db, g, rb, da, ra] = words.map(u64::from);
            if words.iter().any(|word| u64::from(*word) > Q) || db + g + rb > Q || da + ra > Q {
                return Err(E::LocalDomain { cell });
            }
            if 4 * (db + g) > 3 * Q || 4 * da > 3 * Q {
                return Err(E::LocalGain { cell });
            }
        }
        let hidden = artifact.hidden_width;
        let second = (DIM + 1) * hidden;
        let abs = |index: usize| i64::from(artifact.weights[index]).unsigned_abs();
        let mut products = [[0_u64; DIM]; HEADS];
        let mut noise = [0_u64; HEADS];
        for unit in 0..hidden {
            let mut first_sum = 0;
            for coordinate in 0..DIM {
                first_sum = add(first_sum, abs(coordinate * hidden + unit))?;
            }
            for head in 0..HEADS {
                let b = abs(second + unit * artifact.output_bits + head);
                noise[head] = add(noise[head], mul(b, add(first_sum, S)?)?)?;
                for coordinate in 0..DIM {
                    products[head][coordinate] = add(
                        products[head][coordinate],
                        mul(b, abs(coordinate * hidden + unit))?,
                    )?;
                }
            }
        }
        for head in 0..HEADS {
            let total = products[head]
                .iter()
                .try_fold(0, |sum, value| add(sum, *value))?;
            if total > Q {
                return Err(E::TensorGain { head, sum: total });
            }
            if noise[head] > 2 * Q {
                return Err(E::TensorNoise {
                    head,
                    sum: noise[head],
                });
            }
        }
        let mut matrices_q24 = Vec::with_capacity(16);
        let mut physical_error_numerators = [0_u128; DIM];
        for vertex in 0..16 {
            let mut matrix = [0_u64; DIM * DIM];
            for cell in 0..HEADS {
                let [db, g, _, da, _] = coefficients[cell].map(u64::from);
                let peer = SUPPORTS[cell][(vertex >> cell) & 1];
                for state in 0..2 {
                    let row = 2 * cell + state;
                    let base = row * DIM;
                    let local_sum = if state == 0 { db + g } else { da };
                    if state == 0 {
                        matrix[base + 2 * peer] = db;
                        matrix[base + 2 * peer + 1] = g;
                    } else {
                        matrix[base + 2 * peer + 1] = da;
                    }
                    matrix[base + 2 * cell + 1] = add(
                        matrix[base + 2 * cell + 1],
                        upward(u128::from(local_sum), 8)?,
                    )?;
                    for coordinate in 0..DIM {
                        let numerator = u128::from(local_sum)
                            .checked_mul(u128::from(products[cell][coordinate]))
                            .ok_or(E::ArithmeticOverflow)?;
                        matrix[base + coordinate] = add(
                            matrix[base + coordinate],
                            upward(numerator, u128::from(32 * Q))?,
                        )?;
                    }
                    // Units: this numerator / (128 Q^2 S) is physical state error.
                    physical_error_numerators[row] = 128 * u128::from(S) * u128::from(local_sum)
                        + 64 * u128::from(Q) * u128::from(S)
                        + u128::from(local_sum) * u128::from(noise[cell]);
                }
            }
            matrices_q24.push(matrix);
        }
        #[cfg(test)]
        trace::event("profile", "enter", None);
        let profile_result =
            WeightedGainProfileV1::new(&[Q; DIM], MEMORY_FEEDBACK_GAIN_KAPPA_Q24_V1);
        #[cfg(test)]
        trace::event("profile", "return", Some(profile_result.is_ok()));
        let profile = profile_result.map_err(E::CommonProfile)?;
        for (index, matrix) in matrices_q24.iter().enumerate() {
            #[cfg(test)]
            trace::event("check", "enter", None);
            let checked = profile.check(matrix);
            #[cfg(test)]
            trace::event("check", "return", Some(checked.is_ok()));
            checked.map_err(|source| E::Vertex { index, source })?;
        }
        let mut function_bytes = Vec::new();
        for word in coefficients.iter().flatten() {
            function_bytes.extend_from_slice(&word.to_le_bytes());
        }
        for word in anchor_q24 {
            function_bytes.extend_from_slice(&word.to_le_bytes());
        }
        let function_digest = Digest32::of_parts(&[
            MEMORY_FEEDBACK_GAIN_PROFILE_V1,
            MEMORY_CELL_Q12_PROFILE_V1,
            artifact.digest.as_array(),
            &function_bytes,
        ]);
        Ok(Self {
            artifact,
            coefficients,
            anchor_q24,
            function_digest,
            products,
            noise,
            matrices_q24,
            profile,
            physical_error_numerators,
        })
    }

    pub fn artifact(&self) -> &MemoryCellArtifactV1 {
        self.artifact
    }
    pub fn coefficients(&self) -> &[[u32; 5]; HEADS] {
        &self.coefficients
    }
    pub fn anchor_q24(&self) -> &[i32; HEADS] {
        &self.anchor_q24
    }
    pub fn function_digest(&self) -> Digest32 {
        self.function_digest
    }
    pub fn memory_products(&self) -> &[[u64; DIM]; HEADS] {
        &self.products
    }
    pub fn memory_noise_sums(&self) -> &[u64; HEADS] {
        &self.noise
    }
    pub fn vertices_q24(&self) -> &[[u64; DIM * DIM]] {
        &self.matrices_q24
    }
    pub fn common_profile(&self) -> &WeightedGainProfileV1 {
        &self.profile
    }
    pub fn physical_error_numerators(&self) -> &[u128; DIM] {
        &self.physical_error_numerators
    }
}

#[cfg(test)]
#[path = "memory_feedback_gain_trace.rs"]
mod trace;

#[cfg(test)]
#[path = "memory_feedback_gain_tests.rs"]
mod tests;
