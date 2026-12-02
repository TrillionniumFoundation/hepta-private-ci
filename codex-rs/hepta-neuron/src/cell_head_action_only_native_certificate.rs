//! Numerical gap for successful native Q24 action heads on the same data.
//! This is training-set replay, never holdout quality, remote execution proof,
//! teacher/source authentication, adoption authority or useful-work credit.

use super::CellHeadActionOnlyCertificateV1;
use super::CellHeadActionOnlyStatisticsV1;
use super::core;
use super::core::StatisticsObjective;
use crate::CellHeadArtifactV1;
use crate::CellHeadFitSampleV1;
use crate::CellHeadRidgeError;
use crate::CellHeadRidgeGapUpperBoundV1;
use crate::SharedFeatureBatchV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::time::Instant;

pub const CELL_HEAD_ACTION_ONLY_NATIVE_CERTIFICATE_PROFILE_V1: &str =
    "cell-head-action-only-native-q24-valid-domain-gap-v1";
const Q: u128 = 1 << 24;

/// Recompute against trusted statistics and genuine owner-produced batches.
/// Public result fields describe a local calculation, not wire admission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadActionOnlyNativeCertificateV1 {
    pub profile: &'static str,
    pub affine: CellHeadActionOnlyCertificateV1,
    /// Ordered actual candidate executions on the original training inputs.
    pub native_replay_digest: Digest32,
    pub native_squared_error_q48: u128,
    pub affine_squared_error_q96: u128,
    /// max(0, native loss - affine loss), in exact Q96 units; prior cancels.
    pub candidate_loss_increase_q96: u128,
    /// Uniform bound on affine loss - native loss for valid Q24 comparators.
    pub comparator_rounding_allowance_q96: u128,
    /// Bounds J_native(C) - min J_native on the accepted parameter domain.
    pub native_gap_upper_bound: CellHeadRidgeGapUpperBoundV1,
    pub native_head_evaluations: u64,
    pub moment_products: u64,
    pub affine_replay_products: u64,
    /// Entire operation, including moment rebuild, hash and native evaluation;
    /// excludes the earlier encoder calls that produced its borrowed batches.
    pub certificate_elapsed_nanos: u128,
    pub authority: AuthorityPosture,
}

impl CellHeadActionOnlyStatisticsV1 {
    /// Rebuild the original moments, verify actual adjacent-generation feature
    /// equality, and execute the full candidate head. Failed range/binding or
    /// frozen-tail checks return no certificate. No raw vectors mint batches.
    ///
    /// Comparator domain: same fixed rows, one-hot action objective and prior,
    /// bounded Q24 parameters with frozen tail, and successful full native
    /// evaluation on every row. The candidate belongs to that nonempty domain.
    pub fn certify_native_gap(
        &self,
        candidate: &CellHeadArtifactV1,
        ridge_q24: u64,
        parent_samples: &[CellHeadFitSampleV1],
        candidate_batches: &[SharedFeatureBatchV1],
    ) -> Result<CellHeadActionOnlyNativeCertificateV1, CellHeadRidgeError> {
        let started = Instant::now();
        if parent_samples.len() != self.rows.len()
            || candidate_batches.len() != parent_samples.len()
        {
            return Err(CellHeadRidgeError::Samples);
        }
        let rebuilt = core::accumulate(
            &self.parent,
            parent_samples,
            StatisticsObjective::ActionOnlyOneHot {
                context_digest: self.context_digest,
            },
        )?;
        if rebuilt.rows != self.rows
            || rebuilt.gram_q48 != self.gram_q48
            || rebuilt.rhs_q48 != self.rhs_q48
        {
            return Err(CellHeadRidgeError::Binding);
        }
        let affine = self.certify_affine_gap(candidate, ridge_q24)?;
        let head = candidate.head();
        let d = head.input_width();
        let k = head.action_width();
        let mut native_squared_error_q48 = 0_u128;
        let mut affine_squared_error_q96 = 0_u128;
        let mut comparator_rounding_allowance_q96 = 0_u128;
        let mut native_replay_digest = Digest32::of_parts(&[
            CELL_HEAD_ACTION_ONLY_NATIVE_CERTIFICATE_PROFILE_V1.as_bytes(),
            affine.statistics_digest.as_array(),
            affine.candidate_head_digest.as_array(),
            &ridge_q24.to_be_bytes(),
        ]);
        for (sample, batch) in parent_samples.iter().zip(candidate_batches) {
            if sample.features.input_digest() != batch.input_digest()
                || sample.features.feature_digest() != batch.feature_digest()
                || sample.features.feature_vector_q24() != batch.feature_vector_q24()
            {
                return Err(CellHeadRidgeError::Binding);
            }
            // The native API checks actual owner/cell/encoder/generation/width,
            // all output ranges and uncertainty, including the frozen tail.
            let output = head.evaluate(batch).map_err(CellHeadRidgeError::Head)?;
            let features = batch.feature_vector_q24();
            let lattice_bits = features.iter().fold(24, |bits, value| {
                bits.min(value.unsigned_abs().trailing_zeros())
            });
            let remainder = Q - (1_u128 << lattice_bits);
            // e_i=(Q-g_i)/Q^2 and B_i=(16k+2)e_i+k*e_i^2.
            let allowance = ((16 * k + 2) as u128)
                .checked_mul(remainder)
                .and_then(|v| v.checked_mul(Q * Q))
                .and_then(|v| v.checked_add((k as u128) * remainder * remainder))
                .ok_or(CellHeadRidgeError::Numerical)?;
            comparator_rounding_allowance_q96 = comparator_rounding_allowance_q96
                .checked_add(allowance)
                .ok_or(CellHeadRidgeError::Numerical)?;
            for (row, (&predicted, &target)) in output
                .action_logits_q24
                .iter()
                .zip(&sample.targets_q24)
                .enumerate()
            {
                let error = (i128::from(predicted) - i128::from(target)).unsigned_abs();
                native_squared_error_q48 = error
                    .checked_mul(error)
                    .and_then(|v| native_squared_error_q48.checked_add(v))
                    .ok_or(CellHeadRidgeError::Numerical)?;
                let mut accumulator = i128::from(head.bias_q24()[row]) * Q as i128;
                for (&weight, &feature) in head.weights_q24()[row * d..(row + 1) * d]
                    .iter()
                    .zip(features)
                {
                    accumulator = i128::from(weight)
                        .checked_mul(i128::from(feature))
                        .and_then(|v| accumulator.checked_add(v))
                        .ok_or(CellHeadRidgeError::Numerical)?;
                }
                let error = accumulator
                    .checked_sub(i128::from(target) * Q as i128)
                    .ok_or(CellHeadRidgeError::Numerical)?
                    .unsigned_abs();
                affine_squared_error_q96 = error
                    .checked_mul(error)
                    .and_then(|v| affine_squared_error_q96.checked_add(v))
                    .ok_or(CellHeadRidgeError::Numerical)?;
            }
            native_replay_digest = Digest32::of_parts(&[
                native_replay_digest.as_array(),
                sample.row_id.as_array(),
                output.action_digest.as_array(),
            ]);
        }
        let candidate_loss_increase_q96 = native_squared_error_q48
            .checked_mul(Q * Q)
            .ok_or(CellHeadRidgeError::Numerical)?
            .saturating_sub(affine_squared_error_q96);
        let allowance = candidate_loss_increase_q96
            .checked_add(comparator_rounding_allowance_q96)
            .ok_or(CellHeadRidgeError::Numerical)?;
        let native_gap_upper_bound = affine.gap_upper_bound.add_q96(allowance)?;
        let n = parent_samples.len() as u64;
        Ok(CellHeadActionOnlyNativeCertificateV1 {
            profile: CELL_HEAD_ACTION_ONLY_NATIVE_CERTIFICATE_PROFILE_V1,
            affine,
            native_replay_digest,
            native_squared_error_q48,
            affine_squared_error_q96,
            candidate_loss_increase_q96,
            comparator_rounding_allowance_q96,
            native_gap_upper_bound,
            native_head_evaluations: n,
            moment_products: n * ((d + 1) * (d + 1 + k)) as u64,
            affine_replay_products: n * (d * k) as u64,
            certificate_elapsed_nanos: started.elapsed().as_nanos(),
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
