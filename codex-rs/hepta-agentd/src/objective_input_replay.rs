//! Explicit owner save and purpose-bound sharing of actual typed input captures.
//!
//! This path preserves the original in-process observation capability. Reading a
//! JSON document alone cannot construct it. It authenticates historical objective
//! input, not adapter truth, a full trace, an embedding or successful execution.
//! Exported bytes cannot be recalled; consumers must revalidate before later use.

use std::io::Write;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::CognitiveStoreError;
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
use serde::Serialize;

use crate::AgentdObservedObjectiveInputV1;

const MAX_MEMORY_BYTES: usize = 64 * 1024;

#[derive(Debug, thiserror::Error)]
pub enum ObjectiveInputReplayErrorV1 {
    #[error("objective input replay store: {0}")]
    Store(#[from] CognitiveStoreError),
    #[error("objective input replay binding: {0}")]
    Binding(&'static str),
    #[error("objective input replay exceeds the 64 KiB Memory document bound")]
    MemoryBound,
    #[error("objective input replay encoding: {0}")]
    Encoding(#[from] serde_json::Error),
}

/// A locally retained provenance capability plus its exact saved Memory revision.
/// No wire constructor exists. Saving does not grant Recall or Replay.
#[derive(Clone, Debug)]
pub struct AgentdStoredObjectiveInputV1 {
    observation: AgentdObservedObjectiveInputV1,
    memory: MemoryRevisionRecord,
}

/// Purpose-bound current source use. Later reads revalidate the actual source
/// owner; an earlier exported observation remains readable by its recipient.
#[derive(Clone, Debug)]
pub struct AgentdObjectiveReplayInputV1 {
    observation: AgentdObservedObjectiveInputV1,
    source: SharedExperienceUseV1,
    binding_digest: Digest32,
}

impl AgentdObservedObjectiveInputV1 {
    /// Call only through an explicit source-owner save action. This is separate
    /// from ordinary ObjectiveStart, and an oversized export does not change it.
    /// Memory creation is create-only; a partial source append grants no access.
    pub async fn save_for_replay(
        &self,
        store: &CognitiveStore,
        owner: &CognitiveAccess,
        saved_at_unix_seconds: i64,
    ) -> Result<AgentdStoredObjectiveInputV1, ObjectiveInputReplayErrorV1> {
        if store.owner_agent_id() != self.owner() || owner.agent_id() != self.owner()
            || owner.workspace_sha256().is_some() || saved_at_unix_seconds <= 0
        {
            return Err(ObjectiveInputReplayErrorV1::Binding("source owner or save clock"));
        }
        // Complete bounded serialization precedes every persistent mutation.
        let content = document(self)?;
        let key = format!("objective-input:{}", self.observation_digest());
        let citation = store.append_source(owner, &SourceDraft {
            scope: CognitiveScope::AgentPrivate,
            kind: LedgerSourceKind::PersistedToolResult,
            event_key: key.clone(),
            content: content.as_bytes().to_vec(),
            observed_at_unix_seconds: saved_at_unix_seconds,
        }).await?;
        let memory = store.remember_memory(owner, &MemoryDraft {
            stable_key: key,
            revision: MemoryRevisionDraft {
                scope: CognitiveScope::AgentPrivate,
                content,
                verification: MemoryVerification::Verified,
                lifecycle: MemoryLifecycleState::Active,
                valid_from_unix_seconds: saved_at_unix_seconds,
                valid_to_unix_seconds: None,
                citations: vec![citation],
            },
        }).await?;
        Ok(AgentdStoredObjectiveInputV1 { observation: self.clone(), memory })
    }
}

impl AgentdStoredObjectiveInputV1 {
    pub fn memory(&self) -> &MemoryRevisionRecord { &self.memory }
    pub fn observation_digest(&self) -> Digest32 { self.observation.observation_digest() }

    /// An existing explicit Replay grant is required. This is input read
    /// permission only; the actual trainer must also enforce its model/Cell scope.
    pub async fn admit_replay(
        &self,
        store: &CognitiveStore,
        consumer: &FederationConsumerAccess,
        policy_id: &Sha256Digest,
        purpose: &SharedExperiencePurposeV1,
    ) -> Result<AgentdObjectiveReplayInputV1, ObjectiveInputReplayErrorV1> {
        if store.owner_agent_id() != self.observation.owner()
            || !matches!(purpose, SharedExperiencePurposeV1::Replay { artifact_consumer, .. }
                if artifact_consumer == consumer.agent_id())
        {
            return Err(ObjectiveInputReplayErrorV1::Binding("Replay consumer or source owner"));
        }
        let source = store.read_shared_experience(consumer, policy_id, purpose).await?;
        if source.owner_id() != self.observation.owner() || source.memory() != &self.memory
            || source.memory().content != document(&self.observation)?
        {
            return Err(ObjectiveInputReplayErrorV1::Binding("exact observation Memory"));
        }
        let binding_digest = Digest32::of_parts(&[
            b"hepta.agentd.objective-replay-input.v1",
            self.observation.observation_digest().as_array(),
            source.source_support_digest().as_str().as_bytes(),
            source.policy_id().as_str().as_bytes(), &source.policy_revision().to_be_bytes(),
        ]);
        store.revalidate_shared_experience(&source).await?;
        Ok(AgentdObjectiveReplayInputV1 { observation: self.observation.clone(), source, binding_digest })
    }
}

impl AgentdObjectiveReplayInputV1 {
    pub fn binding_digest(&self) -> Digest32 { self.binding_digest }
    pub fn source_support_digest(&self) -> Sha256Digest { self.source.source_support_digest() }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }

    /// No live signer authority is inferred from a historical capture. This
    /// checks current sharing permission; it does not re-authorize the old run.
    pub async fn read_observation(
        &self, store: &CognitiveStore,
    ) -> Result<AgentdObservedObjectiveInputV1, ObjectiveInputReplayErrorV1> {
        store.revalidate_shared_experience(&self.source).await?;
        Ok(self.observation.clone())
    }
}

#[derive(Serialize)]
struct Document<'a> {
    profile: &'static str,
    owner: &'a str,
    generation: u64,
    run_id: &'a str,
    publication_sequence: u64,
    record_digest: [u8; 32],
    chain_digest: [u8; 32],
    observation_digest: [u8; 32],
    signed_body_digest: [u8; 32],
    runtime_body_digest: [u8; 32],
    semantic_digest: [u8; 32],
    protocol_digest: [u8; 32],
    semantic_bytes: &'a [u8],
    protocol_bytes: &'a [u8],
}

fn document(observation: &AgentdObservedObjectiveInputV1) -> Result<String, ObjectiveInputReplayErrorV1> {
    let record = observation.record();
    if record.objective_semantic_bytes.len() + record.objective_function_v1_bytes.len() > MAX_MEMORY_BYTES {
        return Err(ObjectiveInputReplayErrorV1::MemoryBound);
    }
    let value = Document {
        profile: "hepta.agentd.observed-objective-memory.v1",
        owner: observation.owner().as_str(),
        generation: observation.generation(),
        run_id: record.snapshot.run_id.as_str(),
        publication_sequence: observation.publication_sequence(),
        record_digest: observation.record_digest().into_array(),
        chain_digest: observation.chain_digest().into_array(),
        observation_digest: observation.observation_digest().into_array(),
        signed_body_digest: record.authentication.signed_body_digest.into_array(),
        runtime_body_digest: record.runtime_body_digest.into_array(),
        semantic_digest: record.snapshot.objective_digest.into_array(),
        protocol_digest: record.objective_function_v1_digest.into_array(),
        semantic_bytes: &record.objective_semantic_bytes,
        protocol_bytes: &record.objective_function_v1_bytes,
    };
    let mut output = BoundedDocument { bytes: Vec::with_capacity(MAX_MEMORY_BYTES), exceeded: false };
    let result = serde_json::to_writer(&mut output, &value);
    if output.exceeded { return Err(ObjectiveInputReplayErrorV1::MemoryBound); }
    result?;
    String::from_utf8(output.bytes).map_err(|_| ObjectiveInputReplayErrorV1::Binding("UTF-8 document"))
}

struct BoundedDocument {
    bytes: Vec<u8>,
    exceeded: bool,
}

impl Write for BoundedDocument {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.len() > MAX_MEMORY_BYTES - self.bytes.len() {
            self.exceeded = true;
            return Err(std::io::Error::other("objective Memory bound"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }
    fn flush(&mut self) -> std::io::Result<()> { Ok(()) }
}
