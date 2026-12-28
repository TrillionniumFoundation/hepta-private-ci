//! Explicit owner persistence and current Replay of a plain visible native turn.
//! The private live marker excludes this client's Cognitive attachment and
//! intelligence handoff. Server instructions, inherited ThreadStart state and
//! hidden provider reasoning remain unknown. The explicit finite profile changes
//! the teacher schema; the separate passive profile preserves the original request
//! and binds only its bounded, explicitly visible final answer.
//! Saving grants no policy. Cold JSON cannot reconstruct these live values.

use std::error::Error;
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
use super::Result;

const MAX_MEMORY_BYTES: usize = 64 * 1024;

#[derive(Clone, Copy, Debug)]
enum SourceProfile {
    FiniteAction,
    PassiveVisible,
}

impl SourceProfile {
    fn document_profile(self) -> &'static str {
        match self {
            Self::FiniteAction => "hepta.native.plain-visible-source-memory.v1",
            Self::PassiveVisible => "hepta.native.plain-passive-visible-source-memory.v1",
        }
    }

    fn key_prefix(self) -> &'static str {
        match self {
            Self::FiniteAction => "native-plain-turn",
            Self::PassiveVisible => "native-plain-passive-turn",
        }
    }
}

/// A storage error never means the teacher should be called again. The failing
/// append may already be durable. An acknowledged source receipt survives a
/// later Memory failure and is exposed for original-store reconciliation.
#[derive(Debug)]
pub struct NativePlainTurnSaveFailureV1 {
    phase: NativePlainTurnSavePhaseV1,
    stable_key: String,
    acknowledged_source: Option<SourceRevisionId>,
    cause: CognitiveStoreError,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativePlainTurnSavePhaseV1 {
    SourceAppendNotAcknowledged,
    MemoryNotAcknowledged,
}

impl NativePlainTurnSaveFailureV1 {
    pub fn phase(&self) -> NativePlainTurnSavePhaseV1 {
        self.phase
    }
    pub fn stable_key(&self) -> &str {
        &self.stable_key
    }
    pub fn acknowledged_source(&self) -> Option<&SourceRevisionId> {
        self.acknowledged_source.as_ref()
    }
}

impl fmt::Display for NativePlainTurnSaveFailureV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            formatter,
            "native plain source save {:?}; durable state may exist: {}",
            self.phase, self.cause
        )
    }
}
impl Error for NativePlainTurnSaveFailureV1 {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        Some(&self.cause)
    }
}

/// An original in-process observation plus its exact saved revision. No wire
/// constructor exists. Neither saving nor retaining this value grants Replay.
#[derive(Clone, Debug)]
pub struct NativeStoredPlainTurnV1 {
    observation: NativeObservedTurnV1,
    memory: MemoryRevisionRecord,
    profile: SourceProfile,
}

/// A current purpose-bound input read. It grants no signed row, model update,
/// Cell use, adoption or FinalUse permission.
#[derive(Clone, Debug)]
pub struct NativePlainTurnReplayV1 {
    observation: NativeObservedTurnV1,
    source: SharedExperienceUseV1,
    binding_digest: Digest32,
    profile: SourceProfile,
}

impl NativeObservedTurnV1 {
    /// Explicit source-owner action, separate from ordinary native execution.
    /// Every byte returned by later reads is represented in the bounded document.
    /// A partial source append alone grants neither Memory access nor Replay.
    pub async fn save_plain_for_replay(
        &self,
        store: &CognitiveStore,
        owner: &CognitiveAccess,
        saved_at_unix_seconds: i64,
    ) -> Result<NativeStoredPlainTurnV1> {
        self.save_with_profile(
            store,
            owner,
            saved_at_unix_seconds,
            SourceProfile::FiniteAction,
        )
        .await
    }

    /// Explicit persistence of an unchanged plain request and its privately
    /// captured visible final answer. It never falls back to mixed delta output,
    /// imposes a finite action schema, creates a policy or restores a cold value.
    pub async fn save_passive_plain_for_replay(
        &self,
        store: &CognitiveStore,
        owner: &CognitiveAccess,
        saved_at_unix_seconds: i64,
    ) -> Result<NativeStoredPlainTurnV1> {
        self.save_with_profile(
            store,
            owner,
            saved_at_unix_seconds,
            SourceProfile::PassiveVisible,
        )
        .await
    }

    async fn save_with_profile(
        &self,
        store: &CognitiveStore,
        owner: &CognitiveAccess,
        saved_at_unix_seconds: i64,
        profile: SourceProfile,
    ) -> Result<NativeStoredPlainTurnV1> {
        if store.owner_agent_id() != self.owner()
            || owner.agent_id() != self.owner()
            || owner.workspace_sha256().is_some()
            || saved_at_unix_seconds <= 0
        {
            return Err("native plain Replay source owner or save clock mismatch".into());
        }
        // Bounded encoding and live-profile checks precede all persistent writes.
        let content = document(self, profile)?;
        let key = format!(
            "{}:{}",
            profile.key_prefix(),
            Digest32::of_bytes(content.as_bytes())
        );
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
            .await
            .map_err(|cause| NativePlainTurnSaveFailureV1 {
                phase: NativePlainTurnSavePhaseV1::SourceAppendNotAcknowledged,
                stable_key: key.clone(),
                acknowledged_source: None,
                cause,
            })?;
        let memory = store
            .remember_memory(
                owner,
                &MemoryDraft {
                    stable_key: key.clone(),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content,
                        // The observed bytes are verified; teacher correctness
                        // and usefulness are not inferred from this marker.
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: saved_at_unix_seconds,
                        valid_to_unix_seconds: None,
                        citations: vec![citation.clone()],
                    },
                },
            )
            .await
            .map_err(|cause| NativePlainTurnSaveFailureV1 {
                phase: NativePlainTurnSavePhaseV1::MemoryNotAcknowledged,
                stable_key: key,
                acknowledged_source: Some(citation),
                cause,
            })?;
        Ok(NativeStoredPlainTurnV1 {
            observation: self.clone(),
            memory,
            profile,
        })
    }
}

impl NativeStoredPlainTurnV1 {
    pub fn source_profile(&self) -> &'static str {
        self.profile.document_profile()
    }

    pub fn memory(&self) -> &MemoryRevisionRecord {
        &self.memory
    }
    pub fn observation_digest(&self) -> Digest32 {
        self.observation.digest()
    }

    /// Uses only an existing explicit Replay policy for this exact Memory.
    /// Parameter and artifact scope remain obligations of the eventual trainer.
    pub async fn admit_replay(
        &self,
        store: &CognitiveStore,
        consumer: &FederationConsumerAccess,
        policy_id: &Sha256Digest,
        purpose: &SharedExperiencePurposeV1,
    ) -> Result<NativePlainTurnReplayV1> {
        if store.owner_agent_id() != self.observation.owner()
            || !matches!(purpose, SharedExperiencePurposeV1::Replay { artifact_consumer, .. }
                if artifact_consumer == consumer.agent_id())
        {
            return Err("native plain Replay consumer, purpose or source owner mismatch".into());
        }
        let source = store
            .read_shared_experience(consumer, policy_id, purpose)
            .await?;
        let content = document(&self.observation, self.profile)?;
        if source.owner_id() != self.observation.owner()
            || source.memory() != &self.memory
            || source.memory().content != content
        {
            return Err("native plain Replay requires the exact saved observation Memory".into());
        }
        // The original policy/support digests already bind these fields. This
        // explicit domain makes the complete consumer context visible to future
        // row relations without treating caller-supplied metadata as authority.
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = source.purpose()
        else {
            return Err("native plain Replay owner returned a non-Replay purpose".into());
        };
        let context_digest = Digest32::of_bytes(&serde_json::to_vec(&(
            "hepta.native.plain-replay-context.v1",
            source.owner_id().as_str(),
            source.memory().id.memory_id.as_str(),
            source.memory().id.revision,
            source.memory().content_sha256.as_str(),
            source.consumer().agent_id().as_str(),
            source.consumer().workspace_sha256().as_str(),
            "replay",
            parameter_scope,
            artifact_consumer.as_str(),
            source.policy_id().as_str(),
            source.policy_revision(),
            source.expires_at_unix_seconds(),
        ))?);
        let binding_digest = Digest32::of_parts(&[
            b"hepta.native.plain-turn-replay.v1\0",
            self.observation.digest().as_array(),
            Digest32::of_bytes(content.as_bytes()).as_array(),
            source.source_support_digest().as_str().as_bytes(),
            source.policy_id().as_str().as_bytes(),
            &source.policy_revision().to_be_bytes(),
            context_digest.as_array(),
        ]);
        store.revalidate_shared_experience(&source).await?;
        Ok(NativePlainTurnReplayV1 {
            observation: self.observation.clone(),
            source,
            binding_digest,
            profile: self.profile,
        })
    }
}

impl NativePlainTurnReplayV1 {
    // A sibling private producer can narrow an existing live Replay use; it
    // cannot create one from source hashes, compiled Objective grants or JSON.
    pub(super) async fn read_cell_sample_observation(
        &self,
        store: &CognitiveStore,
        consumer: &FederationConsumerAccess,
        purpose: &SharedExperiencePurposeV1,
    ) -> Result<NativeObservedTurnV1> {
        if !matches!(self.profile, SourceProfile::FiniteAction)
            || self.source.consumer() != consumer
            || self.source.purpose() != purpose
        {
            return Err("finite Cell sample requires its exact current Replay context".into());
        }
        self.read_observation(store).await
    }

    pub fn source_profile(&self) -> &'static str {
        self.profile.document_profile()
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

    /// Revalidates current source permission on every later read. Revocation
    /// cannot erase earlier exports, and no cold record recreates the live value.
    pub async fn read_observation(&self, store: &CognitiveStore) -> Result<NativeObservedTurnV1> {
        if store.owner_agent_id() != self.observation.owner() {
            return Err("native plain Replay source owner changed".into());
        }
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
    request_json: &'a str,
    terminal_json: &'a str,
    output_json: &'a str,
    teacher_profile_digest: [u8; 32],
    teacher_request_digest: [u8; 32],
    terminal_correlation_digest: [u8; 32],
    teacher_item_id: &'a str,
    teacher_action_id: &'a str,
    teacher_message_json: &'a str,
    teacher_answer_digest: [u8; 32],
    authority_mask: u8,
}

fn document(observation: &NativeObservedTurnV1, profile: SourceProfile) -> Result<String> {
    match profile {
        SourceProfile::FiniteAction => finite_document(observation),
        SourceProfile::PassiveVisible => passive_document(observation),
    }
}

fn finite_document(observation: &NativeObservedTurnV1) -> Result<String> {
    // Exhaustive construction binds every current retained observation field;
    // a future field must be consciously included or the read API narrowed.
    let NativeObservedTurnV1 {
        owner,
        generation,
        binding,
        request_payload,
        terminal_payload,
        output_payload,
        teacher_profile_digest,
        teacher_answer,
        passive_answer,
        plain_without_cognitive_context,
        final_answer: _,
        digest,
    } = observation;
    let answer = teacher_answer
        .as_ref()
        .ok_or("native plain Replay requires an actual final item")?;
    if !*plain_without_cognitive_context
        || *teacher_profile_digest != Some(answer.profile_digest())
        || passive_answer.is_some()
    {
        return Err(
            "native plain Replay requires the live plain/no-Cognitive input profile".into(),
        );
    }
    if request_payload
        .len()
        .saturating_add(terminal_payload.len())
        .saturating_add(output_payload.len())
        .saturating_add(answer.message_payload().len())
        > MAX_MEMORY_BYTES
    {
        return Err("native plain Replay exceeds the 64 KiB Memory document bound".into());
    }
    let CodexOperationIntent {
        operation_id,
        thread_id,
        method_id,
        payload_digest,
        lease_payload_digest,
        deadline_ms,
        app_server_binding,
    } = binding;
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
        .ok_or("native plain Replay requires the actual transport binding")?;
    let value = Document {
        profile: "hepta.native.plain-visible-source-memory.v1",
        owner: owner.as_str(),
        generation: *generation,
        observation_digest: digest.into_array(),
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
        request_json: std::str::from_utf8(request_payload)?,
        terminal_json: std::str::from_utf8(terminal_payload)?,
        output_json: std::str::from_utf8(output_payload)?,
        teacher_profile_digest: answer.profile_digest().into_array(),
        teacher_request_digest: answer.request_digest().into_array(),
        terminal_correlation_digest: answer.terminal_correlation_digest().into_array(),
        teacher_item_id: answer.item_id().as_str(),
        teacher_action_id: answer.action_id().as_str(),
        teacher_message_json: std::str::from_utf8(answer.message_payload())?,
        teacher_answer_digest: answer.digest().into_array(),
        authority_mask: observation.authority().flags().wire_mask(),
    };
    encode_document(&value)
}

fn encode_document(value: &impl Serialize) -> Result<String> {
    let mut output = BoundedDocument {
        bytes: Vec::with_capacity(MAX_MEMORY_BYTES),
        exceeded: false,
    };
    let result = serde_json::to_writer(&mut output, value);
    if output.exceeded {
        return Err("native plain Replay exceeds the 64 KiB Memory document bound".into());
    }
    result?;
    Ok(String::from_utf8(output.bytes)?)
}

#[derive(Serialize)]
struct PassiveDocument<'a> {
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
    request_json: &'a str,
    terminal_json: &'a str,
    output_json: &'a str,
    passive_profile_digest: [u8; 32],
    passive_request_digest: [u8; 32],
    terminal_correlation_digest: [u8; 32],
    terminal_payload_digest: [u8; 32],
    passive_item_id: &'a str,
    passive_message_json: &'a str,
    passive_answer_digest: [u8; 32],
    authority_mask: u8,
}

fn passive_document(observation: &NativeObservedTurnV1) -> Result<String> {
    // Every field exposed by a current read is represented or required absent.
    // In particular the original native digest alone does not bind this new
    // passive projection, so both identities and the complete bytes are saved.
    let NativeObservedTurnV1 {
        owner,
        generation,
        binding,
        request_payload,
        terminal_payload,
        output_payload,
        teacher_profile_digest,
        teacher_answer,
        passive_answer,
        plain_without_cognitive_context,
        final_answer: _,
        digest,
    } = observation;
    let answer = passive_answer
        .as_ref()
        .ok_or("passive Replay requires an actual unambiguous visible final item")?;
    if !*plain_without_cognitive_context
        || teacher_profile_digest.is_some()
        || teacher_answer.is_some()
        || answer.terminal_payload_digest() != Digest32::of_bytes(terminal_payload)
    {
        return Err("passive Replay requires the actual plain unconstrained input profile".into());
    }
    if request_payload
        .len()
        .saturating_add(terminal_payload.len())
        .saturating_add(output_payload.len())
        .saturating_add(answer.message_payload().len())
        > MAX_MEMORY_BYTES
    {
        return Err("native passive Replay exceeds the 64 KiB Memory document bound".into());
    }
    // Recheck actual bytes, never a caller's assertion that the schema was absent.
    let request: codex_app_server_protocol::TurnStartParams =
        serde_json::from_slice(request_payload)?;
    if request.output_schema.is_some() {
        return Err("passive Replay refuses an output-constrained teacher request".into());
    }
    let CodexOperationIntent {
        operation_id,
        thread_id,
        method_id,
        payload_digest,
        lease_payload_digest,
        deadline_ms,
        app_server_binding,
    } = binding;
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
        .ok_or("native passive Replay requires the actual transport binding")?;
    let value = PassiveDocument {
        profile: SourceProfile::PassiveVisible.document_profile(),
        owner: owner.as_str(),
        generation: *generation,
        observation_digest: digest.into_array(),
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
        request_json: std::str::from_utf8(request_payload)?,
        terminal_json: std::str::from_utf8(terminal_payload)?,
        output_json: std::str::from_utf8(output_payload)?,
        passive_profile_digest: answer.profile_digest().into_array(),
        passive_request_digest: answer.request_digest().into_array(),
        terminal_correlation_digest: answer.terminal_correlation_digest().into_array(),
        terminal_payload_digest: answer.terminal_payload_digest().into_array(),
        passive_item_id: answer.item_id().as_str(),
        passive_message_json: std::str::from_utf8(answer.message_payload())?,
        passive_answer_digest: answer.digest().into_array(),
        authority_mask: observation.authority().flags().wire_mask(),
    };
    encode_document(&value)
}

struct BoundedDocument {
    bytes: Vec<u8>,
    exceeded: bool,
}

impl Write for BoundedDocument {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.len() > MAX_MEMORY_BYTES - self.bytes.len() {
            self.exceeded = true;
            return Err(std::io::Error::other("native plain Memory bound"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}
