//! Fixed two-cell, five-context finite-volume qualification model.
//!
//! This is a new read-only port of the research native24 resolver, whose model
//! origin is Python qualification blob fc0322aa90a51c4c5a491d30dc8d1bd2dd7a0957.
//! Host F64 tanh and arithmetic are not the exact rational interval oracle.
//! Loading grants no publication, selection, journal, consensus or effect authority.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::Digest32;

const MAGIC: &[u8; 8] = b"HCSNCY01";
const MODEL_BYTES: usize = 8 + 6 * 32 + 6 * 8;
const CONTEXTS: [[f64; 2]; 5] = [[0.0, 0.0], [1.0, 0.0], [0.0, 1.0], [1.0, 1.0], [2.0, 0.0]];
const PROFILE_BYTES: &[u8] = b"hepta.neuron.native24-cyclic-f64.v1\0bins=24;length=4;center=11;half-cell-absorbing;discount=0;owners=2;parameters=bias,w0,w1;contexts=0,0|1,0|0,1|1,1|2,0;eta=(bias+w0*x0)+w1*x1;tanh=host-f64;mu=-0.15+0.8*tanh;variance=0.65_f64.powi(2);upwind-tridiagonal-left-elimination;product=a*b;denominator=(1-a)+product;terminal=product/denominator;max-abs-weight=3";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnNative24CyclicProfileV1 {
    FixedUpwindHostF64,
}

impl HcsnNative24CyclicProfileV1 {
    /// Canonical identity of the fixed geometry, arithmetic order and contexts.
    pub fn digest(self) -> Digest32 {
        match self {
            Self::FixedUpwindHostF64 => Digest32::of_bytes(PROFILE_BYTES),
        }
    }
}

/// Independently retained caller pins; artifact-supplied identities are insufficient.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnNative24CyclicScopeV1 {
    pub artifact: Digest32,
    pub profile: HcsnNative24CyclicProfileV1,
    pub session: Digest32,
    pub physical_source: Digest32,
    pub owner_results: [Digest32; 2],
    pub boundary: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnNative24CyclicErrorV1 {
    ModelSize,
    Identity,
    Profile,
    Format,
    NonFinite,
    ParameterRange,
    Arithmetic,
}

impl fmt::Display for HcsnNative24CyclicErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for HcsnNative24CyclicErrorV1 {}

/// The full F64 cell lowering, retained so callers can audit numerical drift.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct HcsnNative24CellOutputV1 {
    pub eta: f64,
    pub tanh: f64,
    pub drift: f64,
    pub upper_probability: f64,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct HcsnNative24CyclicOutputV1 {
    pub context: [f64; 2],
    pub cells: [HcsnNative24CellOutputV1; 2],
    pub terminal: f64,
}

/// Immutable six-parameter model. The boundary pin binds provenance, not fitness.
pub struct HcsnNative24CyclicV1 {
    scope: HcsnNative24CyclicScopeV1,
    weights: [[u64; 3]; 2],
}

impl HcsnNative24CyclicV1 {
    /// Decode 248 bytes: magic; profile, session, source, two owner and boundary
    /// digests; six big-endian F64 bit patterns in owner-major order.
    pub fn load(
        bytes: &[u8],
        scope: HcsnNative24CyclicScopeV1,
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
        let pins = [
            scope.profile.digest(),
            scope.session,
            scope.physical_source,
            scope.owner_results[0],
            scope.owner_results[1],
            scope.boundary,
        ];
        for (index, pin) in pins.into_iter().enumerate() {
            if pin.is_zero() || &bytes[8 + index * 32..40 + index * 32] != pin.as_array() {
                return Err(if index == 0 {
                    HcsnNative24CyclicErrorV1::Profile
                } else {
                    HcsnNative24CyclicErrorV1::Identity
                });
            }
        }
        let mut weights = [[0; 3]; 2];
        for (slot, chunk) in weights
            .iter_mut()
            .flatten()
            .zip(bytes[200..].as_chunks::<8>().0.iter())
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

    pub fn scope(&self) -> HcsnNative24CyclicScopeV1 {
        self.scope
    }

    pub fn parameter_bits(&self) -> [[u64; 3]; 2] {
        self.weights
    }

    /// Ten bounded cell resolvents, five cyclic outputs, no parameter mutation.
    /// F64 outputs require independent tolerance checks against exact targets.
    pub fn predict_fixed_contexts(
        &self,
    ) -> Result<[HcsnNative24CyclicOutputV1; 5], HcsnNative24CyclicErrorV1> {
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
        }; 5];
        for (output, context) in outputs.iter_mut().zip(CONTEXTS) {
            output.context = context;
            for (cell, bits) in output.cells.iter_mut().zip(self.weights) {
                let w = bits.map(f64::from_bits);
                let eta = (w[0] + w[1] * context[0]) + w[2] * context[1];
                let tanh = eta.tanh();
                let drift = -0.15 + 0.8 * tanh;
                *cell = HcsnNative24CellOutputV1 {
                    eta,
                    tanh,
                    drift,
                    upper_probability: native_upper(drift)?,
                };
            }
            let [a, b] = output.cells.map(|cell| cell.upper_probability);
            let product = a * b;
            let denominator = (1.0 - a) + product;
            if !denominator.is_finite() || denominator <= 0.0 {
                return Err(HcsnNative24CyclicErrorV1::Arithmetic);
            }
            output.terminal = product / denominator;
            if !output.terminal.is_finite() || !(0.0..=1.0).contains(&output.terminal) {
                return Err(HcsnNative24CyclicErrorV1::Arithmetic);
            }
        }
        Ok(outputs)
    }
}

// Port of prior research task_bridge::native_upper. Operation order and the
// half-cell boundary correction are retained; this is newly added crate code.
pub(super) fn native_upper(mu: f64) -> Result<f64, HcsnNative24CyclicErrorV1> {
    let dx = 4.0 / 24.0;
    let diffusion = 0.65_f64.powi(/*n*/ 2) / (2.0 * dx * dx);
    let left = diffusion + (-mu).max(0.0) / dx;
    let right = diffusion + mu.max(0.0) / dx;
    if !mu.is_finite() || !left.is_finite() || !right.is_finite() {
        return Err(HcsnNative24CyclicErrorV1::Arithmetic);
    }
    let mut diagonal = [left + right; 24];
    diagonal[0] += diffusion;
    diagonal[23] += diffusion;
    let mut rhs = [0.0; 24];
    rhs[23] = right + diffusion;
    for i in 1..24 {
        if !diagonal[i - 1].is_finite() || diagonal[i - 1] <= 0.0 {
            return Err(HcsnNative24CyclicErrorV1::Arithmetic);
        }
        let ratio = -left / diagonal[i - 1];
        diagonal[i] += ratio * right;
        rhs[i] -= ratio * rhs[i - 1];
    }
    for i in (0..24).rev() {
        if !diagonal[i].is_finite() || diagonal[i] <= 0.0 {
            return Err(HcsnNative24CyclicErrorV1::Arithmetic);
        }
        rhs[i] = (rhs[i] + if i < 23 { right * rhs[i + 1] } else { 0.0 }) / diagonal[i];
        if !rhs[i].is_finite() || !(0.0..=1.0).contains(&rhs[i]) {
            return Err(HcsnNative24CyclicErrorV1::Arithmetic);
        }
    }
    Ok(rhs[11])
}

#[cfg(test)]
#[path = "hcsn_native24_cyclic_tests.rs"]
mod tests;
