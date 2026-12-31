//! Explicit Memory persistence and purpose-bound Replay of a real Native turn.
//!
//! Only the live driver's private capture path can create the observation kept
//! here. A saved document or deserialized NativeRunOutput cannot recreate it.
//! Source-owner save and consumer Replay permission remain separate operations;
//! neither authorizes training, model adoption, an effect or teacher correctness.

use std::fmt;
use std::io::Write;

use codex_hepta_codex_adapter::AppServerRequestBinding;
use codex_hepta_codex_adapter::CodexOperationIntent;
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
use codex_hepta_memory::SourceRevisionId;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Serialize;

use super::NativeObservedTurnV1;

const MAX_DOCUMENT_BYTES: usize = 64 * 1024;

#[derive(Debug)]
pub enum NativeTurnReplayErrorV1 {
    Store(CognitiveStoreError),
    /// Source append was acknowledged; Memory creation did not return an ACK.
    /// This is not a claim that a failed/unknown Memory commit wrote nothing.
    SourceAcknowledged {
        citation: SourceRevisionId,
        source: CognitiveStoreError,
    },
    Binding(&'static str),
    MemoryBound,
    Encoding(serde_json::Error),
}

impl NativeTurnReplayErrorV1 {
    pub fn acknowledged_source(&self) -> Option<&SourceRevisionId> {
        match self {
            Self::SourceAcknowledged { citation, .. } => Some(citation),
            _ => None,
        }
    }
}

impl fmt::Display for NativeTurnReplayErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Store(source) => write!(formatter, "native Replay store: {source}"),
            Self::SourceAcknowledged { source, .. } => {
                write!(
                    formatter,
                    "native source acknowledged; Memory write failed: {source}"
                )
            }
            Self::Binding(reason) => write!(formatter, "native Replay binding: {reason}"),
            Self::MemoryBound => {
                write!(formatter, "native Replay exceeds the 64 KiB document bound")
            }
            Self::Encoding(source) => write!(formatter, "native Replay encoding: {source}"),
        }
    }
}

impl std::error::Error for NativeTurnReplayErrorV1 {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Store(source) | Self::SourceAcknowledged { source, .. } => Some(source),
            Self::Encoding(source) => Some(source),
            Self::Binding(_) | Self::MemoryBound => None,
        }
    }
}

impl From<CognitiveStoreError> for NativeTurnReplayErrorV1 {
    fn from(source: CognitiveStoreError) -> Self {
        Self::Store(source)
    }
}

impl From<serde_json::Error> for NativeTurnReplayErrorV1 {
    fn from(source: serde_json::Error) -> Self {
        Self::Encoding(source)
    }
}

/// Retains the actual process-local observation and its exact saved revision.
/// No wire constructor or grant is provided.
#[derive(Clone, Debug)]
pub struct NativeStoredTurnV1 {
    observation: NativeObservedTurnV1,
    memory: MemoryRevisionRecord,
}

/// A historical observation plus a separately owner-admitted Replay dependency.
/// A clone is not a live grant; every later read revalidates the real Store.
#[derive(Clone, Debug)]
pub struct NativeReplayTurnV1 {
    observation: NativeObservedTurnV1,
    source: SharedExperienceUseV1,
    binding_digest: Digest32,
}

impl NativeObservedTurnV1 {
    /// Explicit source-owner action, separate from ordinary model execution.
    /// Complete bounded serialization happens before either persistent write.
    /// Saving is create-only; a duplicate or partial failure never grants Replay.
    pub async fn save_for_replay(
        &self,
        store: &CognitiveStore,
        owner: &CognitiveAccess,
        saved_at_unix_seconds: i64,
    ) -> Result<NativeStoredTurnV1, NativeTurnReplayErrorV1> {
        if store.owner_agent_id() != self.owner()
            || owner.agent_id() != self.owner()
            || owner.workspace_sha256().is_some()
            || saved_at_unix_seconds <= 0
        {
            return Err(NativeTurnReplayErrorV1::Binding(
                "source owner or save clock",
            ));
        }
        let content = document(self)?;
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
                        citations: vec![citation.clone()],
                    },
                },
            )
            .await
            .map_err(|source| NativeTurnReplayErrorV1::SourceAcknowledged { citation, source })?;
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

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// Require an existing exact-purpose grant from the actual source owner.
    /// This permits reading the observation, not updating a model or Cell.
    pub async fn admit_replay(
        &self,
        store: &CognitiveStore,
        consumer: &FederationConsumerAccess,
        policy_id: &Sha256Digest,
        purpose: &SharedExperiencePurposeV1,
    ) -> Result<NativeReplayTurnV1, NativeTurnReplayErrorV1> {
        if store.owner_agent_id() != self.observation.owner()
            || !matches!(purpose, SharedExperiencePurposeV1::Replay { artifact_consumer, .. }
                if artifact_consumer == consumer.agent_id())
        {
            return Err(NativeTurnReplayErrorV1::Binding(
                "Replay consumer or source owner",
            ));
        }
        let source = store
            .read_shared_experience(consumer, policy_id, purpose)
            .await?;
        if source.owner_id() != self.observation.owner()
            || source.memory() != &self.memory
            || source.memory().content != document(&self.observation)?
        {
            return Err(NativeTurnReplayErrorV1::Binding(
                "exact Native observation Memory",
            ));
        }
        let binding_digest = Digest32::of_parts(&[
            b"hepta.native.replay-turn.v1",
            self.observation.digest().as_array(),
            source.source_support_digest().as_str().as_bytes(),
            source.policy_id().as_str().as_bytes(),
            &source.policy_revision().to_be_bytes(),
        ]);
        store.revalidate_shared_experience(&source).await?;
        Ok(NativeReplayTurnV1 {
            observation: self.observation.clone(),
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

    /// The original opaque source receipt, not a substitute for current revalidation.
    pub fn source_use(&self) -> &SharedExperienceUseV1 {
        &self.source
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// Revalidate the actual source owner before every later read.
    /// Already exported bytes cannot be recalled; historical run authority is
    /// not renewed, and a downstream training/use boundary must check its rights.
    pub async fn read_observation(
        &self,
        store: &CognitiveStore,
    ) -> Result<NativeObservedTurnV1, NativeTurnReplayErrorV1> {
        store.revalidate_shared_experience(&self.source).await?;
        Ok(self.observation.clone())
    }
}

#[derive(Serialize)]
struct Document<'a> {
    profile: &'static str,
    owner: &'a str,
    generation: u64,
    observation_digest: [u8; 32],
    operation_id: &'a str,
    thread_id: &'a str,
    method_id: &'a str,
    payload_digest: [u8; 32],
    lease_payload_digest: [u8; 32],
    deadline_ms: u64,
    source_admission_digest: [u8; 32],
    agent_generation: u64,
    session_id: &'a str,
    client_user_message_id: &'a str,
    user_input_digest: [u8; 32],
    protocol_id: &'a str,
    app_server_version: &'a str,
    codex_home_digest: [u8; 32],
    connection_id: u64,
    request_payload: &'a [u8],
    terminal_payload: &'a [u8],
    output_payload: &'a [u8],
    #[serde(skip_serializing_if = "Option::is_none")]
    mcp_projection_payload: Option<&'a [u8]>,
}

fn document(observation: &NativeObservedTurnV1) -> Result<String, NativeTurnReplayErrorV1> {
    if observation
        .request_payload()
        .len()
        .saturating_add(observation.terminal_payload().len())
        .saturating_add(observation.output_payload().len())
        .saturating_add(observation.mcp_projection().map_or(/*default*/ 0, |value| value.payload().len()))
        > MAX_DOCUMENT_BYTES
    {
        return Err(NativeTurnReplayErrorV1::MemoryBound);
    }
    // Exhaustive fields make a changed Native binding a compile-time obligation.
    let CodexOperationIntent {
        operation_id,
        thread_id,
        method_id,
        payload_digest,
        lease_payload_digest,
        deadline_ms,
        app_server_binding,
    } = observation.binding();
    let AppServerRequestBinding {
        source_admission_digest,
        agent_generation,
        session_id,
        client_user_message_id,
        user_input_digest,
        protocol_id,
        app_server_version,
        codex_home_digest,
        connection_id,
    } = app_server_binding
        .as_ref()
        .ok_or(NativeTurnReplayErrorV1::Binding("missing Native binding"))?;
    let value = Document {
        profile: if observation.mcp_projection().is_some() {
            "hepta.native.observed-turn-memory.public-mcp.v2"
        } else {
            "hepta.native.observed-turn-memory.v1"
        },
        owner: observation.owner().as_str(),
        generation: observation.generation(),
        observation_digest: observation.digest().into_array(),
        operation_id: operation_id.as_str(),
        thread_id: thread_id.as_str(),
        method_id: method_id.as_str(),
        payload_digest: payload_digest.into_array(),
        lease_payload_digest: lease_payload_digest.into_array(),
        deadline_ms: *deadline_ms,
        source_admission_digest: source_admission_digest.into_array(),
        agent_generation: agent_generation.get(),
        session_id: session_id.as_str(),
        client_user_message_id: client_user_message_id.as_str(),
        user_input_digest: user_input_digest.into_array(),
        protocol_id: protocol_id.as_str(),
        app_server_version,
        codex_home_digest: codex_home_digest.into_array(),
        connection_id: *connection_id,
        request_payload: observation.request_payload(),
        terminal_payload: observation.terminal_payload(),
        output_payload: observation.output_payload(),
        mcp_projection_payload: observation.mcp_projection().map(super::NativeMcpProjectionV1::payload),
    };
    let mut output = BoundedDocument {
        bytes: Vec::with_capacity(MAX_DOCUMENT_BYTES),
        exceeded: false,
    };
    let encoded = serde_json::to_writer(&mut output, &value);
    if output.exceeded {
        return Err(NativeTurnReplayErrorV1::MemoryBound);
    }
    encoded?;
    String::from_utf8(output.bytes)
        .map_err(|_| NativeTurnReplayErrorV1::Binding("UTF-8 document"))
}

struct BoundedDocument {
    bytes: Vec<u8>,
    exceeded: bool,
}

impl Write for BoundedDocument {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.len() > MAX_DOCUMENT_BYTES - self.bytes.len() {
            self.exceeded = true;
            return Err(std::io::Error::other("Native Replay Memory bound"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}
