//! Project verified effect receipts without discarding reconciliation evidence.

use codex_hepta_automation::TaskFlowReconcileOutcome;
use codex_hepta_automation::TaskFlowStepObservation;
use codex_hepta_automation::TaskFlowStepReceipt;
use codex_hepta_automation::TaskFlowStepState;

use crate::AgentdError;
use crate::AutomationEffectObservation;
use crate::AutomationEffectSnapshot;

pub(super) fn effect_snapshot(
    receipt: TaskFlowStepReceipt,
) -> Result<AutomationEffectSnapshot, AgentdError> {
    // Reconstructed history retains its original unknown observation after a
    // later terminal reconciliation. The latest verified outcome determines
    // the wire state; the durable history and receipt digest stay unchanged.
    let observation = match (receipt.state, receipt.observation, receipt.final_outcome) {
        (TaskFlowStepState::Recorded, Some(TaskFlowStepObservation::Succeeded), None)
        | (
            TaskFlowStepState::Reconciled,
            Some(TaskFlowStepObservation::Indeterminate),
            Some(TaskFlowReconcileOutcome::Succeeded),
        ) => AutomationEffectObservation::Succeeded,
        (TaskFlowStepState::Recorded, Some(TaskFlowStepObservation::Failed), None)
        | (
            TaskFlowStepState::Reconciled,
            Some(TaskFlowStepObservation::Indeterminate),
            Some(TaskFlowReconcileOutcome::Failed),
        ) => AutomationEffectObservation::Failed,
        (TaskFlowStepState::Recorded, Some(TaskFlowStepObservation::Indeterminate), None) => {
            AutomationEffectObservation::Indeterminate
        }
        _ => {
            return Err(AgentdError::Protocol(
                "automation effect receipt has inconsistent observation and reconciliation"
                    .to_string(),
            ));
        }
    };
    Ok(AutomationEffectSnapshot {
        run_id: receipt.run_id,
        step_id: receipt.step_id,
        attempt: receipt.attempt,
        event_seq: receipt.event_seq,
        receipt_digest: receipt.receipt_digest,
        observation,
    })
}
