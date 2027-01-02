use crate::CellAdapterContextV1;
use crate::CellRoleAdapterErrorV1;
use crate::CellRoleStepV1;
use crate::adapter_context::append_digest_field;
use crate::adapter_context::append_field;
use crate::adapter_context::step_receipt;
use codex_hepta_bellman_operator::WorldModelPredictionV1;
use codex_hepta_types::CellRoleContractErrorV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use std::cmp::Reverse;
use std::collections::BTreeSet;

/// Typed prediction result backed by the action-conditioned Bellman world
/// model. Only synthetic model output is admitted; predictions cannot become
/// factual outcomes by changing the public input's marker.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PredictorResultV1 {
    pub prediction_digest: Digest32,
    pub model_id: StableId,
    pub dataset_digest: Digest32,
    pub estimate_digest: Digest32,
    pub mean_outcome_raw_q32: i64,
    pub branch_count: u32,
    pub synthetic: bool,
}

pub struct PredictorAdapterV1;

impl PredictorAdapterV1 {
    pub const OWNER_MODULE: &'static str = "hepta-bellman-operator::WorldModel";

    pub fn adapt(
        context: &CellAdapterContextV1,
        prediction: &WorldModelPredictionV1,
    ) -> Result<CellRoleStepV1<PredictorResultV1>, CellRoleAdapterErrorV1> {
        if prediction.dataset_digest.is_zero() {
            return Err(CellRoleAdapterErrorV1::EmptyDigest("world-model dataset"));
        }
        if prediction.estimate_digest.is_zero() {
            return Err(CellRoleAdapterErrorV1::EmptyDigest("world-model estimate"));
        }
        if prediction.authority.grants_any() {
            return Err(CellRoleAdapterErrorV1::Contract(
                CellRoleContractErrorV1::AuthorityGrant,
            ));
        }
        if prediction.branches.is_empty() {
            return Err(CellRoleAdapterErrorV1::EmptyId("prediction branches"));
        }
        // WorldModelPredictionV1 has public fields. Recheck the producer's
        // structural contract before an owner can commit an Accepted receipt.
        // This does not authenticate the training data or recompute its estimate.
        if !prediction.synthetic {
            return Err(CellRoleAdapterErrorV1::InvalidPrediction(
                "synthetic marker",
            ));
        }
        if !(-FixedQ32::ONE.raw()..=FixedQ32::ONE.raw()).contains(&prediction.mean_outcome.raw()) {
            return Err(CellRoleAdapterErrorV1::InvalidPrediction("mean outcome"));
        }
        let branch_count = u32::try_from(prediction.branches.len())
            .map_err(|_| CellRoleAdapterErrorV1::InvalidPrediction("branch count"))?;
        // Keep the same per-estimate limits as the V1 tabular producer.
        if branch_count > 1_024 {
            return Err(CellRoleAdapterErrorV1::InvalidPrediction("branch count"));
        }
        let branch_count_bytes = branch_count.to_be_bytes();
        let mean_outcome = prediction.mean_outcome.raw().to_be_bytes();
        let synthetic = [u8::from(prediction.synthetic)];
        let mut prediction_bytes = b"hepta.cell-role.predictor-output.v1".to_vec();
        append_field(
            &mut prediction_bytes,
            prediction.model_id.as_str().as_bytes(),
        );
        append_digest_field(&mut prediction_bytes, prediction.dataset_digest);
        append_field(
            &mut prediction_bytes,
            prediction.state_id.as_str().as_bytes(),
        );
        append_field(
            &mut prediction_bytes,
            prediction.action_id.as_str().as_bytes(),
        );
        append_digest_field(&mut prediction_bytes, prediction.estimate_digest);
        append_field(&mut prediction_bytes, mean_outcome.as_slice());
        append_field(&mut prediction_bytes, synthetic.as_slice());
        append_field(&mut prediction_bytes, branch_count_bytes.as_slice());
        let mut next_states = BTreeSet::new();
        let mut probability_mass = 0_u64;
        let mut sample_count = 0_u64;
        for branch in &prediction.branches {
            if branch.next_state_id.as_str().is_empty() {
                return Err(CellRoleAdapterErrorV1::EmptyId("prediction branch"));
            }
            if branch.count == 0 {
                return Err(CellRoleAdapterErrorV1::InvalidPrediction("branch count"));
            }
            if !next_states.insert(&branch.next_state_id) {
                return Err(CellRoleAdapterErrorV1::InvalidPrediction(
                    "duplicate next state",
                ));
            }
            sample_count = sample_count
                .checked_add(u64::from(branch.count))
                .ok_or(CellRoleAdapterErrorV1::InvalidPrediction("sample count"))?;
            if sample_count > 65_536 {
                return Err(CellRoleAdapterErrorV1::InvalidPrediction("sample count"));
            }
            probability_mass = probability_mass
                .checked_add(branch.probability.raw())
                .ok_or(CellRoleAdapterErrorV1::InvalidPrediction(
                    "probability mass",
                ))?;
            let count = branch.count.to_be_bytes();
            let probability = branch.probability.raw().to_be_bytes();
            append_field(
                &mut prediction_bytes,
                branch.next_state_id.as_str().as_bytes(),
            );
            append_field(&mut prediction_bytes, count.as_slice());
            append_field(&mut prediction_bytes, probability.as_slice());
        }
        if probability_mass != ProbabilityQ32::ONE.raw() {
            return Err(CellRoleAdapterErrorV1::InvalidPrediction(
                "probability mass",
            ));
        }
        // Validate the producer's largest-remainder allocation, without
        // dividing, sorting, or producing a replacement distribution. The
        // priority uses StableId itself, so a valid row permutation is allowed.
        let denominator = u128::from(sample_count);
        let mut worst_allocated = None;
        let mut best_unallocated = None;
        for branch in &prediction.branches {
            let projected = u128::from(branch.probability.raw()) * denominator;
            let numerator = u128::from(branch.count) * u128::from(ProbabilityQ32::ONE.raw());
            if projected > numerator {
                let excess = projected - numerator;
                if excess >= denominator {
                    return Err(CellRoleAdapterErrorV1::InvalidPrediction(
                        "count probability",
                    ));
                }
                let key = (
                    (denominator - excess) as u64,
                    Reverse(&branch.next_state_id),
                );
                if worst_allocated.is_none_or(|prior| key < prior) {
                    worst_allocated = Some(key);
                }
            } else {
                let deficit = numerator - projected;
                if deficit >= denominator {
                    return Err(CellRoleAdapterErrorV1::InvalidPrediction(
                        "count probability",
                    ));
                }
                let key = (deficit as u64, Reverse(&branch.next_state_id));
                if best_unallocated.is_none_or(|prior| key > prior) {
                    best_unallocated = Some(key);
                }
            }
        }
        if worst_allocated
            .zip(best_unallocated)
            .is_some_and(|(allocated, unallocated)| allocated <= unallocated)
        {
            return Err(CellRoleAdapterErrorV1::InvalidPrediction(
                "count probability",
            ));
        }
        let prediction_digest = Digest32::of_bytes(&prediction_bytes);
        if prediction.model_id.as_str().is_empty()
            || prediction.state_id.as_str().is_empty()
            || prediction.action_id.as_str().is_empty()
        {
            return Err(CellRoleAdapterErrorV1::EmptyId("prediction"));
        }
        let result = PredictorResultV1 {
            prediction_digest,
            model_id: prediction.model_id.clone(),
            dataset_digest: prediction.dataset_digest,
            estimate_digest: prediction.estimate_digest,
            mean_outcome_raw_q32: prediction.mean_outcome.raw(),
            branch_count,
            synthetic: prediction.synthetic,
        };
        let receipt = step_receipt(
            context,
            CellRoleV1::Predictor,
            context.state_predecessor_digest,
            result.prediction_digest,
            0,
            0,
            CellStepStatusV1::Accepted,
        )?;
        Ok(CellRoleStepV1 { result, receipt })
    }
}

#[cfg(test)]
#[path = "predictor_tests.rs"]
mod tests;
