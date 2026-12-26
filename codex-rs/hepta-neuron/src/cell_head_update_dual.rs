//! Explicit dual proposal plan and live-row adapter; no authority is conferred.

use super::*;
use crate::CELL_HEAD_ACTION_ONLY_DUAL_DATASET_V1;
use crate::CellActionHeadBindingV1;
use crate::CellHeadActionOnlyDualCostV1;
use crate::CellHeadActionOnlyDualPlanV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::cell_head_ridge::validate_samples_for_targets;

/// New plan, independent of the six-field legacy dataset plan. The second
/// integer pass is reserved for the durable owner's precommit certificate check.
/// A cold reopen repeats only that bounded check, never the floating-point fit.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualUpdatePlanV1 {
    pub numerical: CellHeadActionOnlyDualPlanV1,
    pub maximum_completion_verification_products: u64,
    pub maximum_retention_error_increase_q48: u128,
    pub maximum_retention_output_delta_q24: u64,
}

pub(crate) type PlanWire = (u64, (u128, i32), i64, [u64; 5], u64, u128, u64);

impl CellHeadDualUpdatePlanV1 {
    pub(crate) fn wire(&self) -> PlanWire {
        let p = &self.numerical;
        let b = &p.budget;
        (
            p.ridge_q24,
            (p.maximum_gap.mantissa(), p.maximum_gap.binary_exponent()),
            p.maximum_parameter_delta_q24,
            [
                b.maximum_fp_proposal_products,
                b.maximum_statistics_products,
                b.maximum_certificate_products,
                b.maximum_bound_squares,
                b.maximum_numerical_payload_bytes,
            ],
            self.maximum_completion_verification_products,
            self.maximum_retention_error_increase_q48,
            self.maximum_retention_output_delta_q24,
        )
    }

    pub(crate) fn cost(
        &self,
        n: usize,
        d: usize,
        k: usize,
    ) -> Result<CellHeadActionOnlyDualCostV1, CellExecutionError> {
        self.numerical
            .validate()
            .map_err(|_| CellExecutionError::InvalidInput)?;
        if self.maximum_retention_output_delta_q24 > 2 * MAX_CELL_HEAD_Q24_V1 as u64 {
            return Err(CellExecutionError::InvalidInput);
        }
        let c = CellHeadActionOnlyDualCostV1::for_shape(n, d, k)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let b = &self.numerical.budget;
        if c.fp_proposal_products > b.maximum_fp_proposal_products
            || c.statistics_products > b.maximum_statistics_products
            || c.certificate_products > b.maximum_certificate_products
            || c.bound_squares > b.maximum_bound_squares
            || c.numerical_payload_bytes > b.maximum_numerical_payload_bytes
            || verification_products(c) > self.maximum_completion_verification_products
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok(c)
    }
}

/// Separate integer products, including bound squares; not CPU time or fees.
pub(crate) fn verification_products(c: CellHeadActionOnlyDualCostV1) -> u64 {
    c.statistics_products + c.certificate_products + c.bound_squares
}

pub(crate) fn owner_bounds(
    c: CellHeadActionOnlyDualCostV1,
    retention: usize,
    d: usize,
    k: usize,
) -> (u64, u64) {
    // n<=31, retention<=256, d<=64, k<=16, (d+1)k<=1024 precede this call.
    // Retain the actual dual artifact while the ordinary codec and retention
    // evaluate a second copy. The existing 512KiB allowance remains separate.
    let retained_head = 8 * (k as u64 + 2) * (d as u64 + 1);
    (
        c.total_product_terms()
            + verification_products(c)
            + 2 * retention as u64 * (k as u64 + 2) * d as u64,
        524_288 + c.numerical_payload_bytes + retained_head,
    )
}

#[derive(Clone, Copy)]
pub(super) enum PlanRef<'a> {
    Legacy(&'a CellHeadUpdatePlanV1),
    Dual(&'a CellHeadDualUpdatePlanV1),
}

impl PlanRef<'_> {
    pub(super) fn retention_limits(self) -> (u128, u64) {
        match self {
            Self::Legacy(p) => (
                p.maximum_retention_error_increase_q48,
                p.maximum_retention_output_delta_q24,
            ),
            Self::Dual(p) => (
                p.maximum_retention_error_increase_q48,
                p.maximum_retention_output_delta_q24,
            ),
        }
    }
}

impl<'a> CellHeadUpdateLearnerV1<'a> {
    /// Real shared-owner rows, one exact dual plan, and the ordinary retention
    /// gate. The numerical recipe is required; legacy sparse bindings refuse.
    /// This constructor has no source-use or model-update authorization power.
    pub fn new_for_action_only_dual(
        binding: &CellActionHeadBindingV1,
        supervision: &CellActionHeadTrainingSpecV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadDualUpdatePlanV1,
    ) -> Result<Self, CellExecutionError> {
        let head = parent.head();
        let cost = plan.cost(data.training.len(), head.input_width(), head.action_width())?;
        if binding
            .input_recipe()
            .map_err(|_| CellExecutionError::IncompatibleBundle)?
            != CellActionHeadBindingV1::NUMERICAL_INPUT_RECIPE_V1
            || data.scope.cell_id != *head.cell_id()
            || data.scope.principal_digest.is_zero()
            || [
                data.source_frontier,
                data.source_receipt_digest,
                data.credit_profile_digest,
            ]
            .into_iter()
            .any(Digest32::is_zero)
            || !data.anchors.is_empty()
            || data.retention.is_empty()
            || data.retention.len() > 256
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let context = supervision.context_digest(
            binding,
            &data.scope,
            parent,
            TargetChannels::ActionOnlyOneHot,
        )?;
        validate_samples_for_targets(head, &data.training, TargetChannels::ActionOnlyOneHot)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        data::validate_retention(parent, data, TargetChannels::ActionOnlyOneHot)?;
        let mut parameters = Vec::new();
        for row in 0..head.action_width() {
            for column in 0..head.input_width() {
                parameters.push(
                    StableId::new(format!("head:row:{row}:weight:{column}"))
                        .map_err(|_| CellExecutionError::InvalidInput)?,
                );
            }
            parameters.push(
                StableId::new(format!("head:row:{row}:bias"))
                    .map_err(|_| CellExecutionError::InvalidInput)?,
            );
        }
        let training: Vec<_> = data
            .training
            .iter()
            .map(|s| {
                (
                    s.row_id.into_array(),
                    s.source_digest.into_array(),
                    s.features.encoder_digest().into_array(),
                    s.features.generation().get(),
                    s.features.input_digest().into_array(),
                    s.features.feature_digest().into_array(),
                    s.features.feature_vector_q24(),
                    &s.targets_q24,
                )
            })
            .collect();
        let retention: Vec<_> = data
            .retention
            .iter()
            .map(|s| {
                (
                    s.row_id.into_array(),
                    s.source_digest.into_array(),
                    s.parent_features.encoder_digest().into_array(),
                    [
                        s.parent_features.generation().get(),
                        s.candidate_features.generation().get(),
                    ],
                    s.parent_features.input_digest().into_array(),
                    s.parent_features.feature_digest().into_array(),
                    s.parent_features.feature_vector_q24(),
                    &s.targets_q24,
                )
            })
            .collect();
        let bytes = serde_json::to_vec(&(
            CELL_HEAD_ACTION_ONLY_DUAL_DATASET_V1,
            context.into_array(),
            binding.spec.artifact_digest.into_array(),
            data.scope.digest().into_array(),
            data.source_frontier.into_array(),
            data.source_receipt_digest.into_array(),
            data.credit_profile_digest.into_array(),
            plan.wire(),
            training,
            retention,
        ))
        .map_err(|_| CellExecutionError::InvalidInput)?;
        if bytes.len() > 1_048_576 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let (steps, working_bytes) = owner_bounds(
            cost,
            data.retention.len(),
            head.input_width(),
            head.action_width(),
        );
        Ok(Self {
            parent,
            data,
            plan: PlanRef::Dual(plan),
            target_channels: TargetChannels::ActionOnlyOneHot,
            statistics: None,
            source_retention: None,
            bundle: context,
            dataset_digest: Digest32::of_bytes(&bytes),
            dataset_bytes: bytes.len() as u64,
            admission_material: bytes,
            action_context: Some((binding.clone(), supervision.clone())),
            parameters,
            steps,
            working_bytes,
            attempt: None,
            artifact: None,
            dual_fit: None,
        })
    }
}
