//! Read-only compact nodal field over arbitrary finite two-dimensional contexts.
//!
//! The real compact bump is C2. Host F64 evaluation has separately pinned
//! operation order; no claim of machine-level differentiability is implied.
//! Loading grants no journal, selection, consensus or effect authority.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::Digest32;

use crate::hcsn_native24_cyclic::HcsnNative24CellOutputV1;
use crate::hcsn_native24_cyclic::HcsnNative24CyclicErrorV1;
use crate::hcsn_native24_cyclic::HcsnNative24CyclicOutputV1;
use crate::hcsn_native24_cyclic::native_upper;

const MAGIC: &[u8; 8] = b"HCSNCF01";
const MODEL_BYTES: usize = 8 + 5 * 32 + 9 * 8;
const CENTERS: [[f64; 2]; 5] = [[0.0, 0.0], [1.0, 0.0], [0.0, 1.0], [1.0, 1.0], [2.0, 0.0]];
const PROFILE_BYTES: &[u8] = b"hepta.neuron.native24-compact-f64.v1\0bins=24;length=4;center=11;half-cell-absorbing;discount=0;parameters=a0,node00,node10,node01,node11,node20,b0,b1,b2;centers=0,0|1,0|0,1|1,1|2,0;rho=0.25;contexts=arbitrary-finite-f64-pairs;support=exact-dyadic-open-disk;node=direct-nodal-bits;off-support=direct-a0-bits;u=4*abs(x-cx);v=4*abs(y-cy);tail=clamp(1-(u*u+v*v),0,1);phi=(tail*tail)*tail;blend=(1-phi)*a0+phi*node;eta-a=clamp(blend,min(a0,node),max(a0,node));eta-b=(b0+b1*x)+b2*y;nonfinite-drive=reject-before-resolvents;tanh=host-f64;mu=-0.15+0.8*tanh;variance=0.65_f64.powi(2);upwind-tridiagonal-left-elimination;product=a*b;denominator=(1-a)+product;terminal=product/denominator;max-abs-coefficient=3";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnNative24CompactProfileV1 {
    CompactNodalHostF64,
}

impl HcsnNative24CompactProfileV1 {
    /// Identity of support semantics, geometry and the F64 operation order.
    pub fn digest(self) -> Digest32 {
        match self {
            Self::CompactNodalHostF64 => Digest32::of_bytes(PROFILE_BYTES),
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnNative24CompactScopeV1 {
    pub artifact: Digest32,
    pub profile: HcsnNative24CompactProfileV1,
    pub construction_source: Digest32,
    pub construction_result: Digest32,
    pub construction_protocol: Digest32,
    pub boundary: Digest32,
}

/// Counters include all attempted cell resolvents before the failure.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnNative24CompactPredictionErrorV1 {
    pub cause: HcsnNative24CyclicErrorV1,
    pub native_upper_attempts: usize,
    pub completed_outputs: usize,
}

impl fmt::Display for HcsnNative24CompactPredictionErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            formatter,
            "{}; native_upper_attempts={}; completed_outputs={}",
            self.cause, self.native_upper_attempts, self.completed_outputs
        )
    }
}

impl StdError for HcsnNative24CompactPredictionErrorV1 {}

/// Original A0, five nodal values, then three unchanged affine B coefficients.
pub struct HcsnNative24CompactV1 {
    scope: HcsnNative24CompactScopeV1,
    weights: [u64; 9],
}

impl HcsnNative24CompactV1 {
    /// Decode 240 bytes: magic; five caller-retained digests; nine F64 bit values.
    /// Coefficient checks do not certify the drive domain of arbitrary contexts.
    pub fn load(
        bytes: &[u8],
        scope: HcsnNative24CompactScopeV1,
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

    pub fn scope(&self) -> HcsnNative24CompactScopeV1 {
        self.scope
    }

    pub fn parameter_bits(&self) -> [u64; 9] {
        self.weights
    }

    /// Evaluate two native cell resolvents per context. Nonfinite input or drive
    /// fails before this context's resolvents; previous attempts remain charged.
    pub fn predict_contexts<const N: usize>(
        &self,
        contexts: [[f64; 2]; N],
    ) -> Result<[HcsnNative24CyclicOutputV1; N], HcsnNative24CompactPredictionErrorV1> {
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
        }; N];
        let w = self.weights.map(f64::from_bits);
        let mut native_upper_attempts = 0;
        for (completed_outputs, (output, [x, y])) in outputs.iter_mut().zip(contexts).enumerate() {
            if !x.is_finite() || !y.is_finite() {
                return Err(HcsnNative24CompactPredictionErrorV1 {
                    cause: HcsnNative24CyclicErrorV1::NonFinite,
                    native_upper_attempts,
                    completed_outputs,
                });
            }
            output.context = [x, y];
            let eta_a = compact_drive(&w, [x, y]);
            let eta_b = (w[6] + w[7] * x) + w[8] * y;
            if !eta_a.is_finite() || !eta_b.is_finite() {
                return Err(HcsnNative24CompactPredictionErrorV1 {
                    cause: HcsnNative24CyclicErrorV1::NonFinite,
                    native_upper_attempts,
                    completed_outputs,
                });
            }
            for (cell, eta) in output.cells.iter_mut().zip([eta_a, eta_b]) {
                let tanh = eta.tanh();
                let drift = -0.15 + 0.8 * tanh;
                native_upper_attempts += 1;
                let upper_probability =
                    native_upper(drift).map_err(|cause| HcsnNative24CompactPredictionErrorV1 {
                        cause,
                        native_upper_attempts,
                        completed_outputs,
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
                return Err(HcsnNative24CompactPredictionErrorV1 {
                    cause: HcsnNative24CyclicErrorV1::Arithmetic,
                    native_upper_attempts,
                    completed_outputs,
                });
            }
            output.terminal = product / denominator;
            if !output.terminal.is_finite() || !(0.0..=1.0).contains(&output.terminal) {
                return Err(HcsnNative24CompactPredictionErrorV1 {
                    cause: HcsnNative24CyclicErrorV1::Arithmetic,
                    native_upper_attempts,
                    completed_outputs,
                });
            }
        }
        Ok(outputs)
    }
}

/// Finite contexts only. The exactly representable box endpoints are tested
/// before subtraction. Within each box, Sterbenz (or a zero center) makes both
/// differences exact; scaling their magnitudes by four is also exact.
fn compact_drive(w: &[f64; 9], [x, y]: [f64; 2]) -> f64 {
    for (index, [cx, cy]) in CENTERS.into_iter().enumerate() {
        if x <= cx - 0.25 || x >= cx + 0.25 || y <= cy - 0.25 || y >= cy + 0.25 {
            continue;
        }
        if x == cx && y == cy {
            return w[index + 1];
        }
        let u = (x - cx).abs() * 4.0;
        let v = (y - cy).abs() * 4.0;
        if inside_unit_disk(u, v) {
            let tail = (1.0 - (u * u + v * v)).clamp(0.0, 1.0);
            let phi = (tail * tail) * tail;
            let node = w[index + 1];
            let blend = (1.0 - phi) * w[0] + phi * node;
            return blend.clamp(w[0].min(node), w[0].max(node));
        }
    }
    w[0]
}

/// Exact u²+v²<1 for nonnegative F64 inputs below one, including subnormals.
/// For L=max(u,v)>=1/2, L=mL/2^53 and R=2^106-mL². With
/// S=mS*2^(e-52), compare mS² < R*2^(-2(e+1)). The left side
/// is below 2^106, so a wider right side is immediately inside; otherwise
/// the shift and both products fit in u128. Equality belongs to the complement.
fn inside_unit_disk(u: f64, v: f64) -> bool {
    let larger = u.max(v);
    let smaller = u.min(v);
    if larger < 0.5 {
        return true;
    }
    let fraction_mask = (1_u64 << 52) - 1;
    let larger_mantissa = u128::from((larger.to_bits() & fraction_mask) | (1_u64 << 52));
    let remainder = (1_u128 << 106) - larger_mantissa * larger_mantissa;
    let small_bits = smaller.to_bits();
    let raw_exponent = ((small_bits >> 52) & 0x7ff) as i32;
    let (mantissa, exponent) = if raw_exponent == 0 {
        (small_bits & fraction_mask, -1022)
    } else {
        (
            (small_bits & fraction_mask) | (1_u64 << 52),
            raw_exponent - 1023,
        )
    };
    let shift = (-2 * (exponent + 1)) as u32;
    if 128 - remainder.leading_zeros() + shift > 106 {
        return true;
    }
    let mantissa = u128::from(mantissa);
    mantissa * mantissa < remainder << shift
}

#[cfg(test)]
#[path = "hcsn_native24_compact_tests.rs"]
mod tests;
