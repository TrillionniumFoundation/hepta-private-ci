//! Explicit one-attempt persistence through the separately configured dev owner.
//! The returned value is a consistency-checked Agentd report, not an independent
//! database witness, a live owner grant, Verified Replay, or training authority.
use codex_hepta_agentd::AgentdClient;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::StableMemoryId;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Serialize;

use super::NativeObservedTurnV1;
use super::Result;
use super::wire;

#[path = "native_turn_remote_memory_wire.rs"]
mod receipt;

/// Data-only, safe-to-log metadata. The captured prompt and output are omitted.
#[derive(Debug, Serialize)]
pub struct NativeDevOwnerRecordReceiptV1 {
    pub profile: &'static str,
    pub owner_agent_id: AgentId,
    pub generation: u64,
    pub observation_digest: String,
    pub record_sha256: Sha256Digest,
    pub memory_id: StableMemoryId,
    pub memory_revision: u64,
    pub mutation_receipt_sha256: Sha256Digest,
    pub reported_memory_state_sha256: Sha256Digest,
}

/// No JSON constructor or Replay conversion. The actual local observation is
/// retained alongside the reported receipt; it does not upgrade Provisional data.
pub struct NativeDevOwnerStoredTurnV1 {
    observation: NativeObservedTurnV1,
    metadata: NativeDevOwnerRecordReceiptV1,
    _complete_receipt: receipt::Stored,
}

impl NativeDevOwnerStoredTurnV1 {
    pub fn receipt(&self) -> &NativeDevOwnerRecordReceiptV1 {
        &self.metadata
    }
    pub fn observation_digest(&self) -> Digest32 {
        self.observation.digest()
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl NativeObservedTurnV1 {
    /// Consume one fresh local observation and make one mutating RPC attempt.
    /// A missing or invalid response can follow a commit. Never repeat this
    /// operation automatically, reconstruct a live value from JSON, or rerun the model.
    pub async fn remember_with_dev_owner(
        self,
        client: &AgentdClient,
    ) -> Result<NativeDevOwnerStoredTurnV1> {
        let document = wire::document(&self)?;
        // Agentd keeps the original 65,536-byte whole-frame bound. Its current
        // response metadata has a 6,265-byte upper bound under the dev lease's
        // 128-byte limit; reserve 8,192 bytes including the terminating newline.
        if serde_json::to_vec(&document)?.len() > 57_344 {
            return Err("native record exceeds the dev owner response frame budget".into());
        }
        let response = client
            .remember_dev_native_record(document.clone())
            .await
            .map_err(|_| "dev owner persistence outcome unknown; do not repeat this write")?;
        let complete = receipt::checked(response, &self, &document).map_err(|_| {
            "dev owner receipt did not confirm persistence; outcome unknown; do not repeat this write"
        })?;
        let memory_id = complete.mutation.write.memory["id"]["memory_id"]
            .as_str()
            .ok_or("dev owner receipt is missing the checked Memory identity")?;
        let metadata = NativeDevOwnerRecordReceiptV1 {
            profile: "hepta.native.dev-owner-stored-record-receipt.v1",
            owner_agent_id: self.owner().clone(),
            generation: self.generation(),
            observation_digest: self.digest().to_string(),
            record_sha256: complete.record_sha256.clone(),
            memory_id: StableMemoryId::parse(memory_id)?,
            memory_revision: 1,
            mutation_receipt_sha256: complete.mutation.receipt_sha256.clone(),
            reported_memory_state_sha256: complete.cut.state_digest.clone(),
        };
        Ok(NativeDevOwnerStoredTurnV1 {
            observation: self,
            metadata,
            _complete_receipt: complete,
        })
    }
}
