//! Construct direct-pair task inputs only from the configured native Replay owner.

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence_eval::DirectPairMemoryTaskSourceV1;
use codex_hepta_types::StableId;

use super::AgentdSharedReplayHostV1;
use super::SharedTerminalCellError;

impl AgentdSharedReplayHostV1 {
    pub(crate) async fn direct_pair_task_source(
        &self,
        task_id: StableId,
        policy_id: &Sha256Digest,
    ) -> Result<DirectPairMemoryTaskSourceV1, SharedTerminalCellError> {
        let original_use = self.read_source(policy_id).await?;
        Ok(DirectPairMemoryTaskSourceV1 {
            task_id,
            owner: std::sync::Arc::clone(&self.source),
            original_use,
        })
    }
}
