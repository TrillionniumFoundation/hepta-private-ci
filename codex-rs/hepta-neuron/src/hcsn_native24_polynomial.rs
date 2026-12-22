//! Read-only nine-parameter polynomial qualification model with eleven contexts.
//!
//! This profile consumes a separately pinned central construction. It does not
//! inherit the physical-owner provenance or five-context scope of the affine
//! profile. Loading grants no journal, selection, consensus or effect authority.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::Digest32;

use crate::hcsn_native24_cyclic::HcsnNative24CellOutputV1;
use crate::hcsn_native24_cyclic::HcsnNative24CyclicErrorV1;
use crate::hcsn_native24_cyclic::HcsnNative24CyclicOutputV1;
use crate::hcsn_native24_cyclic::native_upper;

const MAGIC: &[u8; 8] = b"HCSNPY01";
const MODEL_BYTES: usize = 8 + 5 * 32 + 9 * 8;
const CONTEXTS: [[f64; 2]; 11] = [
    [0.0, 0.0],
    [1.0, 0.0],
    [0.0, 1.0],
    [1.0, 1.0],
    [2.0, 0.0],
    [2.0, 1.0],
    [0.0, 2.0],
    [1.0, 2.0],
    [2.0, 2.0],
    [3.0, 0.0],
    [3.0, 1.0],
];
const PROFILE_BYTES: &[u8] = b"hepta.neuron.native24-polynomial-f64.v1\0bins=24;length=4;center=11;half-cell-absorbing;discount=0;a-features=1,x,y,x*y,x*x,(x*x)*y;b-features=1,x,y;fitted=0,0|1,0|0,1|1,1|2,0|2,1;protected-index=5;heldout=0,2|1,2|2,2|3,0|3,1;eta-a=(((((a0+a1*x)+a2*y)+a3*(x*y))+a4*(x*x))+a5*((x*x)*y));eta-b=(b0+b1*x)+b2*y;tanh=host-f64;mu=-0.15+0.8*tanh;variance=0.65_f64.powi(2);upwind-tridiagonal-left-elimination;product=a*b;denominator=(1-a)+product;terminal=product/denominator;max-abs-coefficient=3";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnNative24PolynomialProfileV1 {
    ExpandedBasisHostF64,
}

impl HcsnNative24PolynomialProfileV1 {
    /// Identity of the basis, context order, geometry and F64 operation order.
    pub fn digest(self) -> Digest32 {
        match self {
            Self::ExpandedBasisHostF64 => Digest32::of_bytes(PROFILE_BYTES),
        }
    }
}

/// Caller-retained pins. Construction source identifies the complete source freeze.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnNative24PolynomialScopeV1 {
    pub artifact: Digest32,
    pub profile: HcsnNative24PolynomialProfileV1,
    pub construction_source: Digest32,
    pub construction_result: Digest32,
    pub construction_protocol: Digest32,
    pub boundary: Digest32,
}

/// Failed resolvent attempts remain charged even when no output was completed.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnNative24PolynomialPredictionErrorV1 {
    pub cause: HcsnNative24CyclicErrorV1,
    pub native_upper_attempts: usize,
    pub completed_outputs: usize,
}

impl fmt::Display for HcsnNative24PolynomialPredictionErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            formatter,
            "{}; native_upper_attempts={}; completed_outputs={}",
            self.cause, self.native_upper_attempts, self.completed_outputs
        )
    }
}

impl StdError for HcsnNative24PolynomialPredictionErrorV1 {}

/// Six A coefficients followed by three B coefficients, with no mutable state.
/// The boundary pin records intended checks; fitness requires actual prediction.
pub struct HcsnNative24PolynomialV1 {
    scope: HcsnNative24PolynomialScopeV1,
    weights: [u64; 9],
}

impl HcsnNative24PolynomialV1 {
    /// Decode 240 bytes: magic; five digests; nine big-endian F64 bit patterns.
    pub fn load(
        bytes: &[u8],
        scope: HcsnNative24PolynomialScopeV1,
    ) -> Result<Self, HcsnNative24CyclicErrorV1> {
        if bytes.len() != MODEL_BYTES {
            return Err(HcsnNative24CyclicErrorV1::ModelSize);
        }
        if scope.artifact.is_zero() || Digest32::of_bytes(bytes) != scope.artifact {
            return Err(HcsnNative24CyclicErrorV1::Identity);
        }
        if &bytes[..8] != MAGIC {
            return Err(HcsnNative24CyclicErrorV1::Format);
        }
        for (index, pin) in [
            scope.profile.digest(),
            scope.construction_source,
            scope.construction_result,
            scope.construction_protocol,
            scope.boundary,
        ]
        .into_iter()
        .enumerate()
        {
            if pin.is_zero() || &bytes[8 + index * 32..40 + index * 32] != pin.as_array() {
                return Err(if index == 0 {
                    HcsnNative24CyclicErrorV1::Profile
                } else {
                    HcsnNative24CyclicErrorV1::Identity
                });
            }
        }
        let mut weights = [0; 9];
        for (slot, chunk) in weights
            .iter_mut()
            .zip(bytes[168..].as_chunks::<8>().0.iter())
        {
            let mut bits = [0; 8];
            bits.copy_from_slice(chunk);
            *slot = u64::from_be_bytes(bits);
            let value = f64::from_bits(*slot);
            if !value.is_finite() {
                return Err(HcsnNative24CyclicErrorV1::NonFinite);
            }
            if value.abs() > 3.0 {
                return Err(HcsnNative24CyclicErrorV1::ParameterRange);
            }
        }
        Ok(Self { scope, weights })
    }

    pub fn scope(&self) -> HcsnNative24PolynomialScopeV1 {
        self.scope
    }

    pub fn parameter_bits(&self) -> [u64; 9] {
        self.weights
    }

    /// Twenty-two cell resolvents: six fitted and five held-out cyclic outputs.
    /// F64 results are independently checked against the original exact targets.
    pub fn predict_fixed_contexts(
        &self,
    ) -> Result<[HcsnNative24CyclicOutputV1; 11], HcsnNative24PolynomialPredictionErrorV1> {
        let empty = HcsnNative24CellOutputV1 {
            eta: 0.0,
            tanh: 0.0,
            drift: 0.0,
            upper_probability: 0.0,
        };
        let mut outputs = [HcsnNative24CyclicOutputV1 {
            context: [0.0; 2],
            cells: [empty; 2],
            terminal: 0.0,
        }; 11];
        let w = self.weights.map(f64::from_bits);
        let mut native_upper_attempts = 0;
        for (completed_outputs, (output, [x, y])) in outputs.iter_mut().zip(CONTEXTS).enumerate() {
            output.context = [x, y];
            let eta_a = ((((w[0] + w[1] * x) + w[2] * y) + w[3] * (x * y)) + w[4] * (x * x))
                + w[5] * ((x * x) * y);
            let eta_b = (w[6] + w[7] * x) + w[8] * y;
            for (cell, eta) in output.cells.iter_mut().zip([eta_a, eta_b]) {
                let tanh = eta.tanh();
                let drift = -0.15 + 0.8 * tanh;
                native_upper_attempts += 1;
                let upper_probability = native_upper(drift).map_err(|cause| {
                    HcsnNative24PolynomialPredictionErrorV1 {
                        cause,
                        native_upper_attempts,
                        completed_outputs,
                    }
                })?;
                *cell = HcsnNative24CellOutputV1 {
                    eta,
                    tanh,
                    drift,
                    upper_probability,
                };
            }
            let [a, b] = output.cells.map(|cell| cell.upper_probability);
            let product = a * b;
            let denominator = (1.0 - a) + product;
            if !denominator.is_finite() || denominator <= 0.0 {
                return Err(HcsnNative24PolynomialPredictionErrorV1 {
                    cause: HcsnNative24CyclicErrorV1::Arithmetic,
                    native_upper_attempts,
                    completed_outputs,
                });
            }
            output.terminal = product / denominator;
            if !output.terminal.is_finite() || !(0.0..=1.0).contains(&output.terminal) {
                return Err(HcsnNative24PolynomialPredictionErrorV1 {
                    cause: HcsnNative24CyclicErrorV1::Arithmetic,
                    native_upper_attempts,
                    completed_outputs,
                });
            }
        }
        Ok(outputs)
    }
}

#[cfg(test)]
#[path = "hcsn_native24_polynomial_tests.rs"]
mod tests;
