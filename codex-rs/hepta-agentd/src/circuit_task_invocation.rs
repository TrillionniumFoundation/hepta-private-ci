//! Original ordinary task request/result interface extracted from state_circuit_task.rs.
//! Signed ingress and runtime lifecycle integration remain with the original Agentd owners.

use codex_hepta_learning_ledger::RunStartRecordV1;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::CircuitTaskReceiptV1;
use crate::CircuitTaskRequestV1;

/// Host-owned mapping and result consumer for one explicit execution profile.
/// The complete request must be stable across retry and owner restart. This
/// provider cannot submit work directly or manufacture a sealed result.
pub trait AgentdCircuitTaskInvocationProviderV1: Send + Sync {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<CircuitTaskRequestV1, AgentdError>;

    /// Durably publish the original result, idempotently by run/result identity.
    /// A failed ACK leaves the task committed; retry publishes the same verified
    /// receipt without another inference. This observation grants no reward,
    /// training, adoption, signing or external-effect authority.
    fn publish_result(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        receipt: &CircuitTaskReceiptV1,
    ) -> Result<(), AgentdError>;

    /// Learning is separate from durable task completion. Ordinary providers
    /// explicitly have no Q24 ledger capability. The selected original
    /// learning profile decides whether its own older stage contract applies.
    fn observe_learning(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
        _trace: &codex_hepta_automation::CircuitCommittedTraceV2,
    ) -> crate::CircuitTaskLearningReadinessV1 {
        crate::CircuitTaskLearningReadinessV1::NonLearning
    }
}
