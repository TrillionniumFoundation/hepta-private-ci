//! Bounded actual caller for current-owner direct-pair source capabilities.

use std::collections::BTreeSet;
use std::sync::Arc;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence_eval::DirectPairMemoryHostV1;
use codex_hepta_intelligence_eval::DirectPairTrustOwnerV1;
use codex_hepta_types::StableId;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalRuntimeOwnerV1;
use crate::AgentdDirectPairMemoryHostV1;
use crate::AgentdDirectPairTrustOwnerV1;
use crate::AgentdState;
use crate::SharedTerminalRuntimeErrorV1;

/// Select an existing owner-issued Replay policy. This request grants nothing
/// and contains no trust digest, current=true field, signer, or raw source bytes.
pub struct AgentdDirectPairTaskRequestV1 {
    pub task_id: StableId,
    pub policy_id: Sha256Digest,
}

pub(super) fn validate_tasks(
    tasks: &[AgentdDirectPairTaskRequestV1],
) -> Result<(), SharedTerminalRuntimeErrorV1> {
    if !(1..=255).contains(&tasks.len()) {
        return Err(SharedTerminalRuntimeErrorV1::Binding(
            "direct pair source cohort bound",
        ));
    }
    let mut ids = BTreeSet::new();
    let mut policies = BTreeSet::new();
    for task in tasks {
        if !ids.insert(task.task_id.clone()) || !policies.insert(task.policy_id.as_str()) {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "duplicate direct pair source/task",
            ));
        }
    }
    Ok(())
}

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) async fn open_direct_pair_host(
        &self,
        tasks: Vec<AgentdDirectPairTaskRequestV1>,
        state: &Arc<AgentdState>,
        cancellation: &CancellationToken,
    ) -> Result<AgentdDirectPairMemoryHostV1, SharedTerminalRuntimeErrorV1> {
        validate_tasks(&tasks)?;
        Self::require_admission(state, cancellation)?;
        self.require_identity(state.identity())?;
        let trust = AgentdDirectPairTrustOwnerV1::from_running_runtime(
            state,
            &self.learning,
            Arc::downgrade(&self.direct_pair_lifetime),
            cancellation,
        )?;
        let mut sources = Vec::with_capacity(tasks.len());
        for task in tasks {
            trust.with_current_trust(|_, _| Ok(()))?;
            sources.push(
                self.replay
                    .direct_pair_task_source(task.task_id, &task.policy_id)
                    .await?,
            );
        }
        // This revalidates the exact original Memory uses and the selected
        // writer after the final await. The writer is never held across it.
        Ok(DirectPairMemoryHostV1::from_current_owner(sources, trust).await?)
    }
}
