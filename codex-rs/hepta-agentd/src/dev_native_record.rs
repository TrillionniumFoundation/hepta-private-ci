//! Narrow persistence of an owner-approved record through the sealed writer.
//! This never deserializes a live turn, creates a Replay grant, or verifies a teacher.

use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveRecoveryAnchor;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::KgFactSetDraft;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::ProductionCognitiveMutation;
use codex_hepta_memory::ProductionCognitiveMutationReceiptV1;
use codex_hepta_memory::ProductionDurableWriter;
use codex_hepta_memory::SourceDraft;
use serde::Serialize;

use crate::dev_native_record_diagnostics::DevNativeRecordStage;

#[path = "dev_native_record_wire.rs"]
mod wire;

// No Clone or Deserialize: this prepared request is consumed by one attempt.
pub(crate) struct PreparedDevNativeRecordV1 {
    owner: AgentId,
    generation: u64,
    observation_digest: String,
    record_sha256: Sha256Digest,
    operation_digest: Sha256Digest,
    source: SourceDraft,
    draft: MemoryDraft,
}

#[derive(Serialize)]
pub(crate) struct DevNativeRecordStoredV1 {
    pub(crate) profile: &'static str,
    pub(crate) observation_digest: String,
    pub(crate) record_sha256: Sha256Digest,
    pub(crate) operation_digest: Sha256Digest,
    pub(crate) mutation: ProductionCognitiveMutationReceiptV1,
    pub(crate) cut: CognitiveRecoveryAnchor,
}

impl PreparedDevNativeRecordV1 {
    /// The caller supplies the actual Agentd identity, generation and clock.
    /// This is pure preparation, before the owner consumes a Begin request.
    pub(crate) fn prepare(
        record_json: String,
        owner: &AgentId,
        generation: u64,
        saved_at_unix_seconds: i64,
    ) -> anyhow::Result<Self> {
        anyhow::ensure!(saved_at_unix_seconds > 0, "native record save clock");
        let observation_digest = wire::validate(&record_json, owner, generation)?.to_string();
        let record_sha256 = Sha256Digest::for_bytes(record_json.as_bytes());
        let operation_digest = Sha256Digest::for_bytes(&serde_json::to_vec(&(
            "hepta.dev.native-record-memory-operation.v1",
            owner,
            generation,
            saved_at_unix_seconds,
            &record_sha256,
        ))?);
        let stable_key = format!("native-turn:{observation_digest}");
        Ok(Self {
            owner: owner.clone(),
            generation,
            observation_digest,
            record_sha256,
            operation_digest,
            source: SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: stable_key.clone(),
                content: record_json.as_bytes().to_vec(),
                observed_at_unix_seconds: saved_at_unix_seconds,
            },
            draft: MemoryDraft {
                stable_key,
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: record_json,
                    // The service has approved bytes, not a process-local live
                    // observation. This record is ineligible for Verified Replay.
                    verification: MemoryVerification::Provisional,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: saved_at_unix_seconds,
                    valid_to_unix_seconds: None,
                    citations: Vec::new(),
                },
            },
        })
    }

    pub(crate) fn operation_digest(&self) -> &Sha256Digest {
        &self.operation_digest
    }

    /// Call only while the private live verifier holds this exact owner Pending.
    /// The owning host serializes writes and must expose no ordinary mutation path.
    /// A read-side Arc is not a type-level read-only guarantee. These before/after
    /// cut checks do not fence an unrelated writer between transactions.
    /// Once this method is entered, an error never authorizes a repeated write:
    /// commit or response delivery can already have occurred. Keep Pending/UNKNOWN.
    pub(crate) async fn persist(
        self,
        writer: &Arc<ProductionDurableWriter>,
        expected_cut: &CognitiveRecoveryAnchor,
        pending_operation_digest: &Sha256Digest,
    ) -> Result<DevNativeRecordStoredV1, DevNativeRecordStage> {
        if writer.owner_agent_id() != &self.owner
            || writer.generation() != self.generation
            || pending_operation_digest != &self.operation_digest
            || expected_cut.owner_agent_id != self.owner
        {
            return Err(DevNativeRecordStage::BeforeMemoryBinding);
        }
        writer
            .verify_current_authority()
            .await
            .map_err(|_| DevNativeRecordStage::BeforeMemoryAuthority)?;
        if writer
            .recovery_anchor()
            .await
            .map_err(|_| DevNativeRecordStage::BeforeMemoryCutRead)?
            != *expected_cut
        {
            return Err(DevNativeRecordStage::BeforeMemoryCutMatch);
        }
        let facts = KgFactSetDraft::default();
        let expected_input = Sha256Digest::for_bytes(
            &serde_json::to_vec(&("remember", &self.source, (&self.draft, &facts)))
                .map_err(|_| DevNativeRecordStage::BeforeMemoryInputEncoding)?,
        );
        let production_mutation = writer
            .cognitive_mutation_capability()
            .map_err(|_| DevNativeRecordStage::BeforeMemoryCapability)?;
        let receipt = production_mutation
            .remember_with_kg(
                &CognitiveAccess::agent_private(self.owner.clone()),
                &self.source,
                &self.draft,
                &facts,
            )
            .await
            .map_err(|_| DevNativeRecordStage::MemoryCall)?;
        receipt
            .validate()
            .map_err(|_| DevNativeRecordStage::AfterMemoryReturnReceiptValidation)?;
        self.require_receipt(writer, &receipt, &expected_input)
            .map_err(|_| DevNativeRecordStage::AfterMemoryReturnReceiptBinding)?;
        let cut = writer
            .recovery_anchor()
            .await
            .map_err(|_| DevNativeRecordStage::AfterMemoryReturnCutRead)?;
        if cut.owner_agent_id != expected_cut.owner_agent_id
            || cut.profile != expected_cut.profile
            || cut.schema_digest != expected_cut.schema_digest
            || cut.state_digest == expected_cut.state_digest
        {
            return Err(DevNativeRecordStage::AfterMemoryReturnCutMatch);
        }
        writer
            .verify_current_authority()
            .await
            .map_err(|_| DevNativeRecordStage::AfterMemoryReturnAuthority)?;
        Ok(DevNativeRecordStoredV1 {
            profile: "hepta.dev.owner-approved-native-record.v1",
            observation_digest: self.observation_digest,
            record_sha256: self.record_sha256,
            operation_digest: self.operation_digest,
            mutation: receipt,
            cut,
        })
    }

    fn require_receipt(
        &self,
        writer: &ProductionDurableWriter,
        receipt: &ProductionCognitiveMutationReceiptV1,
        expected_input: &Sha256Digest,
    ) -> anyhow::Result<()> {
        let grant = writer.authority();
        let memory = &receipt.write.memory;
        anyhow::ensure!(
            receipt.mutation_kind == "remember"
                && receipt.expected_predecessor_revision.is_none()
                && receipt.input_payload_sha256 == *expected_input
                && receipt.source_content_sha256 == self.record_sha256
                && receipt.source_observed_at_unix_seconds == self.source.observed_at_unix_seconds
                && receipt.owner_agent_id == self.owner
                && receipt.authority_grant_digest == grant.grant_digest
                && receipt.authority_epoch == grant.authority_epoch
                && receipt.owner_epoch == grant.owner_epoch
                && receipt.lease_id == writer.lease_id()
                && receipt.generation == self.generation
                && !receipt.provenance_event_id.is_empty()
                && !receipt.provenance_outbox_id.is_empty()
                && !receipt.provenance_commit_event_id.is_empty()
                && receipt.write.source == self.source.expected_revision_id(&self.owner)
                && memory.id.memory_id == self.draft.expected_memory_id(&self.owner)
                && memory.id.revision == 1
                && memory.supersedes_revision.is_none()
                && memory.scope == CognitiveScope::AgentPrivate
                && memory.content == self.draft.revision.content
                && memory.content_sha256 == self.record_sha256
                && memory.verification == MemoryVerification::Provisional
                && memory.lifecycle == MemoryLifecycleState::Active
                && memory.valid_from_unix_seconds == self.source.observed_at_unix_seconds
                && memory.valid_to_unix_seconds.is_none()
                && memory.citations.as_slice() == std::slice::from_ref(&receipt.write.source)
                && receipt.write.projection.generation.get() > 0,
            "native record returned Memory or mutation receipt differs"
        );
        Ok(())
    }
}

#[cfg(test)]
#[path = "dev_native_record_tests.rs"]
mod tests;
