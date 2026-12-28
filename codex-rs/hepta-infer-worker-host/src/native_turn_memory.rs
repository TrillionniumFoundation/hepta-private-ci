//! Explicit bounded Memory persistence and current Replay use of a real native
//! observation. No ordinary driver installs this bridge or issues a share grant.
//! Cold reads return historical stored claims, never a new live observation.
//! V1 retains the original request/terminal/output profile. It cannot represent a
//! finite teacher profile, passive/final-item capabilities, or plain-input proof;
//! the existing typed plain replay API keeps those independent live bindings.

use std::error::Error as StdError;
use std::fmt;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::AgentId;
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
use codex_hepta_memory::MemoryRevisionId;
use codex_hepta_memory::MemoryRevisionRecord;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_memory::SourceDraft;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use super::NativeObservedTurnV1;

#[path = "native_turn_memory_document.rs"]
mod document;
use document::Document;

pub const MAX_NATIVE_MEMORY_DOCUMENT_BYTES_V1: usize = 64 * 1024;

#[derive(Debug)]
pub enum NativeTurnReplayErrorV1 {
    Store(CognitiveStoreError),
    Encoding(serde_json::Error),
    Binding(&'static str),
    MemoryBound,
}
impl fmt::Display for NativeTurnReplayErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Store(error) => write!(formatter, "native Memory store: {error}"),
            Self::Encoding(error) => write!(formatter, "native Memory encoding: {error}"),
            Self::Binding(reason) => write!(formatter, "native Memory binding: {reason}"),
            Self::MemoryBound => formatter.write_str("native Memory document exceeds 64 KiB"),
        }
    }
}
impl StdError for NativeTurnReplayErrorV1 {}
impl From<CognitiveStoreError> for NativeTurnReplayErrorV1 {
    fn from(error: CognitiveStoreError) -> Self {
        Self::Store(error)
    }
}
impl From<serde_json::Error> for NativeTurnReplayErrorV1 {
    fn from(error: serde_json::Error) -> Self {
        Self::Encoding(error)
    }
}

/// Exact owner-retained Memory content. No field or wire constructor is public.
/// A cold instance attests owner storage/citation consistency, not a new physical
/// execution. Even self-consistent owner-authored JSON cannot become live capture.
#[derive(Clone, Debug)]
pub struct NativeHistoricalTurnV1 {
    owner: AgentId,
    document: Document,
    memory: MemoryRevisionRecord,
}

/// Current purpose-bound read admission, not training/ModelUpdate authority.
/// Later exports must revalidate; withdrawal cannot erase already exported bytes.
#[derive(Clone, Debug)]
pub struct NativeReplayTurnV1 {
    stored: NativeHistoricalTurnV1,
    source: SharedExperienceUseV1,
    binding_digest: Digest32,
}

impl NativeObservedTurnV1 {
    /// The host must obtain an explicit source-owner save action. Captured request
    /// context may contain other sources; this API does not infer their consent.
    /// Two durable store steps are used; a partial source append grants no access.
    pub async fn save_historical_for_replay(
        &self,
        store: &CognitiveStore,
        owner: &CognitiveAccess,
        saved_at_unix_seconds: i64,
    ) -> Result<NativeHistoricalTurnV1, NativeTurnReplayErrorV1> {
        if store.owner_agent_id() != self.owner()
            || owner.agent_id() != self.owner()
            || owner.workspace_sha256().is_some()
            || saved_at_unix_seconds <= 0
        {
            return Err(NativeTurnReplayErrorV1::Binding(
                "source owner, scope or save clock",
            ));
        }
        let document = Document::from_observed(self)?;
        // The complete JSON, including three byte arrays and all metadata,
        // must fit before either persistent mutation. No truncation or fallback.
        let content = document.encode()?;
        let actual_owner = document.validate()?;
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
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: saved_at_unix_seconds,
                        valid_to_unix_seconds: None,
                        citations: vec![citation],
                    },
                },
            )
            .await?;
        Ok(NativeHistoricalTurnV1 {
            owner: actual_owner,
            document,
            memory,
        })
    }
}

impl NativeHistoricalTurnV1 {
    pub fn owner(&self) -> &AgentId {
        &self.owner
    }
    pub fn generation(&self) -> u64 {
        self.document.generation
    }
    pub fn observation_digest(&self) -> Digest32 {
        Digest32::from_array(self.document.observation_digest)
    }
    pub fn request_digest(&self) -> Digest32 {
        Digest32::from_array(self.document.request_digest)
    }
    pub fn request_payload(&self) -> &[u8] {
        &self.document.request_payload
    }
    pub fn terminal_payload(&self) -> &[u8] {
        &self.document.terminal_payload
    }
    pub fn output_payload(&self) -> &[u8] {
        &self.document.output_payload
    }
    pub fn memory(&self) -> &MemoryRevisionRecord {
        &self.memory
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// Explicit source-owner cold read from actual current Memory and citation
    /// rows. Reading bytes alone does not construct this object or a live capture.
    /// The store's own recovery guarantees apply; this adds no rollback witness.
    pub async fn read_owner(
        store: &CognitiveStore,
        owner: &CognitiveAccess,
        expected: &MemoryRevisionId,
    ) -> Result<Self, NativeTurnReplayErrorV1> {
        if owner.agent_id() != store.owner_agent_id()
            || owner.workspace_sha256().is_some()
            || expected.revision == 0
        {
            return Err(NativeTurnReplayErrorV1::Binding(
                "cold owner, scope or revision",
            ));
        }
        let explanation = store
            .explain_memory_head(owner, &expected.memory_id)
            .await?;
        let memory = explanation.memory;
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| NativeTurnReplayErrorV1::Binding("host clock"))?
            .as_secs();
        let now = i64::try_from(now).map_err(|_| NativeTurnReplayErrorV1::Binding("host clock"))?;
        if memory.id != *expected
            || memory.scope != CognitiveScope::AgentPrivate
            || memory.verification != MemoryVerification::Verified
            || memory.lifecycle != MemoryLifecycleState::Active
            || memory.valid_from_unix_seconds <= 0
            || memory.valid_from_unix_seconds > now
            || memory.valid_to_unix_seconds.is_some_and(|end| end <= now)
            || memory.citations.len() != 1
            || explanation.citations.len() != 1
            || Sha256Digest::for_bytes(memory.content.as_bytes()) != memory.content_sha256
        {
            return Err(NativeTurnReplayErrorV1::Binding(
                "exact active Memory revision",
            ));
        }
        let citation = &explanation.citations[0];
        if citation.id != memory.citations[0]
            || citation.scope != memory.scope
            || citation.kind != LedgerSourceKind::PersistedToolResult
            || citation.content != memory.content.as_bytes()
            || citation.content_sha256 != memory.content_sha256
            || citation.observed_at_unix_seconds != memory.valid_from_unix_seconds
        {
            return Err(NativeTurnReplayErrorV1::Binding(
                "complete original source citation",
            ));
        }
        let (document, actual_owner) = Document::decode(&memory.content)?;
        if &actual_owner != store.owner_agent_id() {
            return Err(NativeTurnReplayErrorV1::Binding("document source owner"));
        }
        Ok(Self {
            owner: actual_owner,
            document,
            memory,
        })
    }

    /// Requires an already issued exact Replay grant. Recall, another workspace,
    /// another parameter scope or another Memory revision cannot substitute.
    pub async fn admit_replay(
        &self,
        store: &CognitiveStore,
        consumer: &FederationConsumerAccess,
        policy_id: &Sha256Digest,
        purpose: &SharedExperiencePurposeV1,
    ) -> Result<NativeReplayTurnV1, NativeTurnReplayErrorV1> {
        if store.owner_agent_id() != &self.owner
            || !matches!(purpose, SharedExperiencePurposeV1::Replay { artifact_consumer, .. }
                if artifact_consumer == consumer.agent_id())
        {
            return Err(NativeTurnReplayErrorV1::Binding(
                "Replay source owner or consumer",
            ));
        }
        let source = store
            .read_shared_experience(consumer, policy_id, purpose)
            .await?;
        if source.owner_id() != &self.owner
            || source.memory() != &self.memory
            || source.memory().content != self.document.encode()?
        {
            return Err(NativeTurnReplayErrorV1::Binding(
                "exact stored observation Memory",
            ));
        }
        let binding_digest = Digest32::of_parts(&[
            b"hepta.native.stored-turn-replay.v1",
            self.observation_digest().as_array(),
            source.source_support_digest().as_str().as_bytes(),
            source.policy_id().as_str().as_bytes(),
            &source.policy_revision().to_be_bytes(),
        ]);
        store.revalidate_shared_experience(&source).await?;
        Ok(NativeReplayTurnV1 {
            stored: self.clone(),
            source,
            binding_digest,
        })
    }
}

impl NativeReplayTurnV1 {
    pub fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }
    pub fn source_support_digest(&self) -> Sha256Digest {
        self.source.source_support_digest()
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// Recheck the actual owner for each later read. The returned value is
    /// historical Stored data, never NativeObservedTurnV1. No model-use or
    /// first-Decision relation follows from this source-read permission.
    pub async fn read_stored_turn(
        &self,
        store: &CognitiveStore,
    ) -> Result<NativeHistoricalTurnV1, NativeTurnReplayErrorV1> {
        store.revalidate_shared_experience(&self.source).await?;
        Ok(self.stored.clone())
    }
}
