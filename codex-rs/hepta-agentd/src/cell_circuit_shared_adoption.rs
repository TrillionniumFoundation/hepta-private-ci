//! Resolved shared observation does not grant every member a current lease.

use super::*;
use codex_hepta_automation::CircuitActivationCompletionV2;
use codex_hepta_automation::CircuitDecisionReceiptV2;
use codex_hepta_automation::CircuitDefinitionV2;
use codex_hepta_automation::CircuitSharedComputationRecordV2;

#[allow(clippy::too_many_arguments)]
pub(super) async fn adopt(
    state: &AgentdState,
    store: &AutomationStore,
    cancellation: &CancellationToken,
    binding: &CellActionHeadBatchBindingV1,
    plans: &[CellCircuitRoutePlanV1],
    requests: &[CellCircuitAdvanceRequestV1],
    definitions: &[CircuitDefinitionV2],
    record: &CircuitSharedComputationRecordV2,
    evidence: &SharedAttempt,
) -> Vec<Result<CircuitAdvanceV2, CellCircuitErrorV1>> {
    let mut results = Vec::with_capacity(requests.len());
    for (index, ((request, plan), definition)) in
        requests.iter().zip(plans).zip(definitions).enumerate()
    {
        let result = async {
            let mut selected = plan.abstain_edge_id.clone();
            if let Some(success) = evidence
                .members
                .get(index)
                .and_then(|m| m.success.as_ref())
                .filter(|s| !s.abstain)
            {
                let mut best = 0;
                for i in 1..success.action_logits_q24.len() {
                    if success.action_logits_q24[i] > success.action_logits_q24[best] {
                        best = i;
                    }
                }
                selected = plan.action_edge_ids[best].clone();
            }
            let member_receipt = record.members[index]
                .computation
                .response_digest
                .clone()
                .ok_or(CellCircuitErrorV1::Invalid(
                    "shared member reference digest missing",
                ))?;
            let candidates = serde_json::to_vec(
                &binding.heads[index]
                    .spec
                    .candidate_ids
                    .iter()
                    .map(|id| id.as_str())
                    .collect::<Vec<_>>(),
            )
            .map_err(|_| CellCircuitErrorV1::Invalid("shared candidate encoding"))?;
            let decision = CircuitDecisionReceiptV2 {
                candidate_set_digest: Sha256Digest::for_bytes(&candidates),
                policy_digest: definition.route_policy_digest.clone(),
                model_receipt_digest: member_receipt.clone(),
                selected_edge_id: selected.clone(),
                propensity_micros: None,
            };
            let completion = CircuitActivationCompletionV2 {
                completion_id: format!("shared-cell-circuit:{}", member_receipt.as_str()),
                output_digest: member_receipt.clone(),
                receipt_digest: member_receipt,
                selected_edge_id: Some(selected),
                decision_receipt: Some(decision),
                join_receipts: Vec::new(),
                child_run_id: None,
                effect_step_id: None,
            };
            require_ready(state, cancellation)?;
            Ok(store
                .complete_circuit_activation_v2(
                    &request.run_id,
                    request.activation_id,
                    &request.fence,
                    &completion,
                    now_ms()?,
                )
                .await?)
        }
        .await;
        results.push(result);
    }
    results
}
