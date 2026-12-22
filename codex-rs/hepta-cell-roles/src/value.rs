use codex_hepta_ndu::NduEvaluationReceiptV2;
use codex_hepta_types::StableId;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::Digest32;
use crate::CellAdapterContextV1;
use crate::CellRoleAdapterErrorV1;
use crate::CellRoleStepV1;
use crate::adapter_context::step_receipt;
use crate::adapter_context::digest_bytes;

fn digest_value_result(result: &ValueResultV1, base_digest: Digest32) -> Digest32 {
    let evaluated_count = result.evaluated_candidate_count.to_be_bytes();
    let rejected_count = result.rejected_candidate_count.to_be_bytes();
    let frontier_count = result.frontier_count.to_be_bytes();
    let advisory = result
        .advisory_recommendation
        .as_ref()
        .map_or(&[][..], |id| id.as_str().as_bytes());
    digest_bytes(
        b"hepta.cell-role.value-output.v1",
        &[
            result.evaluation_digest.as_array(),
            result.evaluation_policy_digest.as_array(),
            result.utility_profile_digest.as_array(),
            base_digest.as_array(),
            advisory,
            evaluated_count.as_slice(),
            rejected_count.as_slice(),
            frontier_count.as_slice(),
        ],
    )
}

/// Typed value/critic result backed by the policy-bound NDU evaluator.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ValueResultV1 {
    pub evaluation_digest: Digest32,
    pub evaluation_policy_digest: Digest32,
    pub utility_profile_digest: Digest32,
    pub advisory_recommendation: Option<StableId>,
    pub evaluated_candidate_count: u32,
    pub rejected_candidate_count: u32,
    pub frontier_count: u32,
}

pub struct ValueAdapterV1;

impl ValueAdapterV1 {
    pub const OWNER_MODULE: &'static str = "hepta-ndu::evaluate_candidates_with_policy";

    pub fn adapt(
        context: &CellAdapterContextV1,
        receipt: &NduEvaluationReceiptV2,
    ) -> Result<CellRoleStepV1<ValueResultV1>, CellRoleAdapterErrorV1> {
        let result = ValueResultV1 {
            evaluation_digest: receipt.evaluation_digest_v2,
            evaluation_policy_digest: receipt.evaluation_policy_digest,
            utility_profile_digest: receipt.base.utility_profile_digest,
            advisory_recommendation: receipt.base.advisory_recommendation.clone(),
            evaluated_candidate_count: u32::try_from(receipt.base.evaluated_candidates.len())
                .unwrap_or(u32::MAX),
            rejected_candidate_count: u32::try_from(receipt.base.rejected_candidates.len())
                .unwrap_or(u32::MAX),
            frontier_count: u32::try_from(receipt.base.pareto_frontier.len()).unwrap_or(u32::MAX),
        };
        for (label, digest) in [
            ("evaluation", result.evaluation_digest),
            ("evaluation policy", result.evaluation_policy_digest),
            ("utility profile", result.utility_profile_digest),
            ("base evaluation", receipt.base.evaluation_digest),
        ] {
            if digest.is_zero() {
                return Err(CellRoleAdapterErrorV1::EmptyDigest(label));
            }
        }
        let result_digest = digest_value_result(&result, receipt.base.evaluation_digest);
        let receipt_step = step_receipt(
            context,
            CellRoleV1::Value,
            context.state_predecessor_digest,
            result_digest,
            0,
            0,
            CellStepStatusV1::Accepted,
        )?;
        Ok(CellRoleStepV1 {
            result,
            receipt: receipt_step,
        })
    }
}

