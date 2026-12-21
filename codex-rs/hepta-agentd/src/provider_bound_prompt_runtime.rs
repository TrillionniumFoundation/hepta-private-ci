//! Durable Agentd runtime for strict provider-bound context delivery.
//!
//! A dispatch claim is committed before exact provider request bytes leave the
//! process. The returned lease contains those already-attested bytes; callers
//! must submit them without reconstruction. A crash after the durable claim and
//! before a terminal receipt leaves an unresolved attempt that blocks blind
//! retry until reconciliation is durably recorded. Durable records contain
//! request identity and length only; an unclaimed recovered stage must be
//! rehydrated from the same validated preparation before it can dispatch.

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;
use std::path::Path;
use std::sync::Mutex;
use std::sync::PoisonError;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_hepta_context_compiler::ContextDeliveryDispositionV2;
use codex_hepta_context_compiler::provider_bound::ProviderBoundDeliveryReceiptV2;
use codex_hepta_intelligence::PreparedProviderBoundPromptV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[path = "provider_bound_prompt_stage.rs"]
mod stage;
#[path = "provider_bound_prompt_store.rs"]
mod store;

pub use stage::ProviderBoundDispatchLeaseV2;
pub use stage::ProviderBoundPromptStageV2;
use store::ProviderBoundRuntimeStoreV2;

const RUNTIME_SCHEMA: u32 = 2;
const STATE_FILE: &str = "provider-bound-prompt-runtime.json";
const NEXT_FILE: &str = "provider-bound-prompt-runtime.next";
const LOCK_FILE: &str = "provider-bound-prompt-runtime.lock";
const MAX_RUNTIME_ENTRIES: usize = 256;
const MAX_DURABLE_STATE_BYTES: u64 = 96 * 1024 * 1024;
const STAGE_DOMAIN: &[u8] = b"hepta.agentd-provider-bound-stage.v2\0";
const CLAIM_DOMAIN: &[u8] = b"hepta.agentd-provider-bound-dispatch-claim.v2\0";
const TERMINAL_DOMAIN: &[u8] = b"hepta.agentd-provider-bound-terminal.v2\0";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProviderBoundStageDispositionV2 {
    Inserted,
    Unchanged,
    Rehydrated,
    ReplacedGeneration,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProviderBoundDispatchDispositionV2 {
    Claimed,
    ExistingClaim,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProviderBoundTerminalDispositionV2 {
    Recorded,
    Unchanged,
    Reconciled,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AgentdProviderBoundPromptRuntimeErrorV2 {
    InvalidDispatchId,
    InvalidAttemptId,
    InvalidGeneration,
    InvalidTime,
    EmptyDigest(&'static str),
    RequestMissing,
    RequestTooLarge,
    RequestDigestMismatch,
    RecompileRequired,
    StageDigestMismatch,
    ClaimDigestMismatch,
    TerminalDigestMismatch,
    StageNotFound,
    StageConflict,
    StaleGeneration,
    DispatchConflict,
    TerminalWithoutDispatch,
    TerminalBindingMismatch,
    TerminalConflict,
    TerminalAlreadyRecorded,
    IndeterminatePending,
    CapacityExceeded,
    CorruptState,
    StateLocked,
    StatePoisoned,
    Unavailable,
    IndeterminateDurability,
    ReopenRequired,
    SourceAuthorityGranted,
}

impl fmt::Display for AgentdProviderBoundPromptRuntimeErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for AgentdProviderBoundPromptRuntimeErrorV2 {}

#[derive(Clone, Debug, Eq, PartialEq)]
struct ProviderBoundDispatchClaimV2 {
    dispatch_id: StableId,
    generation: u64,
    attempt_id: StableId,
    stage_digest: Digest32,
    claimed_at_unix_ms: u64,
    claim_digest: Digest32,
}

impl ProviderBoundDispatchClaimV2 {
    fn new(
        stage: &ProviderBoundPromptStageV2,
        attempt_id: StableId,
        claimed_at_unix_ms: u64,
    ) -> Result<Self, AgentdProviderBoundPromptRuntimeErrorV2> {
        if attempt_id.as_str().is_empty() {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::InvalidAttemptId);
        }
        if claimed_at_unix_ms == 0 {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::InvalidTime);
        }
        let mut claim = Self {
            dispatch_id: stage.dispatch_id.clone(),
            generation: stage.generation,
            attempt_id,
            stage_digest: stage.stage_digest,
            claimed_at_unix_ms,
            claim_digest: Digest32::ZERO,
        };
        claim.claim_digest = claim.compute_digest();
        claim.validate_for(stage)?;
        Ok(claim)
    }

    fn validate_for(
        &self,
        stage: &ProviderBoundPromptStageV2,
    ) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
        if self.dispatch_id != stage.dispatch_id
            || self.generation != stage.generation
            || self.stage_digest != stage.stage_digest
            || self.claimed_at_unix_ms == 0
            || self.attempt_id.as_str().is_empty()
        {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::DispatchConflict);
        }
        ensure_digest("dispatch_claim", self.claim_digest)?;
        if self.claim_digest != self.compute_digest() {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::ClaimDigestMismatch);
        }
        Ok(())
    }

    fn compute_digest(&self) -> Digest32 {
        let mut bytes = CLAIM_DOMAIN.to_vec();
        push_id(&mut bytes, &self.dispatch_id);
        push_u64(&mut bytes, self.generation);
        push_id(&mut bytes, &self.attempt_id);
        bytes.extend_from_slice(self.stage_digest.as_array());
        push_u64(&mut bytes, self.claimed_at_unix_ms);
        Digest32::of_bytes(&bytes)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct ProviderBoundTerminalRecordV2 {
    dispatch_id: StableId,
    generation: u64,
    attempt_id: StableId,
    stage_digest: Digest32,
    claim_digest: Digest32,
    preparation_digest: Digest32,
    attachment_digest: Digest32,
    canonical_serialization_proof_digest: Digest32,
    canonical_payload_digest: Digest32,
    provider_request_digest: Digest32,
    provider_request_coverage_digest: Digest32,
    wire_semantic_digest: Digest32,
    tokenizer_identity_digest: Digest32,
    tokenizer_attestation_digest: Digest32,
    delivery_receipt_digest: Digest32,
    disposition: ContextDeliveryDispositionV2,
    terminal_observed: bool,
    observed_unix_ms: u64,
    terminal_digest: Digest32,
}

impl ProviderBoundTerminalRecordV2 {
    fn from_receipt(
        stage: &ProviderBoundPromptStageV2,
        claim: &ProviderBoundDispatchClaimV2,
        receipt: &ProviderBoundDeliveryReceiptV2,
    ) -> Result<Self, AgentdProviderBoundPromptRuntimeErrorV2> {
        let mut terminal = Self {
            dispatch_id: stage.dispatch_id.clone(),
            generation: stage.generation,
            attempt_id: claim.attempt_id.clone(),
            stage_digest: stage.stage_digest,
            claim_digest: claim.claim_digest,
            preparation_digest: receipt.preparation_digest(),
            attachment_digest: receipt.attachment_digest(),
            canonical_serialization_proof_digest: receipt.canonical_serialization_proof_digest(),
            canonical_payload_digest: receipt.canonical_payload_digest(),
            provider_request_digest: receipt.provider_request_digest(),
            provider_request_coverage_digest: receipt.provider_request_coverage_digest(),
            wire_semantic_digest: receipt.wire_semantic_digest(),
            tokenizer_identity_digest: receipt.tokenizer_identity_digest(),
            tokenizer_attestation_digest: receipt.tokenizer_attestation_digest(),
            delivery_receipt_digest: receipt.receipt_digest(),
            disposition: receipt.disposition(),
            terminal_observed: receipt.terminal_observed(),
            observed_unix_ms: receipt.observed_unix_ms(),
            terminal_digest: Digest32::ZERO,
        };
        terminal.terminal_digest = terminal.compute_digest();
        terminal.validate_for(stage, claim)?;
        Ok(terminal)
    }

    fn validate_for(
        &self,
        stage: &ProviderBoundPromptStageV2,
        claim: &ProviderBoundDispatchClaimV2,
    ) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
        if self.dispatch_id != stage.dispatch_id
            || self.generation != stage.generation
            || self.attempt_id != claim.attempt_id
            || self.stage_digest != stage.stage_digest
            || self.claim_digest != claim.claim_digest
            || self.preparation_digest != stage.preparation_digest
            || self.attachment_digest != stage.attachment_digest
            || self.canonical_serialization_proof_digest
                != stage.canonical_serialization_proof_digest
            || self.canonical_payload_digest != stage.canonical_payload_digest
            || self.provider_request_digest != stage.provider_request_digest
            || self.provider_request_coverage_digest != stage.provider_request_coverage_digest
            || self.wire_semantic_digest != stage.wire_semantic_digest
            || self.tokenizer_identity_digest != stage.tokenizer_identity_digest
            || self.tokenizer_attestation_digest != stage.tokenizer_attestation_digest
            || self.observed_unix_ms < claim.claimed_at_unix_ms
        {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::TerminalBindingMismatch);
        }
        for (name, digest) in [
            ("delivery_receipt", self.delivery_receipt_digest),
            ("terminal", self.terminal_digest),
        ] {
            ensure_digest(name, digest)?;
        }
        match self.disposition {
            ContextDeliveryDispositionV2::Delivered
            | ContextDeliveryDispositionV2::Rejected
            | ContextDeliveryDispositionV2::NotDispatched => {
                if !self.terminal_observed {
                    return Err(AgentdProviderBoundPromptRuntimeErrorV2::TerminalBindingMismatch);
                }
            }
            ContextDeliveryDispositionV2::Indeterminate => {
                if self.terminal_observed {
                    return Err(AgentdProviderBoundPromptRuntimeErrorV2::TerminalBindingMismatch);
                }
            }
        }
        if self.terminal_digest != self.compute_digest() {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::TerminalDigestMismatch);
        }
        Ok(())
    }

    fn compute_digest(&self) -> Digest32 {
        let mut bytes = TERMINAL_DOMAIN.to_vec();
        push_id(&mut bytes, &self.dispatch_id);
        push_u64(&mut bytes, self.generation);
        push_id(&mut bytes, &self.attempt_id);
        for digest in [
            self.stage_digest,
            self.claim_digest,
            self.preparation_digest,
            self.attachment_digest,
            self.canonical_serialization_proof_digest,
            self.canonical_payload_digest,
            self.provider_request_digest,
            self.provider_request_coverage_digest,
            self.wire_semantic_digest,
            self.tokenizer_identity_digest,
            self.tokenizer_attestation_digest,
            self.delivery_receipt_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.push(disposition_code(self.disposition));
        bytes.push(u8::from(self.terminal_observed));
        push_u64(&mut bytes, self.observed_unix_ms);
        Digest32::of_bytes(&bytes)
    }

    fn is_final(&self) -> bool {
        self.disposition != ContextDeliveryDispositionV2::Indeterminate
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct ProviderBoundRuntimeEntryV2 {
    stage: ProviderBoundPromptStageV2,
    dispatch: Option<ProviderBoundDispatchClaimV2>,
    terminal: Option<ProviderBoundTerminalRecordV2>,
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
struct ProviderBoundRuntimeStateV2 {
    entries: BTreeMap<String, ProviderBoundRuntimeEntryV2>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProviderBoundRuntimeSnapshotV2 {
    pub dispatch_id: StableId,
    pub generation: u64,
    pub stage_digest: Digest32,
    pub provider_request_digest: Digest32,
    pub dispatch_attempt_id: Option<StableId>,
    pub dispatch_claim_digest: Option<Digest32>,
    pub terminal_receipt_digest: Option<Digest32>,
    pub terminal_disposition: Option<ContextDeliveryDispositionV2>,
}

pub struct AgentdProviderBoundPromptRuntimeV2 {
    state: Mutex<ProviderBoundRuntimeStateV2>,
    store: Option<ProviderBoundRuntimeStoreV2>,
    poisoned: AtomicBool,
}

impl fmt::Debug for AgentdProviderBoundPromptRuntimeV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        let state = self.state.lock().unwrap_or_else(PoisonError::into_inner);
        formatter
            .debug_struct("AgentdProviderBoundPromptRuntimeV2")
            .field("entries", &state.entries.len())
            .field("durable", &self.store.is_some())
            .field("requires_reopen", &self.poisoned.load(Ordering::Acquire))
            .finish()
    }
}

impl Default for AgentdProviderBoundPromptRuntimeV2 {
    fn default() -> Self {
        Self::new()
    }
}

impl AgentdProviderBoundPromptRuntimeV2 {
    #[must_use]
    pub fn new() -> Self {
        Self {
            state: Mutex::new(ProviderBoundRuntimeStateV2::default()),
            store: None,
            poisoned: AtomicBool::new(false),
        }
    }

    pub fn open_state_dir(
        directory: &Path,
    ) -> Result<Self, AgentdProviderBoundPromptRuntimeErrorV2> {
        let (store, state) = ProviderBoundRuntimeStoreV2::open(directory)?;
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

    pub fn stage_prepared(
        &self,
        dispatch_id: StableId,
        generation: u64,
        prepared: &PreparedProviderBoundPromptV2,
    ) -> Result<ProviderBoundStageDispositionV2, AgentdProviderBoundPromptRuntimeErrorV2> {
        let stage = ProviderBoundPromptStageV2::from_prepared(dispatch_id, generation, prepared)?;
        self.stage(stage)
    }

    pub fn claim_dispatch(
        &self,
        dispatch_id: &StableId,
        expected_generation: u64,
        attempt_id: StableId,
        claimed_at_unix_ms: u64,
    ) -> Result<ProviderBoundDispatchLeaseV2, AgentdProviderBoundPromptRuntimeErrorV2> {
        let key = dispatch_id.to_string();
        self.commit_state(|state| {
            let entry = state
                .entries
                .get_mut(&key)
                .ok_or(AgentdProviderBoundPromptRuntimeErrorV2::StageNotFound)?;
            if entry.stage.generation != expected_generation {
                return Err(AgentdProviderBoundPromptRuntimeErrorV2::StaleGeneration);
            }
            if entry
                .terminal
                .as_ref()
                .is_some_and(ProviderBoundTerminalRecordV2::is_final)
            {
                return Err(AgentdProviderBoundPromptRuntimeErrorV2::TerminalAlreadyRecorded);
            }
            // A claim releases request material only once. Query snapshot() for
            // an existing claim; replay requires a reconciled terminal first.
            if entry.dispatch.is_some() {
                return Err(AgentdProviderBoundPromptRuntimeErrorV2::IndeterminatePending);
            }
            let claim =
                ProviderBoundDispatchClaimV2::new(&entry.stage, attempt_id, claimed_at_unix_ms)?;
            entry.dispatch = Some(claim);
            let lease = ProviderBoundDispatchLeaseV2::from_entry(
                entry,
                ProviderBoundDispatchDispositionV2::Claimed,
            )?;
            entry.stage.exact_request_bytes = None;
            Ok(lease)
        })
    }

    pub fn record_terminal(
        &self,
        dispatch_id: &StableId,
        expected_generation: u64,
        attempt_id: &StableId,
        receipt: &ProviderBoundDeliveryReceiptV2,
    ) -> Result<ProviderBoundTerminalDispositionV2, AgentdProviderBoundPromptRuntimeErrorV2> {
        let key = dispatch_id.to_string();
        self.commit_state(|state| {
            let entry = state
                .entries
                .get_mut(&key)
                .ok_or(AgentdProviderBoundPromptRuntimeErrorV2::StageNotFound)?;
            if entry.stage.generation != expected_generation {
                return Err(AgentdProviderBoundPromptRuntimeErrorV2::StaleGeneration);
            }
            let claim = entry
                .dispatch
                .as_ref()
                .ok_or(AgentdProviderBoundPromptRuntimeErrorV2::TerminalWithoutDispatch)?;
            if &claim.attempt_id != attempt_id {
                return Err(AgentdProviderBoundPromptRuntimeErrorV2::TerminalBindingMismatch);
            }
            let terminal =
                ProviderBoundTerminalRecordV2::from_receipt(&entry.stage, claim, receipt)?;
            record_terminal(entry, terminal)
        })
    }

    pub fn snapshot(
        &self,
        dispatch_id: &StableId,
    ) -> Result<Option<ProviderBoundRuntimeSnapshotV2>, AgentdProviderBoundPromptRuntimeErrorV2>
    {
        self.ensure_available()?;
        let state = self
            .state
            .lock()
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::StatePoisoned)?;
        self.ensure_available()?;
        Ok(state
            .entries
            .get(dispatch_id.as_str())
            .map(|entry| ProviderBoundRuntimeSnapshotV2 {
                dispatch_id: entry.stage.dispatch_id.clone(),
                generation: entry.stage.generation,
                stage_digest: entry.stage.stage_digest,
                provider_request_digest: entry.stage.provider_request_digest,
                dispatch_attempt_id: entry
                    .dispatch
                    .as_ref()
                    .map(|claim| claim.attempt_id.clone()),
                dispatch_claim_digest: entry.dispatch.as_ref().map(|claim| claim.claim_digest),
                terminal_receipt_digest: entry
                    .terminal
                    .as_ref()
                    .map(|terminal| terminal.delivery_receipt_digest),
                terminal_disposition: entry.terminal.as_ref().map(|terminal| terminal.disposition),
            }))
    }

    fn stage(
        &self,
        stage: ProviderBoundPromptStageV2,
    ) -> Result<ProviderBoundStageDispositionV2, AgentdProviderBoundPromptRuntimeErrorV2> {
        stage.validate()?;
        let key = stage.dispatch_id.to_string();
        self.commit_state(|state| {
            let Some(existing) = state.entries.get_mut(&key) else {
                if state.entries.len() >= MAX_RUNTIME_ENTRIES {
                    return Err(AgentdProviderBoundPromptRuntimeErrorV2::CapacityExceeded);
                }
                state.entries.insert(
                    key,
                    ProviderBoundRuntimeEntryV2 {
                        stage,
                        dispatch: None,
                        terminal: None,
                    },
                );
                return Ok(ProviderBoundStageDispositionV2::Inserted);
            };
            if existing.stage == stage {
                return Ok(ProviderBoundStageDispositionV2::Unchanged);
            }
            if stage.generation == existing.stage.generation
                && existing.stage.same_metadata(&stage)
                && existing.stage.exact_request_bytes.is_none()
                && stage.exact_request_bytes.is_some()
            {
                if existing.dispatch.is_some() {
                    return Err(AgentdProviderBoundPromptRuntimeErrorV2::IndeterminatePending);
                }
                existing.stage.exact_request_bytes = stage.exact_request_bytes;
                return Ok(ProviderBoundStageDispositionV2::Rehydrated);
            }
            if stage.generation <= existing.stage.generation {
                return if stage.generation < existing.stage.generation {
                    Err(AgentdProviderBoundPromptRuntimeErrorV2::StaleGeneration)
                } else {
                    Err(AgentdProviderBoundPromptRuntimeErrorV2::StageConflict)
                };
            }
            if existing.dispatch.is_some()
                && !existing
                    .terminal
                    .as_ref()
                    .is_some_and(ProviderBoundTerminalRecordV2::is_final)
            {
                return Err(AgentdProviderBoundPromptRuntimeErrorV2::IndeterminatePending);
            }
            state.entries.insert(
                key,
                ProviderBoundRuntimeEntryV2 {
                    stage,
                    dispatch: None,
                    terminal: None,
                },
            );
            Ok(ProviderBoundStageDispositionV2::ReplacedGeneration)
        })
    }

    fn ensure_available(&self) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
        if self.poisoned.load(Ordering::Acquire) {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::ReopenRequired);
        }
        #[cfg(test)]
        tests::after_availability_check();
        Ok(())
    }

    fn commit_state<T>(
        &self,
        mutation: impl FnOnce(
            &mut ProviderBoundRuntimeStateV2,
        ) -> Result<T, AgentdProviderBoundPromptRuntimeErrorV2>,
    ) -> Result<T, AgentdProviderBoundPromptRuntimeErrorV2> {
        self.ensure_available()?;
        let mut current = self
            .state
            .lock()
            .map_err(|_| AgentdProviderBoundPromptRuntimeErrorV2::StatePoisoned)?;
        self.ensure_available()?;
        let mut next = current.clone();
        let result = mutation(&mut next)?;
        validate_state(&next)?;
        if next != *current {
            if let Some(store) = &self.store {
                match store.persist(&next) {
                    Ok(()) => {}
                    Err(AgentdProviderBoundPromptRuntimeErrorV2::IndeterminateDurability) => {
                        self.poisoned.store(true, Ordering::Release);
                        return Err(
                            AgentdProviderBoundPromptRuntimeErrorV2::IndeterminateDurability,
                        );
                    }
                    Err(error) => return Err(error),
                }
            }
            *current = next;
        }
        Ok(result)
    }

    #[cfg(test)]
    fn record_terminal_for_test(
        &self,
        dispatch_id: &StableId,
        expected_generation: u64,
        attempt_id: &StableId,
        disposition: ContextDeliveryDispositionV2,
        observed_unix_ms: u64,
        receipt_digest: Digest32,
    ) -> Result<ProviderBoundTerminalDispositionV2, AgentdProviderBoundPromptRuntimeErrorV2> {
        let key = dispatch_id.to_string();
        self.commit_state(|state| {
            let entry = state
                .entries
                .get_mut(&key)
                .ok_or(AgentdProviderBoundPromptRuntimeErrorV2::StageNotFound)?;
            if entry.stage.generation != expected_generation {
                return Err(AgentdProviderBoundPromptRuntimeErrorV2::StaleGeneration);
            }
            let claim = entry
                .dispatch
                .as_ref()
                .ok_or(AgentdProviderBoundPromptRuntimeErrorV2::TerminalWithoutDispatch)?;
            if &claim.attempt_id != attempt_id {
                return Err(AgentdProviderBoundPromptRuntimeErrorV2::TerminalBindingMismatch);
            }
            let terminal_observed = disposition != ContextDeliveryDispositionV2::Indeterminate;
            let mut terminal = ProviderBoundTerminalRecordV2 {
                dispatch_id: entry.stage.dispatch_id.clone(),
                generation: entry.stage.generation,
                attempt_id: claim.attempt_id.clone(),
                stage_digest: entry.stage.stage_digest,
                claim_digest: claim.claim_digest,
                preparation_digest: entry.stage.preparation_digest,
                attachment_digest: entry.stage.attachment_digest,
                canonical_serialization_proof_digest: entry
                    .stage
                    .canonical_serialization_proof_digest,
                canonical_payload_digest: entry.stage.canonical_payload_digest,
                provider_request_digest: entry.stage.provider_request_digest,
                provider_request_coverage_digest: entry.stage.provider_request_coverage_digest,
                wire_semantic_digest: entry.stage.wire_semantic_digest,
                tokenizer_identity_digest: entry.stage.tokenizer_identity_digest,
                tokenizer_attestation_digest: entry.stage.tokenizer_attestation_digest,
                delivery_receipt_digest: receipt_digest,
                disposition,
                terminal_observed,
                observed_unix_ms,
                terminal_digest: Digest32::ZERO,
            };
            terminal.terminal_digest = terminal.compute_digest();
            terminal.validate_for(&entry.stage, claim)?;
            record_terminal(entry, terminal)
        })
    }
}

fn record_terminal(
    entry: &mut ProviderBoundRuntimeEntryV2,
    terminal: ProviderBoundTerminalRecordV2,
) -> Result<ProviderBoundTerminalDispositionV2, AgentdProviderBoundPromptRuntimeErrorV2> {
    if let Some(existing) = &entry.terminal {
        if existing == &terminal {
            return Ok(ProviderBoundTerminalDispositionV2::Unchanged);
        }
        if existing.disposition == ContextDeliveryDispositionV2::Indeterminate
            && terminal.is_final()
            && terminal.observed_unix_ms >= existing.observed_unix_ms
        {
            entry.terminal = Some(terminal);
            return Ok(ProviderBoundTerminalDispositionV2::Reconciled);
        }
        return Err(AgentdProviderBoundPromptRuntimeErrorV2::TerminalConflict);
    }
    entry.terminal = Some(terminal);
    Ok(ProviderBoundTerminalDispositionV2::Recorded)
}

fn validate_state(
    state: &ProviderBoundRuntimeStateV2,
) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
    if state.entries.len() > MAX_RUNTIME_ENTRIES {
        return Err(AgentdProviderBoundPromptRuntimeErrorV2::CorruptState);
    }
    let mut resident_bytes = 0_u64;
    for (key, entry) in &state.entries {
        resident_bytes = resident_bytes
            .checked_add(
                entry
                    .stage
                    .exact_request_bytes
                    .as_ref()
                    .map_or(0, |bytes| u64::try_from(bytes.len()).unwrap_or(u64::MAX)),
            )
            .ok_or(AgentdProviderBoundPromptRuntimeErrorV2::CapacityExceeded)?;
        if resident_bytes > MAX_DURABLE_STATE_BYTES {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::CapacityExceeded);
        }
        entry.stage.validate()?;
        if key != entry.stage.dispatch_id.as_str() {
            return Err(AgentdProviderBoundPromptRuntimeErrorV2::CorruptState);
        }
        if let Some(claim) = &entry.dispatch {
            claim.validate_for(&entry.stage)?;
        }
        if let Some(terminal) = &entry.terminal {
            let claim = entry
                .dispatch
                .as_ref()
                .ok_or(AgentdProviderBoundPromptRuntimeErrorV2::CorruptState)?;
            terminal.validate_for(&entry.stage, claim)?;
        }
    }
    Ok(())
}

fn ensure_digest(
    name: &'static str,
    digest: Digest32,
) -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
    if digest.is_zero() {
        return Err(AgentdProviderBoundPromptRuntimeErrorV2::EmptyDigest(name));
    }
    Ok(())
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    push_u64(bytes, u64::try_from(raw.len()).unwrap_or(u64::MAX));
    bytes.extend_from_slice(raw);
}

fn push_u64(bytes: &mut Vec<u8>, value: u64) {
    bytes.extend_from_slice(&value.to_be_bytes());
}

const fn disposition_code(value: ContextDeliveryDispositionV2) -> u8 {
    match value {
        ContextDeliveryDispositionV2::Delivered => 0,
        ContextDeliveryDispositionV2::Rejected => 1,
        ContextDeliveryDispositionV2::NotDispatched => 2,
        ContextDeliveryDispositionV2::Indeterminate => 3,
    }
}

#[cfg(test)]
#[path = "provider_bound_prompt_runtime_tests.rs"]
mod tests;
