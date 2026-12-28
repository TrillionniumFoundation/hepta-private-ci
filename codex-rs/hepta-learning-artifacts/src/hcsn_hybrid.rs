//! Bounded, non-authorizing V2 evidence for independent gradients plus a ridge head.
//!
//! The only objective is `sum((H W - Y)^2) + lambda * sum(W^2)`, including every
//! head coefficient (also an intercept). This is not a V1 BP handoff or a publisher.
//! The host retains the binding before dispatch. Hashes establish byte identity,
//! not execution, correct gradients, derivation of H from the graph, or task quality.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::NonAuthorizingPosture;
use codex_hepta_types::StableId;

const BINDING: &[u8] = b"hepta.hcsn.hybrid-binding.v2\0sum-squared/all-head-ridge/f64be\0";
const CANDIDATE: &[u8] = b"hepta.hcsn.hybrid-candidate.v2\0";
const WITNESS: &[u8] = b"hepta.hcsn.hybrid-witness.v2\0";
const HANDOFF: &[u8] = b"hepta.hcsn.hybrid-handoff.v2\0";
const MAX_BLOB: usize = 1024 * 1024;
const MAX_TOTAL: usize = 8 * MAX_BLOB;

/// Host-admitted identities, ordered parameter roles and numeric policy.
/// `target_matrix_digest` hashes row-major big-endian f64 Y bytes. Layout bytes
/// identify the independent coordinates; the head is a separate row-major F x O
/// derived block. All coefficients are regularized, with no mean-loss factor.
#[derive(Clone, Debug, PartialEq)]
pub struct HcsnHybridBindingV2 {
    pub operation_id: StableId,
    pub request_digest: Digest32,
    pub training_code_digest: Digest32,
    pub solver_code_digest: Digest32,
    pub runtime_tuple_digest: Digest32,
    pub graph_digest: Digest32,
    pub parameter_layout_digest: Digest32,
    pub dataset_digest: Digest32,
    pub target_matrix_digest: Digest32,
    pub base_checkpoint_digest: Digest32,
    pub target_generation: Generation,
    pub optimizer_steps: u32,
    pub logical_cells: u32,
    pub independent_parameters: u32,
    pub training_rows: u32,
    pub head_features: u32,
    pub head_outputs: u32,
    pub ridge_lambda: f64,
    pub stationarity_atol: f64,
    pub stationarity_rtol: f64,
}

impl HcsnHybridBindingV2 {
    fn counts(&self) -> Result<[usize; 5], HcsnHybridErrorV2> {
        let [d, n, f, o, steps] = [
            self.independent_parameters,
            self.training_rows,
            self.head_features,
            self.head_outputs,
            self.optimizer_steps,
        ]
        .map(u64::from);
        let derived = f.checked_mul(o).ok_or(HcsnHybridErrorV2::InvalidBinding)?;
        let work = n
            .checked_mul(derived)
            .ok_or(HcsnHybridErrorV2::InvalidBinding)?;
        let counts = [
            Some(d),
            Some(derived),
            steps.checked_mul(d),
            n.checked_mul(f),
            n.checked_mul(o),
        ];
        if d == 0
            || d > 4096
            || n == 0
            || n > 4096
            || f == 0
            || f > 64
            || o == 0
            || o > 64
            || steps == 0
            || steps > 4096
            || !(2..=16).contains(&self.logical_cells)
            || work > 1_048_576
        {
            return Err(HcsnHybridErrorV2::InvalidBinding);
        }
        let mut result = [0; 5];
        for (index, count) in counts.into_iter().enumerate() {
            result[index] = usize::try_from(count.ok_or(HcsnHybridErrorV2::InvalidBinding)?)
                .map_err(|_| HcsnHybridErrorV2::InvalidBinding)?;
        }
        if result[2..].iter().sum::<usize>() > 120_000 || result[0].checked_add(result[1]).is_none()
        {
            return Err(HcsnHybridErrorV2::InvalidBinding);
        }
        Ok(result)
    }

    /// Domain-separated hash of fixed-width BE counts, f64 bits and identities.
    /// No JSON normalization or worker-supplied policy digest is trusted.
    pub fn canonical_digest(&self) -> Result<Digest32, HcsnHybridErrorV2> {
        let counts = self.counts()?;
        if !self.ridge_lambda.is_finite()
            || !(1e-12..=1e6).contains(&self.ridge_lambda)
            || !self.stationarity_atol.is_finite()
            || !(0.0..=1e-6).contains(&self.stationarity_atol)
            || self.stationarity_atol.is_sign_negative()
            || !self.stationarity_rtol.is_finite()
            || !(0.0..=1e-8).contains(&self.stationarity_rtol)
            || self.stationarity_rtol.is_sign_negative()
        {
            return Err(HcsnHybridErrorV2::InvalidBinding);
        }
        let mut bytes = BINDING.to_vec();
        for digest in [
            Digest32::of_bytes(self.operation_id.as_str().as_bytes()),
            self.request_digest,
            self.training_code_digest,
            self.solver_code_digest,
            self.runtime_tuple_digest,
            self.graph_digest,
            self.parameter_layout_digest,
            self.dataset_digest,
            self.target_matrix_digest,
            self.base_checkpoint_digest,
        ] {
            if digest.is_zero() {
                return Err(HcsnHybridErrorV2::InvalidBinding);
            }
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [
            self.target_generation.get(),
            u64::from(self.optimizer_steps),
            u64::from(self.logical_cells),
            u64::from(self.independent_parameters),
            u64::from(self.training_rows),
            u64::from(self.head_features),
            u64::from(self.head_outputs),
            (counts[0] + counts[1]) as u64,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        for value in [
            self.ridge_lambda,
            self.stationarity_atol,
            self.stationarity_rtol,
        ] {
            bytes.extend_from_slice(&value.to_bits().to_be_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Borrowed private evidence; never logged or copied into the returned summary.
/// Each blob is <= 1 MiB and their combined size is <= 8 MiB. The five source
/// blobs are exact admitted bytes, not paths or worker declarations of hashes.
#[derive(Clone, Copy)]
pub struct HcsnHybridEvidenceV2<'a> {
    pub training_source: &'a [u8],
    pub solver_source: &'a [u8],
    pub graph: &'a [u8],
    pub parameter_layout: &'a [u8],
    pub dataset: &'a [u8],
    pub candidate: &'a [u8],
    pub witness: &'a [u8],
    pub receipt: &'a [u8],
    pub handoff: &'a [u8],
}

#[derive(Clone, Debug, PartialEq)]
pub struct HcsnHybridValidationV2 {
    pub binding_digest: Digest32,
    pub candidate_digest: Digest32,
    pub witness_digest: Digest32,
    pub receipt_digest: Digest32,
    pub independent_parameters: u32,
    pub derived_parameters: u32,
    pub total_parameters: u32,
    pub normal_residual_max: f64,
    pub residual_budget_ratio_max: f64,
    pub posture: NonAuthorizingPosture,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnHybridErrorV2 {
    InvalidBinding,
    EvidenceLimit,
    SourceMismatch,
    IdentityMismatch,
    InvalidWire,
    NonFinite,
    TargetMismatch,
    StationarityMismatch,
}

impl std::fmt::Display for HcsnHybridErrorV2 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "HCSN hybrid evidence rejected: {self:?}")
    }
}
impl std::error::Error for HcsnHybridErrorV2 {}

/// Strict V2 wire profile (no optional fields, extensions or unconsumed bytes):
/// candidate = CANDIDATE || binding hash || theta[D] || W[F*O];
/// witness = WITNESS || binding hash || candidate hash || steps:u64 || cells:u64
///           || gradients[steps*D] || H[N*F] || Y[N*O];
/// handoff = HANDOFF || binding hash || candidate hash || witness hash || receipt hash.
/// Array values use BE f64, finite and with +0 as the only zero encoding;
/// the two header counts use BE u64.
/// Gradients are step-major, in admitted coordinate order; their presence/identity
/// is checked, not their derivative correctness or the claimed cell coverage.
/// Only the final head's supplied H/Y stationarity is recomputed; no training
/// replay or proof that earlier heads were solved is implied. The complete opaque
/// worker receipt is hashed, not interpreted as a success or quality certificate.
/// Residual checks use floating arithmetic, not a rigorous rounding-error bound.
/// Each element S[j,k] is tested against atol + rtol * scale[j,k], where scale is
/// lambda*abs(W[j,k]) + sum_i abs(H[i,j])*(abs(Y[i,k])+sum_l abs(H[i,l]*W[l,k])).
/// Tolerances are prebound and capped; no condition-number multiplier is used.
pub fn validate_hcsn_hybrid_v2(
    expected: &HcsnHybridBindingV2,
    evidence: &HcsnHybridEvidenceV2<'_>,
) -> Result<HcsnHybridValidationV2, HcsnHybridErrorV2> {
    let binding = expected.canonical_digest()?;
    let counts = expected.counts()?;
    let blobs = [
        evidence.training_source,
        evidence.solver_source,
        evidence.graph,
        evidence.parameter_layout,
        evidence.dataset,
        evidence.candidate,
        evidence.witness,
        evidence.receipt,
        evidence.handoff,
    ];
    let mut total = 0usize;
    for blob in blobs {
        total = total
            .checked_add(blob.len())
            .ok_or(HcsnHybridErrorV2::EvidenceLimit)?;
        if blob.is_empty() || blob.len() > MAX_BLOB || total > MAX_TOTAL {
            return Err(HcsnHybridErrorV2::EvidenceLimit);
        }
    }
    for (bytes, digest) in blobs[..5].iter().zip([
        expected.training_code_digest,
        expected.solver_code_digest,
        expected.graph_digest,
        expected.parameter_layout_digest,
        expected.dataset_digest,
    ]) {
        if Digest32::of_bytes(bytes) != digest {
            return Err(HcsnHybridErrorV2::SourceMismatch);
        }
    }
    let candidate_digest = Digest32::of_bytes(evidence.candidate);
    let witness_digest = Digest32::of_bytes(evidence.witness);
    let receipt_digest = Digest32::of_bytes(evidence.receipt);
    let handoff = [
        HANDOFF,
        binding.as_array(),
        candidate_digest.as_array(),
        witness_digest.as_array(),
        receipt_digest.as_array(),
    ]
    .concat();
    if evidence.handoff != handoff {
        return Err(HcsnHybridErrorV2::IdentityMismatch);
    }
    let candidate_header = [CANDIDATE, binding.as_array()].concat();
    let candidate = decode_values(&candidate_header, evidence.candidate, counts[0] + counts[1])?;
    let witness_header = [
        WITNESS,
        binding.as_array(),
        candidate_digest.as_array(),
        &u64::from(expected.optimizer_steps).to_be_bytes(),
        &u64::from(expected.logical_cells).to_be_bytes(),
    ]
    .concat();
    let witness = decode_values(&witness_header, evidence.witness, counts[2..].iter().sum())?;
    let y_bytes = &evidence.witness[evidence.witness.len() - counts[4] * 8..];
    if Digest32::of_bytes(y_bytes) != expected.target_matrix_digest {
        return Err(HcsnHybridErrorV2::TargetMismatch);
    }
    let w = &candidate[counts[0]..];
    let h = &witness[counts[2]..counts[2] + counts[3]];
    let y = &witness[counts[2] + counts[3]..];
    let (n, f, o) = (
        expected.training_rows as usize,
        expected.head_features as usize,
        expected.head_outputs as usize,
    );
    let mut normal: Vec<_> = w
        .iter()
        .map(|value| expected.ridge_lambda * value)
        .collect();
    let mut scale: Vec<_> = normal.iter().map(|value| value.abs()).collect();
    for row in 0..n {
        for output in 0..o {
            let mut prediction = 0.0;
            let mut magnitude = y[row * o + output].abs();
            for feature in 0..f {
                let term = h[row * f + feature] * w[feature * o + output];
                prediction += term;
                magnitude += term.abs();
            }
            let residual = prediction - y[row * o + output];
            if !residual.is_finite() || !magnitude.is_finite() {
                return Err(HcsnHybridErrorV2::NonFinite);
            }
            for feature in 0..f {
                normal[feature * o + output] += h[row * f + feature] * residual;
                scale[feature * o + output] += h[row * f + feature].abs() * magnitude;
            }
        }
    }
    let mut normal_residual_max = 0.0_f64;
    let mut residual_budget_ratio_max = 0.0_f64;
    for (residual, scale) in normal.iter().zip(scale) {
        let budget = expected.stationarity_atol + expected.stationarity_rtol * scale;
        if !residual.is_finite() || !scale.is_finite() || !budget.is_finite() {
            return Err(HcsnHybridErrorV2::NonFinite);
        }
        if residual.abs() > budget {
            return Err(HcsnHybridErrorV2::StationarityMismatch);
        }
        normal_residual_max = normal_residual_max.max(residual.abs());
        if budget > 0.0 {
            residual_budget_ratio_max = residual_budget_ratio_max.max(residual.abs() / budget);
        }
    }
    Ok(HcsnHybridValidationV2 {
        binding_digest: binding,
        candidate_digest,
        witness_digest,
        receipt_digest,
        independent_parameters: expected.independent_parameters,
        derived_parameters: counts[1] as u32,
        total_parameters: (counts[0] + counts[1]) as u32,
        normal_residual_max,
        residual_budget_ratio_max,
        posture: NonAuthorizingPosture::DENY_ALL,
    })
}

fn decode_values(header: &[u8], bytes: &[u8], count: usize) -> Result<Vec<f64>, HcsnHybridErrorV2> {
    let size = count
        .checked_mul(8)
        .and_then(|n| n.checked_add(header.len()))
        .ok_or(HcsnHybridErrorV2::InvalidWire)?;
    if bytes.len() != size || !bytes.starts_with(header) {
        return Err(HcsnHybridErrorV2::InvalidWire);
    }
    bytes[header.len()..]
        .as_chunks::<8>()
        .0
        .iter()
        .map(|chunk| {
            let mut raw = [0; 8];
            raw.copy_from_slice(chunk);
            let value = f64::from_bits(u64::from_be_bytes(raw));
            if !value.is_finite() {
                return Err(HcsnHybridErrorV2::NonFinite);
            }
            if value == 0.0 && value.is_sign_negative() {
                return Err(HcsnHybridErrorV2::InvalidWire);
            }
            Ok(value)
        })
        .collect()
}

#[cfg(test)]
#[path = "hcsn_hybrid_tests.rs"]
mod tests;
