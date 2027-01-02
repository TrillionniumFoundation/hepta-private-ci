//! Agentd-owned durable prompt runtime source for the embedded App Server.
//!
//! Staging accepts only the exact \`PromptRegistryCompiledContextV2\` produced
//! after optimizer exercise validation. Before a physical provider send,
//! runtime.codex records an exact dispatch claim here. A crash after that claim
//! but before terminal observation remains durably unresolved and blocks blind
//! retry until a terminal reconciliation is recorded.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::collections::VecDeque;
use std::fmt;
use std::fs::File;
#[cfg(not(windows))]
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::path::Path;
#[cfg(not(windows))]
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::PoisonError;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_hepta_codex_adapter::PromptRuntimeAttachmentV1;
use codex_hepta_codex_adapter::PromptRuntimeCompletedOutputV1;
use codex_hepta_codex_adapter::PromptRuntimeDeveloperFragmentV1;
use codex_hepta_codex_adapter::PromptRuntimeDispatchFuture;
use codex_hepta_codex_adapter::PromptRuntimeDispatchRecordV1;
use codex_hepta_codex_adapter::PromptRuntimeHost;
use codex_hepta_codex_adapter::PromptRuntimeHostError;
use codex_hepta_codex_adapter::PromptRuntimePrepareFuture;
use codex_hepta_codex_adapter::PromptRuntimePrepareRequest;
use codex_hepta_codex_adapter::PromptRuntimeRecordFuture;
use codex_hepta_codex_adapter::PromptRuntimeTerminalOutcomeV1;
use codex_hepta_codex_adapter::PromptRuntimeTerminalRecordV1;
use codex_hepta_intelligence::PromptRegistryCompilationRequestV2;
use codex_hepta_intelligence::PromptRegistryCompiledContextV2;
use codex_hepta_intelligence::compile_prompt_registry_v2;
use codex_hepta_prompt_optimizer::canonical::EnumeratedPromptCandidatesV1;
use codex_hepta_prompt_optimizer::canonical::PromptEnumerationRequestV1;
use codex_hepta_prompt_optimizer::canonical::PromptExerciseRequestV1;
use codex_hepta_prompt_optimizer::canonical::SelectedPromptPortfolioV1;
use codex_hepta_prompt_optimizer::canonical::enumerate_factors_v1;
use codex_hepta_prompt_registry::DurablePromptRegistry;
use codex_hepta_prompt_registry::PromptRoleV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::PromptDeliveryObservationV1;
use codex_hepta_types::PromptDeliveryRejectReasonV1;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

#[path = "prompt_runtime_learning.rs"]
mod learning;
pub(crate) use learning::StoredCanonicalLearningIntent;

#[path = "prompt_runtime_completed_output.rs"]
mod completed_output;
use completed_output::StoredCompletedOutput;

#[path = "prompt_runtime_compilation.rs"]
mod compilation;
#[path = "prompt_runtime_current.rs"]
mod current;
#[path = "prompt_runtime_recovery.rs"]
mod recovery;
pub use recovery::CanonicalPolicyAppendBindingV1;
pub(crate) use recovery::CanonicalProviderRecovery;
use recovery::CanonicalRecoveryDraft;
use recovery::CanonicalRunCheckpoint;
pub(crate) use recovery::OriginalCanonicalPolicyAcknowledgement;
pub(crate) use recovery::OwnedPromptCompletedOutputV1;

pub use compilation::AgentdCurrentPromptCompilationV1;
pub use compilation::AgentdCurrentPromptContextV1;
pub(crate) use compilation::PromptContextObservation;

pub use current::PromptBoundRetrievalContext;
pub use current::PromptRegistryCurrentV1;

#[path = "prompt_runtime_settlement.rs"]
mod settlement;

#[path = "prompt_optimizer_product.rs"]
mod product;

pub use product::AgentdCanonicalPromptPreparedV2;
pub use product::AgentdCanonicalPromptProductError;
pub use product::AgentdCanonicalPromptProductRequestV2;
pub use product::append_canonical_prompt_terminal_v2;
pub use product::run_canonical_prompt_product_v2;

#[path = "prompt_runtime_state_format.rs"]
mod state_format;

pub const AGENTD_PROMPT_REGISTRY_MAX_RECORDS: usize = 16_384;
const MAX_STAGED_TURNS: usize = 256;
const MAX_DISPATCH_RECORDS: usize = 1024;
const MAX_TERMINAL_RECORDS: usize = 1024;
const MAX_DURABLE_STATE_BYTES: u64 = 8 * 1024 * 1024;
const PROMPT_RUNTIME_CAPABILITY_ID: &str = "agentd.prompt-runtime";
const PROMPT_RUNTIME_SCHEMA: u32 = 1;
const COMPLETED_OUTPUT_RUNTIME_SCHEMA: u32 = 4;
const CANONICAL_COMPLETED_OUTPUT_RUNTIME_SCHEMA: u32 = 5;
const STATE_FILE: &str = "prompt-runtime.json";
const NEXT_FILE: &str = "prompt-runtime.next";
const LOCK_FILE: &str = "prompt-runtime.lock";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PromptRuntimeStageDisposition {
    Inserted,
    Unchanged,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AgentdPromptRuntimeError {
    InvalidTurnId,
    InvalidModel,
    InvalidDeadline,
    SourceValidationFailed,
    EmptySelection,
    UnsupportedPromptRole,
    PayloadNotUtf8,
    CapacityExceeded,
    /// The attempt or turn has a retained compacted identity, but its full
    /// records are outside the recent window. This is not an absent record,
    /// a reconstructed receipt, or permission to resend the attempt.
    HistoryCompacted,
    StageConflict,
    DispatchConflict,
    TerminalWithoutDispatch,
    TerminalBindingMismatch,
    TerminalConflict,
    IndeterminatePending,
    StatePoisoned,
    CorruptState,
    StateLocked,
    Unavailable,
    IndeterminateDurability,
    ReopenRequired,
    Adapter(String),
}

impl fmt::Display for AgentdPromptRuntimeError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for AgentdPromptRuntimeError {}

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct PromptRuntimeKey {
    thread_id: String,
    turn_id: String,
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
struct PromptRuntimeState {
    staged: BTreeMap<PromptRuntimeKey, PromptRuntimeAttachmentV1>,
    dispatch_records: BTreeMap<String, PromptRuntimeDispatchRecordV1>,
    dispatch_order: VecDeque<String>,
    terminal_records: BTreeMap<String, PromptRuntimeTerminalRecordV1>,
    terminal_order: VecDeque<String>,
    canonical_runs: BTreeMap<PromptRuntimeKey, CanonicalRunCheckpoint>,
    // Monotone format upgrade: clearing a stage must not downgrade schema 2.
    canonical_schema: bool,
    // Once physical output evidence is written, never encode an older schema.
    completed_output_schema: bool,
    // Retained policy ACKs require a format old readers explicitly reject.
    policy_ack_schema: bool,
    canonical_learning: BTreeMap<String, StoredCanonicalLearningIntent>,
    learning_intent_schema: bool,
    compacted: settlement::CompactedHistory,
    // Once compacted identities are persisted, keep their explicit disk format.
    compaction_schema: bool,
}

/// Long-lived Agentd owner shared with the embedded App Server.
pub struct AgentdPromptRuntimeOwner {
    state: Mutex<PromptRuntimeState>,
    store: Option<PromptRuntimeStore>,
    poisoned: AtomicBool,
}

impl Default for AgentdPromptRuntimeOwner {
    fn default() -> Self {
        Self::new()
    }
}

impl fmt::Debug for AgentdPromptRuntimeOwner {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        let state = self.state.lock().unwrap_or_else(PoisonError::into_inner);
        formatter
            .debug_struct("AgentdPromptRuntimeOwner")
            .field("staged_turns", &state.staged.len())
            .field("dispatch_records", &state.dispatch_records.len())
            .field("terminal_records", &state.terminal_records.len())
            .field("durable", &self.store.is_some())
            .field("requires_reopen", &self.poisoned.load(Ordering::Acquire))
            .finish()
    }
}

impl AgentdPromptRuntimeOwner {
    #[must_use]
    pub fn new() -> Self {
        Self {
            state: Mutex::new(PromptRuntimeState::default()),
            store: None,
            poisoned: AtomicBool::new(false),
        }
    }

    pub fn open_state_dir(directory: &Path) -> Result<Self, AgentdPromptRuntimeError> {
        let (store, state) = PromptRuntimeStore::open(directory)?;
        validate_state(&state)?;
        Ok(Self {
            state: Mutex::new(state),
            store: Some(store),
            poisoned: AtomicBool::new(false),
        })
    }

    #[must_use]
    pub fn requires_reopen(&self) -> bool {
        self.poisoned.load(Ordering::Acquire)
    }

    /// Stage one exact optimizer-exercised/registry-dereferenced context for a
    /// real Codex turn. Only DeveloperInstruction is activated in this profile.
    pub fn stage_compiled_prompt_context(
        &self,
        thread_id: &str,
        turn_id: &str,
        model: &str,
        requested_deadline_ms: u64,
        compiled: &PromptRegistryCompiledContextV2,
    ) -> Result<PromptRuntimeStageDisposition, AgentdPromptRuntimeError> {
        self.stage_compiled_prompt_context_with_recovery(
            thread_id,
            turn_id,
            model,
            requested_deadline_ms,
            compiled,
            None,
        )
    }

    fn stage_compiled_prompt_context_with_recovery(
        &self,
        thread_id: &str,
        turn_id: &str,
        model: &str,
        requested_deadline_ms: u64,
        compiled: &PromptRegistryCompiledContextV2,
        recovery: Option<CanonicalRecoveryDraft>,
    ) -> Result<PromptRuntimeStageDisposition, AgentdPromptRuntimeError> {
        if recovery.is_some() && self.store.is_none() {
            return Err(AgentdPromptRuntimeError::Unavailable);
        }
        validate_thread_id(thread_id)?;
        validate_turn_id(turn_id)?;
        validate_model(model)?;
        if requested_deadline_ms == 0 {
            return Err(AgentdPromptRuntimeError::InvalidDeadline);
        }
        compiled
            .validate()
            .map_err(|_| AgentdPromptRuntimeError::SourceValidationFailed)?;
        if compiled.selected_deliveries.is_empty() {
            return Err(AgentdPromptRuntimeError::EmptySelection);
        }

        let mut effective_deadline_ms = requested_deadline_ms;
        let mut fragments = Vec::with_capacity(compiled.selected_deliveries.len());
        for delivery in &compiled.selected_deliveries {
            if delivery.binding.role != PromptRoleV2::DeveloperInstruction {
                return Err(AgentdPromptRuntimeError::UnsupportedPromptRole);
            }
            if let Some(expires_unix_ms) = delivery.binding.expires_unix_ms {
                if expires_unix_ms == 0 {
                    return Err(AgentdPromptRuntimeError::InvalidDeadline);
                }
                effective_deadline_ms = effective_deadline_ms.min(expires_unix_ms);
            }
            let text = std::str::from_utf8(&delivery.payload)
                .map_err(|_| AgentdPromptRuntimeError::PayloadNotUtf8)?;
            fragments.push(
                PromptRuntimeDeveloperFragmentV1::new(text.to_owned())
                    .map_err(|error| AgentdPromptRuntimeError::Adapter(error.to_string()))?,
            );
        }

        let attachment = PromptRuntimeAttachmentV1::new(
            compiled.compiled.receipt().compilation_id().clone(),
            compiled.attachment.attachment_digest(),
            compiled.attachment.payload_digest(),
            model.to_owned(),
            effective_deadline_ms,
            fragments,
        )
        .map_err(|error| AgentdPromptRuntimeError::Adapter(error.to_string()))?;

        // The profile already binds these exact serialized bytes. A different
        // provider model cannot acquire them through a new runtime label.
        if Digest32::of_bytes(model.as_bytes()) != compiled.model_profile.provider_model_digest {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        }

        let key = PromptRuntimeKey {
            thread_id: thread_id.to_owned(),
            turn_id: turn_id.to_owned(),
        };
        let checkpoint = recovery
            .map(|draft| draft.finish(&key, &attachment))
            .transpose()?;
        self.commit_state(|state| {
            if let Some(existing) = state.staged.get(&key) {
                return if existing == &attachment
                    && state.canonical_runs.get(&key) == checkpoint.as_ref()
                {
                    Ok(PromptRuntimeStageDisposition::Unchanged)
                } else {
                    Err(AgentdPromptRuntimeError::StageConflict)
                };
            }
            if state
                .dispatch_records
                .values()
                .any(|record| dispatch_key(record) == key)
            {
                return Err(AgentdPromptRuntimeError::StageConflict);
            }
            if state.compacted.contains_turn(&key) {
                return Err(AgentdPromptRuntimeError::HistoryCompacted);
            }
            if state.staged.len() >= MAX_STAGED_TURNS {
                return Err(AgentdPromptRuntimeError::CapacityExceeded);
            }
            if let Some(checkpoint) = checkpoint {
                if state.canonical_runs.len() >= recovery::MAX_CANONICAL_CHECKPOINTS {
                    return Err(AgentdPromptRuntimeError::CapacityExceeded);
                }
                state.policy_ack_schema |= checkpoint.has_policy_acknowledgement();
                state.canonical_runs.insert(key.clone(), checkpoint);
                state.canonical_schema = true;
            }
            state.staged.insert(key, attachment);
            Ok(PromptRuntimeStageDisposition::Inserted)
        })
    }

    /// Explicit cleanup for aborted turns is permitted only when no provider
    /// attempt is unresolved. Unknown possible dispatch must be reconciled.
    pub fn clear_turn(
        &self,
        thread_id: &str,
        turn_id: &str,
    ) -> Result<bool, AgentdPromptRuntimeError> {
        validate_thread_id(thread_id)?;
        validate_turn_id(turn_id)?;
        let key = PromptRuntimeKey {
            thread_id: thread_id.to_owned(),
            turn_id: turn_id.to_owned(),
        };
        self.commit_state(|state| {
            if has_unresolved_dispatch(state, &key) {
                return Err(AgentdPromptRuntimeError::IndeterminatePending);
            }
            if !state
                .dispatch_records
                .values()
                .any(|dispatch| dispatch_key(dispatch) == key)
            {
                state.canonical_runs.remove(&key);
            }
            Ok(state.staged.remove(&key).is_some())
        })
    }

    /// Read a complete terminal still present in the recent window.
    /// HistoryCompacted means the attempt identity is retained but its full
    /// record is unavailable. None also remains valid for a recent unresolved
    /// dispatch that has no terminal; it never conceals a compacted identity.
    pub fn terminal_record(
        &self,
        attempt_id: &str,
    ) -> Result<Option<PromptRuntimeTerminalRecordV1>, AgentdPromptRuntimeError> {
        self.ensure_available()?;
        let state = self
            .state
            .lock()
            .map_err(|_| AgentdPromptRuntimeError::StatePoisoned)?;
        self.ensure_available()?;
        if let Some(record) = state.terminal_records.get(attempt_id) {
            Ok(Some(record.clone()))
        } else if state.compacted.contains_attempt(attempt_id) {
            Err(AgentdPromptRuntimeError::HistoryCompacted)
        } else {
            Ok(None)
        }
    }

    /// Read a complete dispatch still present in the recent window.
    /// HistoryCompacted is preserved across reopen and must not be interpreted
    /// as absence or permission to resend. No historical receipt is rebuilt.
    pub fn dispatch_record(
        &self,
        attempt_id: &str,
    ) -> Result<Option<PromptRuntimeDispatchRecordV1>, AgentdPromptRuntimeError> {
        self.ensure_available()?;
        let state = self
            .state
            .lock()
            .map_err(|_| AgentdPromptRuntimeError::StatePoisoned)?;
        self.ensure_available()?;
        if let Some(record) = state.dispatch_records.get(attempt_id) {
            Ok(Some(record.clone()))
        } else if state.compacted.contains_attempt(attempt_id) {
            Err(AgentdPromptRuntimeError::HistoryCompacted)
        } else {
            Ok(None)
        }
    }

    pub fn staged_count(&self) -> Result<usize, AgentdPromptRuntimeError> {
        self.ensure_available()?;
        let state = self
            .state
            .lock()
            .map_err(|_| AgentdPromptRuntimeError::StatePoisoned)?;
        self.ensure_available()?;
        Ok(state.staged.len())
    }

    pub fn host(self: &Arc<Self>) -> Result<PromptRuntimeHost, AgentdPromptRuntimeError> {
        let prepare_owner = Arc::clone(self);
        let dispatch_owner = Arc::clone(self);
        let record_owner = Arc::clone(self);
        PromptRuntimeHost::new(
            PROMPT_RUNTIME_CAPABILITY_ID,
            move |request: PromptRuntimePrepareRequest| -> PromptRuntimePrepareFuture {
                let owner = Arc::clone(&prepare_owner);
                Box::pin(async move { owner.prepare(request) })
            },
            move |record: PromptRuntimeDispatchRecordV1| -> PromptRuntimeDispatchFuture {
                let owner = Arc::clone(&dispatch_owner);
                Box::pin(async move { owner.record_dispatch(record) })
            },
            move |record: PromptRuntimeTerminalRecordV1| -> PromptRuntimeRecordFuture {
                let owner = Arc::clone(&record_owner);
                Box::pin(async move { owner.record(record) })
            },
        )
        .map_err(|error| AgentdPromptRuntimeError::Adapter(error.to_string()))
    }

    fn ensure_available(&self) -> Result<(), AgentdPromptRuntimeError> {
        if self.poisoned.load(Ordering::Acquire) {
            return Err(AgentdPromptRuntimeError::ReopenRequired);
        }
        Ok(())
    }

    fn commit_state<T>(
        &self,
        mutation: impl FnOnce(&mut PromptRuntimeState) -> Result<T, AgentdPromptRuntimeError>,
    ) -> Result<T, AgentdPromptRuntimeError> {
        self.ensure_available()?;
        let mut current = self
            .state
            .lock()
            .map_err(|_| AgentdPromptRuntimeError::StatePoisoned)?;
        // A previous writer may require reopen while this caller waits on the
        // state lock. Recheck before cloning or publishing another mutation.
        self.ensure_available()?;
        let mut next = current.clone();
        let result = mutation(&mut next)?;
        validate_state(&next)?;
        if next != *current {
            if let Some(store) = &self.store {
                match store.persist(&next) {
                    Ok(()) => {}
                    Err(AgentdPromptRuntimeError::IndeterminateDurability) => {
                        self.poisoned.store(true, Ordering::Release);
                        return Err(AgentdPromptRuntimeError::IndeterminateDurability);
                    }
                    Err(error) => return Err(error),
                }
            }
            *current = next;
        }
        Ok(result)
    }

    fn prepare(
        &self,
        request: PromptRuntimePrepareRequest,
    ) -> Result<Option<PromptRuntimeAttachmentV1>, PromptRuntimeHostError> {
        self.ensure_available().map_err(host_error)?;
        validate_thread_id(&request.thread_id).map_err(host_error)?;
        validate_turn_id(&request.turn_id).map_err(host_error)?;
        let key = PromptRuntimeKey {
            thread_id: request.thread_id,
            turn_id: request.turn_id,
        };
        let state = self.state.lock().map_err(|_| {
            PromptRuntimeHostError::new(
                "agentd_prompt_runtime_state_poisoned",
                "Agentd prompt runtime state lock is poisoned",
            )
        })?;
        self.ensure_available().map_err(host_error)?;
        if has_unresolved_dispatch(&state, &key) {
            return Err(PromptRuntimeHostError::new(
                "agentd_prompt_runtime_indeterminate_pending",
                "a provider attempt may have crossed the effect boundary and requires reconciliation",
            ));
        }
        if state.compacted.contains_turn(&key) {
            return Err(host_error(AgentdPromptRuntimeError::HistoryCompacted));
        }
        Ok(state.staged.get(&key).cloned())
    }

    fn record_dispatch(
        &self,
        record: PromptRuntimeDispatchRecordV1,
    ) -> Result<(), PromptRuntimeHostError> {
        record.validate().map_err(|error| {
            PromptRuntimeHostError::new("agentd_prompt_runtime_dispatch_invalid", error.to_string())
        })?;
        self.commit_state(|state| {
            if let Some(existing) = state.dispatch_records.get(&record.attempt_id) {
                return if existing == &record {
                    Ok(())
                } else {
                    Err(AgentdPromptRuntimeError::DispatchConflict)
                };
            }
            if state.compacted.contains_attempt(&record.attempt_id) {
                return Err(AgentdPromptRuntimeError::HistoryCompacted);
            }
            let key = dispatch_key(&record);
            if has_unresolved_dispatch(state, &key) {
                return Err(AgentdPromptRuntimeError::IndeterminatePending);
            }
            let Some(staged) = state.staged.get(&key) else {
                return Err(AgentdPromptRuntimeError::TerminalBindingMismatch);
            };
            if !dispatch_matches_attachment(&record, staged) {
                return Err(AgentdPromptRuntimeError::TerminalBindingMismatch);
            }
            if state.dispatch_records.len() >= MAX_DISPATCH_RECORDS {
                settlement::compact_oldest_complete_turn(state)?;
            }
            state
                .dispatch_records
                .insert(record.attempt_id.clone(), record.clone());
            state.dispatch_order.push_back(record.attempt_id);
            Ok(())
        })
        .map_err(host_error)
    }

    fn record(&self, record: PromptRuntimeTerminalRecordV1) -> Result<(), PromptRuntimeHostError> {
        record.validate().map_err(|error| {
            PromptRuntimeHostError::new("agentd_prompt_runtime_terminal_invalid", error.to_string())
        })?;
        self.commit_state(|state| {
            let Some(dispatch) = state.dispatch_records.get(&record.attempt_id) else {
                return Err(if state.compacted.contains_attempt(&record.attempt_id) {
                    AgentdPromptRuntimeError::HistoryCompacted
                } else {
                    AgentdPromptRuntimeError::TerminalWithoutDispatch
                });
            };
            if !terminal_matches_dispatch(&record, dispatch) {
                return Err(AgentdPromptRuntimeError::TerminalBindingMismatch);
            }
            if record.completed_output.is_some() {
                state.completed_output_schema = true;
            }

            let key = dispatch_key(dispatch);
            if let Some(existing) = state.terminal_records.get(&record.attempt_id) {
                if existing == &record {
                    return Ok(());
                }
                if existing.outcome != PromptRuntimeTerminalOutcomeV1::Indeterminate
                    || !matches!(
                        record.outcome,
                        PromptRuntimeTerminalOutcomeV1::Delivered
                            | PromptRuntimeTerminalOutcomeV1::Rejected
                    )
                    || record.observed_unix_ms < existing.observed_unix_ms
                {
                    return Err(AgentdPromptRuntimeError::TerminalConflict);
                }
                state
                    .terminal_records
                    .insert(record.attempt_id.clone(), record.clone());
                if terminal_clears_stage(&record) {
                    state.staged.remove(&key);
                }
                return Ok(());
            }

            if state.terminal_records.len() >= MAX_TERMINAL_RECORDS {
                return Err(AgentdPromptRuntimeError::CapacityExceeded);
            }
            state
                .terminal_records
                .insert(record.attempt_id.clone(), record.clone());
            state.terminal_order.push_back(record.attempt_id.clone());
            if terminal_clears_stage(&record) {
                state.staged.remove(&key);
            }
            Ok(())
        })
        .map_err(host_error)
    }

    #[cfg(test)]
    pub(crate) fn fail_directory_sync_after_rename_once(&self) {
        if let Some(store) = &self.store {
            store
                .fail_directory_sync_after_rename_once
                .store(true, Ordering::Release);
        }
    }
}

#[derive(Debug)]
pub enum AgentdPromptPipelineError {
    RegistryOpen(String),
    RuntimeOpen(AgentdPromptRuntimeError),
    StatePoisoned,
    CandidateSource(String),
    Compilation(String),
    Stage(AgentdPromptRuntimeError),
}

impl fmt::Display for AgentdPromptPipelineError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for AgentdPromptPipelineError {}

/// Named Agentd composition owner for the canonical prompt-intervention path.
///
/// This facade owns no alternate optimizer or model loop. It opens the
/// authoritative durable registry, derives the optimizer candidate source from
/// that exact owner, validates canonical optimizer receipts through
/// \`compile_prompt_registry_v2\`, and stages the resulting exact realization
/// bytes into the same PromptRuntimeHost consumed by the embedded App Server.
pub struct AgentdPromptPipelineOwner {
    // Retire observations before releasing the registry and runtime owners.
    incarnation: Arc<()>,
    registry: Mutex<DurablePromptRegistry>,
    runtime: Arc<AgentdPromptRuntimeOwner>,
}

impl fmt::Debug for AgentdPromptPipelineOwner {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("AgentdPromptPipelineOwner")
            .field("runtime", &self.runtime)
            .finish_non_exhaustive()
    }
}

impl AgentdPromptPipelineOwner {
    pub fn open_state_dirs(
        registry_directory: &Path,
        runtime_directory: &Path,
        maximum_registry_records: usize,
    ) -> Result<Self, AgentdPromptPipelineError> {
        let registry =
            DurablePromptRegistry::open_state_dir(registry_directory, maximum_registry_records)
                .map_err(|error| AgentdPromptPipelineError::RegistryOpen(error.to_string()))?;
        let runtime = AgentdPromptRuntimeOwner::open_state_dir(runtime_directory)
            .map_err(AgentdPromptPipelineError::RuntimeOpen)?;
        Ok(Self {
            incarnation: Arc::new(()),
            registry: Mutex::new(registry),
            runtime: Arc::new(runtime),
        })
    }

    #[must_use]
    pub fn runtime_owner(&self) -> Arc<AgentdPromptRuntimeOwner> {
        Arc::clone(&self.runtime)
    }

    /// Enumerate candidates from this owner's exact current durable registry.
    pub fn enumerate_candidates(
        &self,
        request: PromptEnumerationRequestV1,
    ) -> Result<EnumeratedPromptCandidatesV1, AgentdPromptPipelineError> {
        let registry = self
            .registry
            .lock()
            .map_err(|_| AgentdPromptPipelineError::StatePoisoned)?;
        let current = registry
            .registry()
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))?;
        enumerate_factors_v1(current, request)
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))
    }

    #[allow(clippy::too_many_arguments)]
    pub fn compile_and_stage(
        &self,
        thread_id: &str,
        turn_id: &str,
        model: &str,
        requested_deadline_ms: u64,
        portfolio: &SelectedPromptPortfolioV1,
        exercise_request: &PromptExerciseRequestV1,
        compilation_request: PromptRegistryCompilationRequestV2,
        tokenizer: &impl codex_hepta_context_compiler::ExactTokenizerV2,
    ) -> Result<PromptRuntimeStageDisposition, AgentdPromptPipelineError> {
        let compiled = self.compile_current_context(
            portfolio,
            exercise_request,
            compilation_request,
            tokenizer,
        )?;
        self.stage_current_context(
            thread_id,
            turn_id,
            model,
            requested_deadline_ms,
            &compiled,
            exercise_request,
        )
    }
}

fn terminal_clears_stage(record: &PromptRuntimeTerminalRecordV1) -> bool {
    matches!(record.outcome, PromptRuntimeTerminalOutcomeV1::Rejected)
        || (record.outcome == PromptRuntimeTerminalOutcomeV1::Delivered
            && record.end_turn == Some(true))
}

fn dispatch_key(record: &PromptRuntimeDispatchRecordV1) -> PromptRuntimeKey {
    PromptRuntimeKey {
        thread_id: record.thread_id.clone(),
        turn_id: record.turn_id.clone(),
    }
}

fn terminal_key(record: &PromptRuntimeTerminalRecordV1) -> PromptRuntimeKey {
    PromptRuntimeKey {
        thread_id: record.thread_id.clone(),
        turn_id: record.turn_id.clone(),
    }
}

fn dispatch_matches_attachment(
    dispatch: &PromptRuntimeDispatchRecordV1,
    attachment: &PromptRuntimeAttachmentV1,
) -> bool {
    dispatch.compilation_id == attachment.compilation_id
        && dispatch.context_attachment_digest == attachment.context_attachment_digest
        && dispatch.context_payload_digest == attachment.context_payload_digest
        && dispatch.source_binding_digest == attachment.source_binding_digest
}

fn terminal_matches_dispatch(
    terminal: &PromptRuntimeTerminalRecordV1,
    dispatch: &PromptRuntimeDispatchRecordV1,
) -> bool {
    terminal.compilation_id == dispatch.compilation_id
        && terminal.context_attachment_digest == dispatch.context_attachment_digest
        && terminal.context_payload_digest == dispatch.context_payload_digest
        && terminal.source_binding_digest == dispatch.source_binding_digest
        && terminal.thread_id == dispatch.thread_id
        && terminal.turn_id == dispatch.turn_id
        && terminal.attempt_id == dispatch.attempt_id
        && terminal.request_binding_id == dispatch.request_binding_id
        && terminal.provider_request_digest == dispatch.provider_request_digest
}

fn has_unresolved_dispatch(state: &PromptRuntimeState, key: &PromptRuntimeKey) -> bool {
    state.dispatch_records.values().any(|dispatch| {
        if &dispatch_key(dispatch) != key {
            return false;
        }
        match state.terminal_records.get(&dispatch.attempt_id) {
            None => true,
            Some(terminal) => terminal.outcome == PromptRuntimeTerminalOutcomeV1::Indeterminate,
        }
    })
}

fn validate_state(state: &PromptRuntimeState) -> Result<(), AgentdPromptRuntimeError> {
    recovery::validate_canonical_state(state)?;
    learning::validate_learning_state(state)?;
    if (!state.compaction_schema && !state.compacted.is_empty())
        || state.staged.len() > MAX_STAGED_TURNS
        || state.dispatch_records.len() > MAX_DISPATCH_RECORDS
        || state.terminal_records.len() > MAX_TERMINAL_RECORDS
        || state.dispatch_order.len() != state.dispatch_records.len()
        || state.terminal_order.len() != state.terminal_records.len()
        || (!state.completed_output_schema
            && state
                .terminal_records
                .values()
                .any(|record| record.completed_output.is_some()))
    {
        return Err(AgentdPromptRuntimeError::CorruptState);
    }
    for (key, attachment) in &state.staged {
        if state.compacted.contains_turn(key) {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        attachment
            .validate()
            .map_err(|_| AgentdPromptRuntimeError::CorruptState)?;
    }

    let dispatch_order = state
        .dispatch_order
        .iter()
        .cloned()
        .collect::<BTreeSet<_>>();
    let terminal_order = state
        .terminal_order
        .iter()
        .cloned()
        .collect::<BTreeSet<_>>();
    if dispatch_order.len() != state.dispatch_order.len()
        || terminal_order.len() != state.terminal_order.len()
        || state
            .dispatch_records
            .keys()
            .any(|attempt| !dispatch_order.contains(attempt))
        || state
            .terminal_records
            .keys()
            .any(|attempt| !terminal_order.contains(attempt))
    {
        return Err(AgentdPromptRuntimeError::CorruptState);
    }

    let finalized_keys = state
        .terminal_records
        .values()
        .filter(|terminal| terminal_clears_stage(terminal))
        .map(terminal_key)
        .collect::<BTreeSet<_>>();
    let mut unresolved_keys = BTreeSet::new();
    for dispatch in state.dispatch_records.values() {
        if state.compacted.contains_attempt(&dispatch.attempt_id)
            || state.compacted.contains_turn(&dispatch_key(dispatch))
        {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        dispatch
            .validate()
            .map_err(|_| AgentdPromptRuntimeError::CorruptState)?;
        let key = dispatch_key(dispatch);
        let terminal = state.terminal_records.get(&dispatch.attempt_id);
        if let Some(terminal) = terminal {
            terminal
                .validate()
                .map_err(|_| AgentdPromptRuntimeError::CorruptState)?;
            if !terminal_matches_dispatch(terminal, dispatch) {
                return Err(AgentdPromptRuntimeError::CorruptState);
            }
        }
        let unresolved = terminal.is_none()
            || terminal.is_some_and(|value| {
                value.outcome == PromptRuntimeTerminalOutcomeV1::Indeterminate
            });
        if unresolved && finalized_keys.contains(&key) {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        let stage_required = unresolved || !finalized_keys.contains(&key);
        if stage_required {
            let Some(staged) = state.staged.get(&key) else {
                return Err(AgentdPromptRuntimeError::CorruptState);
            };
            if !dispatch_matches_attachment(dispatch, staged) {
                return Err(AgentdPromptRuntimeError::CorruptState);
            }
        }
        if unresolved && !unresolved_keys.insert(key) {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
    }
    for terminal in state.terminal_records.values() {
        if !state.dispatch_records.contains_key(&terminal.attempt_id) {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        if terminal_key(terminal)
            != dispatch_key(
                state
                    .dispatch_records
                    .get(&terminal.attempt_id)
                    .ok_or(AgentdPromptRuntimeError::CorruptState)?,
            )
        {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
    }
    Ok(())
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredPromptRuntimeState {
    schema: u32,
    staged: Vec<StoredStage>,
    dispatches: Vec<StoredDispatch>,
    terminals: Vec<StoredTerminal>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    canonical_runs: Vec<CanonicalRunCheckpoint>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    canonical_learning: Vec<StoredCanonicalLearningIntent>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    compacted: Option<Vec<settlement::StoredCompactedAttempt>>,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredStage {
    thread_id: String,
    turn_id: String,
    attachment: StoredAttachment,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredAttachment {
    compilation_id: String,
    context_attachment_digest: [u8; 32],
    context_payload_digest: [u8; 32],
    model: String,
    deadline_ms: u64,
    developer_fragments: Vec<String>,
    source_binding_digest: [u8; 32],
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredDispatch {
    compilation_id: String,
    context_attachment_digest: [u8; 32],
    context_payload_digest: [u8; 32],
    source_binding_digest: [u8; 32],
    thread_id: String,
    turn_id: String,
    attempt_id: String,
    request_binding_id: String,
    provider_request_digest: [u8; 32],
    dispatched_unix_ms: u64,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredTerminal {
    compilation_id: String,
    context_attachment_digest: [u8; 32],
    context_payload_digest: [u8; 32],
    source_binding_digest: [u8; 32],
    thread_id: String,
    turn_id: String,
    attempt_id: String,
    request_binding_id: String,
    provider_request_digest: [u8; 32],
    outcome: u8,
    end_turn: Option<bool>,
    terminal_reason_code: Option<String>,
    delivery_observation: Option<StoredObservation>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    completed_output: Option<StoredCompletedOutput>,
    observed_unix_ms: u64,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredObservation {
    compilation_id: String,
    provider_request_digest: [u8; 32],
    delivered: bool,
    rejected_reason: Option<String>,
    observed_token_positions: Option<Vec<u32>>,
    truncation_observed: bool,
}

struct PromptRuntimeStore {
    #[cfg(not(windows))]
    root: PathBuf,
    _lock: File,
    // Windows child files must always resolve beneath one retained, ACL-
    // checked, non-reparse directory handle. Plain paths would be unsafe.
    #[cfg(windows)]
    secure_root: File,
    #[cfg(test)]
    fail_directory_sync_after_rename_once: AtomicBool,
}

impl Drop for PromptRuntimeStore {
    fn drop(&mut self) {
        // A concurrent fork may retain this file description until exec.
        // The lock belongs to this owner, not to the inherited descriptor.
        let _ = self._lock.unlock();
    }
}

impl PromptRuntimeStore {
    fn open(directory: &Path) -> Result<(Self, PromptRuntimeState), AgentdPromptRuntimeError> {
        #[cfg(windows)]
        let secure_root = codex_utils_path::open_private_state_directory(directory)
            .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
        #[cfg(not(windows))]
        prepare_state_directory(directory)?;
        #[cfg(windows)]
        let lock = codex_utils_path::open_private_state_child(
            &secure_root,
            LOCK_FILE,
            codex_utils_path::PrivateFileAccess::Create,
        )
        .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
        #[cfg(not(windows))]
        let lock = {
            let lock_path = directory.join(LOCK_FILE);
            let file = OpenOptions::new()
                .create(true)
                .truncate(false)
                .read(true)
                .write(true)
                .open(&lock_path)
                .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
            set_private_file_permissions(&lock_path)?;
            file
        };
        lock.try_lock()
            .map_err(|_| AgentdPromptRuntimeError::StateLocked)?;
        let store = Self {
            #[cfg(not(windows))]
            root: directory.to_path_buf(),
            _lock: lock,
            #[cfg(windows)]
            secure_root,
            #[cfg(test)]
            fail_directory_sync_after_rename_once: AtomicBool::new(false),
        };
        #[cfg(windows)]
        let exists = codex_utils_path::private_state_child_exists(&store.secure_root, STATE_FILE)
            .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
        #[cfg(not(windows))]
        let exists = directory.join(STATE_FILE).exists();
        if !exists {
            return Ok((store, PromptRuntimeState::default()));
        }
        #[cfg(windows)]
        let state_file = codex_utils_path::open_private_state_child(
            &store.secure_root,
            STATE_FILE,
            codex_utils_path::PrivateFileAccess::Read,
        )
        .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
        #[cfg(not(windows))]
        let state_file = File::open(directory.join(STATE_FILE))
            .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
        let mut bytes = Vec::new();
        state_file
            .take(MAX_DURABLE_STATE_BYTES + 1)
            .read_to_end(&mut bytes)
            .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
        if u64::try_from(bytes.len()).unwrap_or(u64::MAX) > MAX_DURABLE_STATE_BYTES {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        let stored: StoredPromptRuntimeState =
            serde_json::from_slice(&bytes).map_err(|_| AgentdPromptRuntimeError::CorruptState)?;
        let state = restore_state(stored)?;
        Ok((store, state))
    }

    fn persist(&self, state: &PromptRuntimeState) -> Result<(), AgentdPromptRuntimeError> {
        let stored = stored_state(state);
        let bytes =
            serde_json::to_vec(&stored).map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
        if u64::try_from(bytes.len()).unwrap_or(u64::MAX) > MAX_DURABLE_STATE_BYTES {
            return Err(AgentdPromptRuntimeError::CapacityExceeded);
        }
        #[cfg(windows)]
        let mut next = {
            let file = codex_utils_path::open_private_state_child(
                &self.secure_root,
                NEXT_FILE,
                codex_utils_path::PrivateFileAccess::Create,
            )
            .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
            file.set_len(0)
                .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
            file
        };
        #[cfg(not(windows))]
        let mut next = {
            let next_path = self.root.join(NEXT_FILE);
            let file = OpenOptions::new()
                .create(true)
                .truncate(true)
                .write(true)
                .open(&next_path)
                .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
            set_private_file_permissions(&next_path)?;
            file
        };
        next.write_all(&bytes)
            .and_then(|()| next.sync_all())
            .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
        // Drop the open source handle before rename; MSVC can forbid deletion
        // of a still-open file even when its contents were fully fsynced.
        drop(next);
        #[cfg(windows)]
        codex_utils_path::replace_private_state_child(&self.secure_root, NEXT_FILE, STATE_FILE)
            .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
        #[cfg(not(windows))]
        std::fs::rename(self.root.join(NEXT_FILE), self.root.join(STATE_FILE))
            .map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
        #[cfg(test)]
        if self
            .fail_directory_sync_after_rename_once
            .swap(false, Ordering::AcqRel)
        {
            return Err(AgentdPromptRuntimeError::IndeterminateDurability);
        }
        #[cfg(windows)]
        {
            // The native private-owner replace uses MOVEFILE_WRITE_THROUGH;
            // no directory-fsync success is fabricated on Windows.
            Ok(())
        }
        #[cfg(not(windows))]
        sync_state_directory(&self.root)
    }
}

fn stored_state(state: &PromptRuntimeState) -> StoredPromptRuntimeState {
    StoredPromptRuntimeState {
        schema: state_format::stored_schema(state),
        staged: state
            .staged
            .iter()
            .map(|(key, attachment)| StoredStage {
                thread_id: key.thread_id.clone(),
                turn_id: key.turn_id.clone(),
                attachment: stored_attachment(attachment),
            })
            .collect(),
        dispatches: state
            .dispatch_order
            .iter()
            .filter_map(|attempt| state.dispatch_records.get(attempt))
            .map(stored_dispatch)
            .collect(),
        terminals: state
            .terminal_order
            .iter()
            .filter_map(|attempt| state.terminal_records.get(attempt))
            .map(stored_terminal)
            .collect(),
        canonical_runs: state.canonical_runs.values().cloned().collect(),
        canonical_learning: state.canonical_learning.values().cloned().collect(),
        compacted: state.compaction_schema.then(|| state.compacted.stored()),
    }
}

fn restore_state(
    stored: StoredPromptRuntimeState,
) -> Result<PromptRuntimeState, AgentdPromptRuntimeError> {
    let (schema, compaction_schema) = state_format::restore_schema(&stored)?;
    let compacted = match stored.compacted {
        Some(records) => settlement::CompactedHistory::from_stored(records)?,
        None => settlement::CompactedHistory::default(),
    };
    if !matches!(
        schema,
        PROMPT_RUNTIME_SCHEMA
            | recovery::LEGACY_CANONICAL_RUNTIME_SCHEMA
            | recovery::CANONICAL_RUNTIME_SCHEMA
            | COMPLETED_OUTPUT_RUNTIME_SCHEMA
            | CANONICAL_COMPLETED_OUTPUT_RUNTIME_SCHEMA
            | recovery::POLICY_ACK_RUNTIME_SCHEMA
            | recovery::POLICY_ACK_COMPLETED_RUNTIME_SCHEMA
            | learning::LEARNING_INTENT_RUNTIME_SCHEMA
    ) || (matches!(
        schema,
        PROMPT_RUNTIME_SCHEMA | COMPLETED_OUTPUT_RUNTIME_SCHEMA
    ) && !stored.canonical_runs.is_empty())
        || (schema != learning::LEARNING_INTENT_RUNTIME_SCHEMA
            && !stored.canonical_learning.is_empty())
        || stored.canonical_learning.len() > MAX_TERMINAL_RECORDS
        || stored.canonical_runs.len() > recovery::MAX_CANONICAL_CHECKPOINTS
        || stored.staged.len() > MAX_STAGED_TURNS
        || stored.dispatches.len() > MAX_DISPATCH_RECORDS
        || stored.terminals.len() > MAX_TERMINAL_RECORDS
    {
        return Err(AgentdPromptRuntimeError::CorruptState);
    }
    let mut state = PromptRuntimeState {
        compacted,
        compaction_schema,
        ..PromptRuntimeState::default()
    };
    state.canonical_schema = matches!(
        schema,
        recovery::LEGACY_CANONICAL_RUNTIME_SCHEMA
            | recovery::CANONICAL_RUNTIME_SCHEMA
            | CANONICAL_COMPLETED_OUTPUT_RUNTIME_SCHEMA
            | recovery::POLICY_ACK_RUNTIME_SCHEMA
            | recovery::POLICY_ACK_COMPLETED_RUNTIME_SCHEMA
            | learning::LEARNING_INTENT_RUNTIME_SCHEMA
    );
    state.completed_output_schema = matches!(
        schema,
        COMPLETED_OUTPUT_RUNTIME_SCHEMA
            | CANONICAL_COMPLETED_OUTPUT_RUNTIME_SCHEMA
            | recovery::POLICY_ACK_COMPLETED_RUNTIME_SCHEMA
            | learning::LEARNING_INTENT_RUNTIME_SCHEMA
    );
    state.policy_ack_schema = matches!(
        schema,
        recovery::POLICY_ACK_RUNTIME_SCHEMA
            | recovery::POLICY_ACK_COMPLETED_RUNTIME_SCHEMA
            | learning::LEARNING_INTENT_RUNTIME_SCHEMA
    );
    state.learning_intent_schema = schema == learning::LEARNING_INTENT_RUNTIME_SCHEMA;
    for intent in stored.canonical_learning {
        if state
            .canonical_learning
            .insert(intent.attempt_id().to_owned(), intent)
            .is_some()
        {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
    }
    for checkpoint in stored.canonical_runs {
        if state
            .canonical_runs
            .insert(checkpoint.key(), checkpoint)
            .is_some()
        {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
    }
    for stored_stage in stored.staged {
        let key = PromptRuntimeKey {
            thread_id: stored_stage.thread_id,
            turn_id: stored_stage.turn_id,
        };
        let attachment = restore_attachment(stored_stage.attachment)?;
        if state.staged.insert(key, attachment).is_some() {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
    }
    for stored_dispatch in stored.dispatches {
        let dispatch = restore_dispatch(stored_dispatch)?;
        let attempt = dispatch.attempt_id.clone();
        if state
            .dispatch_records
            .insert(attempt.clone(), dispatch)
            .is_some()
        {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        state.dispatch_order.push_back(attempt);
    }
    for stored_terminal in stored.terminals {
        let terminal = restore_terminal(stored_terminal)?;
        let attempt = terminal.attempt_id.clone();
        if state
            .terminal_records
            .insert(attempt.clone(), terminal)
            .is_some()
        {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        state.terminal_order.push_back(attempt);
    }
    validate_state(&state)?;
    Ok(state)
}

fn stored_attachment(value: &PromptRuntimeAttachmentV1) -> StoredAttachment {
    StoredAttachment {
        compilation_id: value.compilation_id.to_string(),
        context_attachment_digest: value.context_attachment_digest.into_array(),
        context_payload_digest: value.context_payload_digest.into_array(),
        model: value.model.clone(),
        deadline_ms: value.deadline_ms,
        developer_fragments: value
            .developer_fragments
            .iter()
            .map(|fragment| fragment.text.clone())
            .collect(),
        source_binding_digest: value.source_binding_digest.into_array(),
    }
}

fn restore_attachment(
    stored: StoredAttachment,
) -> Result<PromptRuntimeAttachmentV1, AgentdPromptRuntimeError> {
    let fragments = stored
        .developer_fragments
        .into_iter()
        .map(|text| {
            PromptRuntimeDeveloperFragmentV1::new(text)
                .map_err(|_| AgentdPromptRuntimeError::CorruptState)
        })
        .collect::<Result<Vec<_>, _>>()?;
    let attachment = PromptRuntimeAttachmentV1::new(
        parse_id(stored.compilation_id)?,
        Digest32::from_array(stored.context_attachment_digest),
        Digest32::from_array(stored.context_payload_digest),
        stored.model,
        stored.deadline_ms,
        fragments,
    )
    .map_err(|_| AgentdPromptRuntimeError::CorruptState)?;
    if attachment.source_binding_digest != Digest32::from_array(stored.source_binding_digest) {
        return Err(AgentdPromptRuntimeError::CorruptState);
    }
    Ok(attachment)
}

fn stored_dispatch(value: &PromptRuntimeDispatchRecordV1) -> StoredDispatch {
    StoredDispatch {
        compilation_id: value.compilation_id.to_string(),
        context_attachment_digest: value.context_attachment_digest.into_array(),
        context_payload_digest: value.context_payload_digest.into_array(),
        source_binding_digest: value.source_binding_digest.into_array(),
        thread_id: value.thread_id.clone(),
        turn_id: value.turn_id.clone(),
        attempt_id: value.attempt_id.clone(),
        request_binding_id: value.request_binding_id.clone(),
        provider_request_digest: value.provider_request_digest.into_array(),
        dispatched_unix_ms: value.dispatched_unix_ms,
    }
}

fn restore_dispatch(
    stored: StoredDispatch,
) -> Result<PromptRuntimeDispatchRecordV1, AgentdPromptRuntimeError> {
    let value = PromptRuntimeDispatchRecordV1 {
        compilation_id: parse_id(stored.compilation_id)?,
        context_attachment_digest: Digest32::from_array(stored.context_attachment_digest),
        context_payload_digest: Digest32::from_array(stored.context_payload_digest),
        source_binding_digest: Digest32::from_array(stored.source_binding_digest),
        thread_id: stored.thread_id,
        turn_id: stored.turn_id,
        attempt_id: stored.attempt_id,
        request_binding_id: stored.request_binding_id,
        provider_request_digest: Digest32::from_array(stored.provider_request_digest),
        dispatched_unix_ms: stored.dispatched_unix_ms,
    };
    value
        .validate()
        .map_err(|_| AgentdPromptRuntimeError::CorruptState)?;
    Ok(value)
}

fn stored_terminal(value: &PromptRuntimeTerminalRecordV1) -> StoredTerminal {
    StoredTerminal {
        compilation_id: value.compilation_id.to_string(),
        context_attachment_digest: value.context_attachment_digest.into_array(),
        context_payload_digest: value.context_payload_digest.into_array(),
        source_binding_digest: value.source_binding_digest.into_array(),
        thread_id: value.thread_id.clone(),
        turn_id: value.turn_id.clone(),
        attempt_id: value.attempt_id.clone(),
        request_binding_id: value.request_binding_id.clone(),
        provider_request_digest: value.provider_request_digest.into_array(),
        outcome: terminal_outcome_code(value.outcome),
        end_turn: value.end_turn,
        terminal_reason_code: value.terminal_reason_code.clone(),
        delivery_observation: value.delivery_observation.as_ref().map(stored_observation),
        completed_output: value
            .completed_output
            .as_ref()
            .map(StoredCompletedOutput::from),
        observed_unix_ms: value.observed_unix_ms,
    }
}

fn restore_terminal(
    stored: StoredTerminal,
) -> Result<PromptRuntimeTerminalRecordV1, AgentdPromptRuntimeError> {
    let value = PromptRuntimeTerminalRecordV1 {
        compilation_id: parse_id(stored.compilation_id)?,
        context_attachment_digest: Digest32::from_array(stored.context_attachment_digest),
        context_payload_digest: Digest32::from_array(stored.context_payload_digest),
        source_binding_digest: Digest32::from_array(stored.source_binding_digest),
        thread_id: stored.thread_id,
        turn_id: stored.turn_id,
        attempt_id: stored.attempt_id,
        request_binding_id: stored.request_binding_id,
        provider_request_digest: Digest32::from_array(stored.provider_request_digest),
        outcome: decode_terminal_outcome(stored.outcome)?,
        end_turn: stored.end_turn,
        terminal_reason_code: stored.terminal_reason_code,
        delivery_observation: stored
            .delivery_observation
            .map(restore_observation)
            .transpose()?,
        completed_output: stored
            .completed_output
            .map(PromptRuntimeCompletedOutputV1::from),
        observed_unix_ms: stored.observed_unix_ms,
    };
    value
        .validate()
        .map_err(|_| AgentdPromptRuntimeError::CorruptState)?;
    Ok(value)
}

fn stored_observation(value: &PromptDeliveryObservationV1) -> StoredObservation {
    StoredObservation {
        compilation_id: value.compilation_id.to_string(),
        provider_request_digest: value.provider_request_digest.into_array(),
        delivered: value.delivered,
        rejected_reason: value
            .rejected_reason
            .as_ref()
            .map(|reason| reason.as_str().to_owned()),
        observed_token_positions: value.observed_token_positions.clone(),
        truncation_observed: value.truncation_observed,
    }
}

fn restore_observation(
    stored: StoredObservation,
) -> Result<PromptDeliveryObservationV1, AgentdPromptRuntimeError> {
    let rejected_reason = stored
        .rejected_reason
        .map(|reason| {
            PromptDeliveryRejectReasonV1::new(parse_id(reason)?)
                .map_err(|_| AgentdPromptRuntimeError::CorruptState)
        })
        .transpose()?;
    let value = PromptDeliveryObservationV1 {
        compilation_id: parse_id(stored.compilation_id)?,
        provider_request_digest: Digest32::from_array(stored.provider_request_digest),
        delivered: stored.delivered,
        rejected_reason,
        observed_token_positions: stored.observed_token_positions,
        truncation_observed: stored.truncation_observed,
    };
    value
        .validate()
        .map_err(|_| AgentdPromptRuntimeError::CorruptState)?;
    Ok(value)
}

const fn terminal_outcome_code(value: PromptRuntimeTerminalOutcomeV1) -> u8 {
    match value {
        PromptRuntimeTerminalOutcomeV1::Delivered => 0,
        PromptRuntimeTerminalOutcomeV1::Rejected => 1,
        PromptRuntimeTerminalOutcomeV1::NotDispatched => 2,
        PromptRuntimeTerminalOutcomeV1::Indeterminate => 3,
    }
}

fn decode_terminal_outcome(
    value: u8,
) -> Result<PromptRuntimeTerminalOutcomeV1, AgentdPromptRuntimeError> {
    match value {
        0 => Ok(PromptRuntimeTerminalOutcomeV1::Delivered),
        1 => Ok(PromptRuntimeTerminalOutcomeV1::Rejected),
        2 => Ok(PromptRuntimeTerminalOutcomeV1::NotDispatched),
        3 => Ok(PromptRuntimeTerminalOutcomeV1::Indeterminate),
        _ => Err(AgentdPromptRuntimeError::CorruptState),
    }
}

fn parse_id(value: String) -> Result<StableId, AgentdPromptRuntimeError> {
    StableId::new(value).map_err(|_| AgentdPromptRuntimeError::CorruptState)
}

#[cfg(not(windows))]
fn prepare_state_directory(path: &Path) -> Result<(), AgentdPromptRuntimeError> {
    if let Err(error) = std::fs::create_dir(path)
        && error.kind() != std::io::ErrorKind::AlreadyExists
    {
        return Err(AgentdPromptRuntimeError::Unavailable);
    }
    let metadata =
        std::fs::symlink_metadata(path).map_err(|_| AgentdPromptRuntimeError::Unavailable)?;
    if !metadata.is_dir() || metadata.file_type().is_symlink() {
        return Err(AgentdPromptRuntimeError::CorruptState);
    }
    set_private_directory_permissions(path)
}

#[cfg(unix)]
fn set_private_directory_permissions(path: &Path) -> Result<(), AgentdPromptRuntimeError> {
    use std::os::unix::fs::PermissionsExt;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))
        .map_err(|_| AgentdPromptRuntimeError::Unavailable)
}

#[cfg(all(not(unix), not(windows)))]
fn set_private_directory_permissions(_path: &Path) -> Result<(), AgentdPromptRuntimeError> {
    Ok(())
}

#[cfg(unix)]
fn set_private_file_permissions(path: &Path) -> Result<(), AgentdPromptRuntimeError> {
    use std::os::unix::fs::PermissionsExt;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))
        .map_err(|_| AgentdPromptRuntimeError::Unavailable)
}

#[cfg(all(not(unix), not(windows)))]
fn set_private_file_permissions(_path: &Path) -> Result<(), AgentdPromptRuntimeError> {
    Ok(())
}

#[cfg(unix)]
fn sync_state_directory(path: &Path) -> Result<(), AgentdPromptRuntimeError> {
    File::open(path)
        .and_then(|directory| directory.sync_all())
        .map_err(|_| AgentdPromptRuntimeError::IndeterminateDurability)
}

#[cfg(all(not(unix), not(windows)))]
fn sync_state_directory(_path: &Path) -> Result<(), AgentdPromptRuntimeError> {
    Ok(())
}

fn validate_thread_id(thread_id: &str) -> Result<(), AgentdPromptRuntimeError> {
    if thread_id.is_empty() || thread_id.len() > 256 || thread_id.as_bytes().contains(&0) {
        return Err(AgentdPromptRuntimeError::InvalidTurnId);
    }
    Ok(())
}

fn validate_turn_id(turn_id: &str) -> Result<(), AgentdPromptRuntimeError> {
    if turn_id.is_empty() || turn_id.len() > 256 || turn_id.as_bytes().contains(&0) {
        return Err(AgentdPromptRuntimeError::InvalidTurnId);
    }
    Ok(())
}

fn validate_model(model: &str) -> Result<(), AgentdPromptRuntimeError> {
    if model.is_empty() || model.len() > 256 || model.as_bytes().contains(&0) {
        return Err(AgentdPromptRuntimeError::InvalidModel);
    }
    Ok(())
}

fn host_error(error: AgentdPromptRuntimeError) -> PromptRuntimeHostError {
    PromptRuntimeHostError::new("agentd_prompt_runtime_error", error.to_string())
}

#[cfg(test)]
#[path = "prompt_runtime_tests.rs"]
mod tests;
#[cfg(test)]
pub(crate) use tests::canonical_prompt_fixture;
#[cfg(test)]
#[path = "prompt_runtime_memory_fixture.rs"]
mod canonical_memory_fixture;
#[cfg(test)]
pub(crate) use canonical_memory_fixture::CANONICAL_PROMPT_TEXT;
#[cfg(test)]
pub(crate) use canonical_memory_fixture::advance_canonical_prompt_fixture;
#[cfg(test)]
pub(crate) use canonical_memory_fixture::canonical_memory_prompt_fixture;

#[cfg(test)]
#[path = "prompt_runtime_settlement_tests.rs"]
mod settlement_tests;
