//! Explicit source-owner Store and independently purpose-bound external Replay.
//! Saved JSON cannot recreate an original observed exchange or this capability.
use std::fmt;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::{CognitiveAccess, CognitiveScope, CognitiveStore, CognitiveStoreError,
    FederationConsumerAccess, LedgerSourceKind, MemoryDraft, MemoryLifecycleState,
    MemoryRevisionDraft, MemoryRevisionRecord, MemoryVerification, SharedExperiencePurposeV1,
    SharedExperienceUseV1, SourceDraft, SourceRevisionId};
use codex_hepta_types::{AuthorityPosture, Digest32};
use serde::Serialize;

use crate::ExternalObservedMcpTurnV1;
use crate::external_mcp_capture::bounded_external_mcp;

#[derive(Debug)]
pub enum ExternalMcpReplayErrorV1 {
    Store(CognitiveStoreError),
    /// Source appended; Memory acknowledgment absent. This is not a rollback.
    SourceAcknowledged { citation: SourceRevisionId, source: CognitiveStoreError },
    Binding(&'static str),
}
impl ExternalMcpReplayErrorV1 {
    pub fn acknowledged_source(&self) -> Option<&SourceRevisionId> {
        match self { Self::SourceAcknowledged { citation, .. } => Some(citation), _ => None }
    }
}
impl From<CognitiveStoreError> for ExternalMcpReplayErrorV1 {
    fn from(source: CognitiveStoreError) -> Self { Self::Store(source) }
}
impl fmt::Display for ExternalMcpReplayErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Store(source) => write!(f, "external MCP Replay source: {source}"),
            Self::SourceAcknowledged { source, .. } => write!(f, "external source appended; Memory ACK absent: {source}"),
            Self::Binding(reason) => f.write_str(reason),
        }
    }
}
impl std::error::Error for ExternalMcpReplayErrorV1 {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Store(source) | Self::SourceAcknowledged { source, .. } => Some(source),
            Self::Binding(_) => None,
        }
    }
}

#[derive(Clone, Debug)]
pub struct ExternalStoredMcpTurnV1 {
    observation: ExternalObservedMcpTurnV1,
    memory: MemoryRevisionRecord,
}
#[derive(Clone, Debug)]
pub struct ExternalReplayMcpTurnV1 {
    observation: ExternalObservedMcpTurnV1,
    source: SharedExperienceUseV1,
    binding: Digest32,
}

impl ExternalObservedMcpTurnV1 {
    /// Only an actual source-owner access can append this exact bounded source.
    /// No sharing grant or training/Cell authority is created.
    pub async fn save_for_replay(&self, store: &CognitiveStore, owner: &CognitiveAccess,
        saved_at_unix_seconds: i64) -> Result<ExternalStoredMcpTurnV1, ExternalMcpReplayErrorV1>
    {
        if store.owner_agent_id() != self.owner() || owner.agent_id() != self.owner()
            || owner.workspace_sha256().is_some() || saved_at_unix_seconds <= 0
        { return Err(ExternalMcpReplayErrorV1::Binding("external source Store owner/time")); }
        let content = document(self)?;
        let key = format!("external-mcp-turn:{}", self.digest());
        let citation = store.append_source(owner, &SourceDraft {
            scope: CognitiveScope::AgentPrivate, kind: LedgerSourceKind::PersistedToolResult,
            event_key: key.clone(), content: content.as_bytes().to_vec(), observed_at_unix_seconds: saved_at_unix_seconds,
        }).await?;
        let memory = store.remember_memory(owner, &MemoryDraft {
            stable_key: key, revision: MemoryRevisionDraft {
                scope: CognitiveScope::AgentPrivate, content,
                verification: MemoryVerification::Verified, lifecycle: MemoryLifecycleState::Active,
                valid_from_unix_seconds: saved_at_unix_seconds, valid_to_unix_seconds: None,
                citations: vec![citation.clone()],
            },
        }).await.map_err(|source| ExternalMcpReplayErrorV1::SourceAcknowledged { citation, source })?;
        Ok(ExternalStoredMcpTurnV1 { observation: self.clone(), memory })
    }
}

impl ExternalStoredMcpTurnV1 {
    pub fn memory(&self) -> &MemoryRevisionRecord { &self.memory }
    pub fn observation_digest(&self) -> Digest32 { self.observation.digest() }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }

    pub async fn admit_replay(&self, store: &CognitiveStore, consumer: &FederationConsumerAccess,
        policy_id: &Sha256Digest, purpose: &SharedExperiencePurposeV1)
        -> Result<ExternalReplayMcpTurnV1, ExternalMcpReplayErrorV1>
    {
        if store.owner_agent_id() != self.observation.owner()
            || !matches!(purpose, SharedExperiencePurposeV1::Replay { artifact_consumer, .. }
                if artifact_consumer == consumer.agent_id())
        { return Err(ExternalMcpReplayErrorV1::Binding("external original Replay owner/consumer/purpose")); }
        let source = store.read_shared_experience(consumer, policy_id, purpose).await?;
        if source.owner_id() != self.observation.owner() || source.memory() != &self.memory
            || source.memory().content != document(&self.observation)?
        { return Err(ExternalMcpReplayErrorV1::Binding("external exact original observed Memory revision")); }
        let binding = Digest32::of_parts(&[b"hepta.external.original-public-mcp-replay.v1\0",
            self.observation.digest().as_array(), source.source_support_digest().as_str().as_bytes(),
            source.policy_id().as_str().as_bytes(), &source.policy_revision().to_be_bytes()]);
        store.revalidate_shared_experience(&source).await?;
        Ok(ExternalReplayMcpTurnV1 { observation: self.observation.clone(), source, binding })
    }
}

impl ExternalReplayMcpTurnV1 {
    pub fn binding_digest(&self) -> Digest32 { self.binding }
    pub fn source_use(&self) -> &SharedExperienceUseV1 { &self.source }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
    pub async fn read_observation(&self, store: &CognitiveStore)
        -> Result<ExternalObservedMcpTurnV1, ExternalMcpReplayErrorV1>
    {
        if store.owner_agent_id() != self.observation.owner()
            || self.source.memory().content != document(&self.observation)?
        { return Err(ExternalMcpReplayErrorV1::Binding("external actual observation/revision source")); }
        store.revalidate_shared_experience(&self.source).await?;
        Ok(self.observation.clone())
    }
}

#[derive(Serialize)]
struct Document<'a> {
    schema: &'static str,
    // Digest32 remains authority-free and has no blanket Serde implementation.
    // Its existing Display/FromStr contract is exactly 64 lowercase hex digits.
    observation_digest: String,
    namespace: String,
    owner: &'a str,
    request_id: &'a str,
    thread_id: &'a str,
    turn_id: &'a str,
    server_version: &'a str,
    model: &'a str,
    provider: &'a str,
    server: &'a str,
    tool: &'a str,
    request_params_json: &'a str,
    public_lifecycle_json: &'a str,
    original_effect_receipt_json: &'a str,
}

fn document(observation: &ExternalObservedMcpTurnV1) -> Result<String, ExternalMcpReplayErrorV1> {
    let document = Document {
        schema: "hepta.external.public-mcp-replay-document.v1", observation_digest: observation.digest().to_string(),
        namespace: observation.namespace().to_string(), owner: observation.owner().as_str(), request_id: observation.request_id(),
        thread_id: observation.thread_id(), turn_id: observation.turn_id(), server_version: observation.server_version(),
        model: observation.model(), provider: observation.provider(), server: observation.server(), tool: observation.tool(),
        request_params_json: original_json(observation.request_payload())?,
        public_lifecycle_json: original_json(observation.public_projection())?,
        original_effect_receipt_json: original_json(observation.effect_receipt_payload())?,
    };
    let encoded = bounded_external_mcp(&document, /*maximum*/ 64 * 1024)
        .map_err(ExternalMcpReplayErrorV1::Binding)?;
    String::from_utf8(encoded).map_err(|_| ExternalMcpReplayErrorV1::Binding("external Replay JSON encoding"))
}

fn original_json(value: &[u8]) -> Result<&str, ExternalMcpReplayErrorV1> {
    std::str::from_utf8(value).map_err(|_| ExternalMcpReplayErrorV1::Binding("external original JSON bytes"))
}
