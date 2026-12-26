//! Explicit source-owner persistence and Cell-scoped Replay of native observations.
//!
//! This preserves the process-local capture capability. It does not collect user
//! consent, authorize a model update, produce semantic features or attest teacher
//! correctness. Callers must use the existing owner authorization path.

use codex_hepta_agentd::shared_dense_parameter_scope_v1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryRevisionRecord;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_memory::SourceDraft;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::NativeObservedTurnV1;
use super::Result;

#[path = "native_turn_record.rs"]
mod record;
#[path = "native_turn_remote_memory.rs"]
mod remote;
#[path = "native_turn_replay_wire.rs"]
mod wire;
pub use record::NativeTurnRecordDestinationV1;
pub use record::NativeTurnRecordReceiptV1;
pub use remote::NativeDevOwnerRecordReceiptV1;
pub use remote::NativeDevOwnerStoredTurnV1;

/// An exact saved Memory revision together with its private capture provenance.
/// Plain JSON and a separately authored Memory cannot construct this capability.
#[derive(Clone, Debug)]
pub struct NativeStoredTurnV1 {
    observation: NativeObservedTurnV1,
    memory: MemoryRevisionRecord,
}

/// A current, explicit Replay use for one consumer workspace and dense Cell.
/// Holding this value does not make its grant permanently live.
#[derive(Clone, Debug)]
pub struct NativeTurnReplayInputV1 {
    observation: NativeObservedTurnV1,
    source: SharedExperienceUseV1,
    cell_id: StableId,
    binding_digest: Digest32,
}

impl NativeObservedTurnV1 {
    /// Save only after an explicit source-owner action. No sharing grant is
    /// created. Unsupported context and the complete serialized byte bound are
    /// checked before any append; a partial source append grants no access.
    pub async fn save_for_replay(
        &self,
        store: &CognitiveStore,
        owner: &CognitiveAccess,
        saved_at_unix_seconds: i64,
    ) -> Result<NativeStoredTurnV1> {
        if store.owner_agent_id() != self.owner()
            || owner.agent_id() != self.owner()
            || owner.workspace_sha256().is_some()
            || saved_at_unix_seconds <= 0
        {
            return Err("native turn Replay source owner or save clock".into());
        }
        // The original v1 document covers only the three native payloads. A
        // current Replay read returns the retained object, so newer private
        // projections must not travel under a grant for that older document.
        // Keep this exhaustive: future retained fields require an explicit
        // profile decision rather than silently widening the old read surface.
        let Self {
            owner: _,
            generation: _,
            binding: _,
            request_payload: _,
            terminal_payload: _,
            output_payload: _,
            teacher_profile_digest,
            teacher_answer,
            passive_answer,
            plain_without_cognitive_context: _,
            final_answer,
            digest: _,
        } = self;
        if teacher_profile_digest.is_some()
            || teacher_answer.is_some()
            || passive_answer.is_some()
            || final_answer.is_ok()
        {
            return Err("native turn v1 Replay cannot expose unrepresented projections".into());
        }
        let content = wire::document(self)?;
        let key = format!("native-turn:{}", self.digest());
        let citation = store
            .append_source(
                owner,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::PersistedToolResult,
                    event_key: key.clone(),
                    content: content.as_bytes().to_vec(),
                    observed_at_unix_seconds: saved_at_unix_seconds,
                },
            )
            .await?;
        let memory = store
            .remember_memory(
                owner,
                &MemoryDraft {
                    stable_key: key,
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content,
                        // Verification concerns the observed record, not whether
                        // its provider response is a correct training target.
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: saved_at_unix_seconds,
                        valid_to_unix_seconds: None,
                        citations: vec![citation],
                    },
                },
            )
            .await?;
        Ok(NativeStoredTurnV1 {
            observation: self.clone(),
            memory,
        })
    }
}

impl NativeStoredTurnV1 {
    pub fn memory(&self) -> &MemoryRevisionRecord {
        &self.memory
    }

    pub fn observation_digest(&self) -> Digest32 {
        self.observation.digest()
    }

    /// Admit an already granted Replay policy for exactly this consumer and
    /// dense Cell. Recall or another source revision cannot substitute for it.
    pub async fn admit_replay(
        &self,
        store: &CognitiveStore,
        consumer: &FederationConsumerAccess,
        policy_id: &Sha256Digest,
        cell_id: &StableId,
    ) -> Result<NativeTurnReplayInputV1> {
        if store.owner_agent_id() != self.observation.owner() {
            return Err("native turn Replay source owner".into());
        }
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope: shared_dense_parameter_scope_v1(cell_id),
            artifact_consumer: consumer.agent_id().clone(),
        };
        let source = store
            .read_shared_experience(consumer, policy_id, &purpose)
            .await?;
        if source.owner_id() != self.observation.owner()
            || source.memory() != &self.memory
            || source.memory().content != wire::document(&self.observation)?
        {
            return Err("native turn Replay exact captured Memory revision".into());
        }
        let binding_digest = Digest32::of_parts(&[
            b"hepta.native.turn-cell-replay.v1",
            self.observation.digest().as_array(),
            source.source_support_digest().as_str().as_bytes(),
            source.policy_id().as_str().as_bytes(),
            &source.policy_revision().to_be_bytes(),
            cell_id.as_str().as_bytes(),
        ]);
        store.revalidate_shared_experience(&source).await?;
        Ok(NativeTurnReplayInputV1 {
            observation: self.observation.clone(),
            source,
            cell_id: cell_id.clone(),
            binding_digest,
        })
    }
}

impl NativeTurnReplayInputV1 {
    pub fn cell_id(&self) -> &StableId {
        &self.cell_id
    }

    pub fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }

    pub fn source_support_digest(&self) -> Sha256Digest {
        self.source.source_support_digest()
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// Revalidate the current owner, policy revision and Memory before reading.
    /// Later consumers must revalidate again immediately before use. Previously
    /// exported bytes or Arc clones cannot be recalled by grant revocation.
    pub async fn read_observation(&self, store: &CognitiveStore) -> Result<NativeObservedTurnV1> {
        store.revalidate_shared_experience(&self.source).await?;
        Ok(self.observation.clone())
    }
}
