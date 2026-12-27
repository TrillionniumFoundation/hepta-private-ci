use std::collections::BTreeMap;

#[path = "codex_effect_owner.rs"]
mod codex_effect;

#[path = "codex_effect_persistence.rs"]
mod effect_persistence;

#[cfg(all(test, unix))]
#[path = "lane_b_instance.rs"]
pub(crate) mod instance;
#[cfg(all(test, unix))]
#[path = "lane_b_journal.rs"]
mod journal;
#[cfg(all(test, unix))]
#[derive(Clone, Copy)]
pub(crate) enum JournalOpenMode {
    Create,
    Reopen,
}

use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;

const MAX_SUPPORTED_ACTIVE_RUNS: usize = 256;
const MAX_RETAINED_RUNS: usize = 1_024;
const MAX_CANCEL_REASON_BYTES: usize = 512;
const CANCEL_ACK_TIMEOUT_MS: u64 = 3_000;
const DEADLINE_CANCEL_REASON: &str = "deadline_elapsed";

/// Pure identity projection; callers still authenticate and revalidate the owner.
pub(crate) fn revalidated_run_start_snapshot(
    record: &RunStartRecordV1,
) -> Result<RunSnapshot, AgentRunError> {
    if record.objective_function_v1_digest.is_zero()
        || record.objective_function_v1_bytes.is_empty()
    {
        return Err(AgentRunError::InvalidRunStart(
            "canonical ObjectiveFunctionV1 identity",
        ));
    }
    if record.disposition != RunStartObjectiveDispositionV1::Compiled {
        return Err(AgentRunError::InvalidRunStart("objective disposition"));
    }
    if record.admission.authority.grants_any() {
        return Err(AgentRunError::InvalidRunStart("authority"));
    }
    let deadline_ms = record
        .admission
        .deadline_unix_micros
        .checked_add(999)
        .map(|value| value / 1_000)
        .ok_or(AgentRunError::ArithmeticOverflow)?;
    Ok(RunSnapshot {
        run_id: record.snapshot.run_id.to_string(),
        request_digest: record.admission.admitted_source_digest.to_string(),
        objective_digest: record.snapshot.objective_digest.to_string(),
        body_digest: record.runtime_body_digest.to_string(),
        artifact_set_digest: record.snapshot.artifact_set_digest.to_string(),
        authority_epoch: record.snapshot.authority_epoch,
        generation: record.snapshot.generation,
        fence_digest: record.snapshot.fence_digest.to_string(),
        deadline_ms,
    })
}

#[cfg(unix)]
fn revalidated_checkpointed_run_start_snapshot(
    record: &codex_hepta_learning_ledger::checkpointed_run_start::RunStartRecordV1,
) -> Result<RunSnapshot, AgentRunError> {
    let record = crate::checkpointed_objective_host::runtime_projection(record)
        .map_err(|_| AgentRunError::InvalidRunStart("checkpointed admission proof or record"))?;
    if record.objective_function_v1_digest.is_zero()
        || record.objective_function_v1_bytes.is_empty()
    {
        return Err(AgentRunError::InvalidRunStart(
            "canonical ObjectiveFunctionV1 identity",
        ));
    }
    if record.disposition != RunStartObjectiveDispositionV1::Compiled {
        return Err(AgentRunError::InvalidRunStart("objective disposition"));
    }
    if record.admission.authority.grants_any() {
        return Err(AgentRunError::InvalidRunStart("authority"));
    }
    let deadline_ms = record.admission.deadline_unix_micros / 1_000;
    Ok(RunSnapshot {
        run_id: record.snapshot.run_id.to_string(),
        request_digest: record.admission.admitted_source_digest.to_string(),
        objective_digest: record.snapshot.objective_digest.to_string(),
        body_digest: record.runtime_body_digest.to_string(),
        artifact_set_digest: record.snapshot.artifact_set_digest.to_string(),
        authority_epoch: record.snapshot.authority_epoch,
        generation: record.snapshot.generation,
        fence_digest: record.snapshot.fence_digest.to_string(),
        deadline_ms,
    })
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum RunPhase {
    Admitted,
    ContextAttached,
    Dispatched,
    Cancelling,
    Cancelled,
    Succeeded,
    Failed,
    Indeterminate,
}

impl RunPhase {
    fn closed(self) -> bool {
        matches!(self, Self::Cancelled | Self::Succeeded | Self::Failed)
    }

    fn terminal_observed(self) -> bool {
        matches!(self, Self::Cancelled | Self::Succeeded | Self::Failed)
    }

    fn unresolved_after_dispatch(self) -> bool {
        matches!(
            self,
            Self::Dispatched | Self::Cancelling | Self::Indeterminate
        )
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
#[cfg_attr(test, derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(test, serde(deny_unknown_fields))]
pub struct RuntimeComposition {
    pub agent_id: String,
    pub supervisor_generation: u64,
    pub agentd_generation: u64,
    pub configuration_digest: String,
    pub ports_digest: String,
    pub max_active_runs: usize,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RunSnapshot {
    pub run_id: String,
    pub request_digest: String,
    pub objective_digest: String,
    pub body_digest: String,
    pub artifact_set_digest: String,
    pub authority_epoch: u64,
    pub generation: u64,
    pub fence_digest: String,
    pub deadline_ms: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContextAttachment {
    pub run_id: String,
    pub request_digest: String,
    pub objective_digest: String,
    pub body_digest: String,
    pub artifact_set_digest: String,
    pub authority_epoch: u64,
    pub generation: u64,
    pub fence_digest: String,
    pub deadline_ms: u64,
    pub context_digest: String,
    pub compilation_receipt_digest: String,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RunRecovery {
    pub snapshot: RunSnapshot,
    pub revision: u64,
    pub context_digest: String,
    pub compilation_receipt_digest: String,
    pub cancel_reason: Option<String>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RunReceipt {
    pub run_id: String,
    pub revision: u64,
    pub phase: RunPhase,
    pub context_digest: Option<String>,
    pub authority_epoch: u64,
    pub generation: u64,
    pub fence_digest: String,
    pub deadline_ms: u64,
    pub cancel_reason: Option<String>,
    pub cancel_ack_deadline_ms: Option<u64>,
    pub compilation_receipt_digest: Option<String>,
    pub terminal_observed: bool,
    pub idempotent: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CancellationDisposition {
    CancelledBeforeDispatch,
    CancellingAfterDispatch,
    AlreadyTerminal,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AgentRunError {
    InvalidIdentity(&'static str),
    InvalidDigest(&'static str),
    InvalidGeneration,
    InvalidDeadline,
    InvalidCancelReason,
    AdmissionClosed,
    DeadlineElapsed,
    CapacityExceeded,
    RunNotFound,
    Conflict,
    InvalidTransition,
    StaleRevision,
    MixedSnapshot,
    ContextRequired,
    TerminalObservationRequired,
    ArithmeticOverflow,
    InvalidRunStart(&'static str),
    EffectFrontierUnavailable,
    EffectFrontierCorrupt,
    #[cfg(all(test, unix))]
    PersistenceUnavailable,
    #[cfg(all(test, unix))]
    InstanceRequired,
    #[cfg(all(test, unix))]
    StaleInstance,
    #[cfg(all(test, unix))]
    StaleActivation,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct RunRecord {
    pub(crate) snapshot: RunSnapshot,
    pub(crate) incarnation: u64,
    #[serde(default, skip_serializing_if = "is_false")]
    pub(crate) pre_effect_aborted: bool,
    pub(crate) revision: u64,
    pub(crate) phase: RunPhase,
    pub(crate) context_digest: Option<String>,
    pub(crate) compilation_receipt_digest: Option<String>,
    pub(crate) cancel_reason: Option<String>,
    pub(crate) cancel_ack_deadline_ms: Option<u64>,
}

/// Owner-local Lane B coordinator for Agentd.
///
/// This type owns only run admission and immutable snapshot references. Codex
/// remains the thread/turn execution owner, and domain stores remain with their
/// canonical modules. Recovery can only rehydrate a previously-dispatched run
/// as indeterminate; it can never authorize redispatch.
#[derive(Debug)]
pub struct AgentRunCoordinator {
    composition: RuntimeComposition,
    runs: BTreeMap<String, RunRecord>,
    accepting_runs: bool,
    max_active_runs: usize,
    admission_sequence: u64,
    effects: Option<crate::codex_effect_journal::CodexEffectJournal>,
    effect_path: Option<std::path::PathBuf>,
    #[cfg(all(test, unix))]
    journal: Option<journal::LifecycleJournal>,
    #[cfg(all(test, unix))]
    instances: Option<instance::InstanceBook>,
    #[cfg(all(test, unix))]
    instance_permit: Option<instance::InstancePermit>,
}

impl AgentRunCoordinator {
    pub fn compose_runtime(composition: RuntimeComposition) -> Result<Self, AgentRunError> {
        validate_identity(&composition.agent_id, "agent")?;
        validate_digest(&composition.configuration_digest, "configuration")?;
        validate_digest(&composition.ports_digest, "ports")?;
        if composition.supervisor_generation == 0 || composition.agentd_generation == 0 {
            return Err(AgentRunError::InvalidGeneration);
        }
        if !(1..=MAX_SUPPORTED_ACTIVE_RUNS).contains(&composition.max_active_runs) {
            return Err(AgentRunError::CapacityExceeded);
        }
        let max_active_runs = composition.max_active_runs;
        Ok(Self {
            composition,
            runs: BTreeMap::new(),
            accepting_runs: true,
            max_active_runs,
            admission_sequence: 0,
            effects: None,
            effect_path: None,
            #[cfg(all(test, unix))]
            journal: None,
            #[cfg(all(test, unix))]
            instances: None,
            #[cfg(all(test, unix))]
            instance_permit: None,
        })
    }

    pub fn composition(&self) -> &RuntimeComposition {
        &self.composition
    }

    pub fn admissions_open(&self) -> bool {
        self.accepting_runs
    }

    pub fn close_admissions(&mut self) {
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            // This legacy emergency API has no acknowledgement channel. A
            // failed durable close still closes RAM and poisons further writes.
            let _ = self.transact(|staged| {
                staged.accepting_runs = false;
                Ok(())
            });
        }
        self.accepting_runs = false;
    }

    pub fn start_run(
        &mut self,
        now_ms: u64,
        snapshot: RunSnapshot,
    ) -> Result<RunReceipt, AgentRunError> {
        #[cfg(all(test, unix))]
        self.require_instance_access(&snapshot.run_id)?;
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            return self.transact(|staged| staged.start_run(now_ms, snapshot));
        }
        validate_snapshot(now_ms, &snapshot)?;
        self.ensure_effect_frontier()?;
        if self
            .effects
            .as_ref()
            .is_some_and(|effects| effects.was_reopened(&snapshot.run_id))
        {
            return Err(AgentRunError::Conflict);
        }
        if let Some(current) = self.runs.get(&snapshot.run_id) {
            if current.snapshot == snapshot {
                return Ok(receipt(current, /*idempotent*/ true));
            }
            return Err(AgentRunError::Conflict);
        }
        if self
            .effects
            .as_ref()
            .is_some_and(|effects| effects.has_retained_run_identity(&snapshot.run_id))
        {
            return Err(AgentRunError::Conflict);
        }
        if !self.accepting_runs {
            return Err(AgentRunError::AdmissionClosed);
        }
        if self.active_run_count() >= self.max_active_runs || self.runs.len() >= MAX_RETAINED_RUNS {
            return Err(AgentRunError::CapacityExceeded);
        }
        if self.uses_effect_frontier() {
            return self.transact_effects(|staged| staged.start_run(now_ms, snapshot));
        }
        let incarnation = self
            .admission_sequence
            .checked_add(1)
            .ok_or(AgentRunError::ArithmeticOverflow)?;
        let record = RunRecord {
            snapshot: snapshot.clone(),
            incarnation,
            pre_effect_aborted: false,
            revision: 1,
            phase: RunPhase::Admitted,
            context_digest: None,
            compilation_receipt_digest: None,
            cancel_reason: None,
            cancel_ack_deadline_ms: None,
        };
        let result = receipt(&record, /*idempotent*/ false);
        self.runs.insert(snapshot.run_id, record);
        self.admission_sequence = incarnation;
        Ok(result)
    }

    /// Admit one durable run-start record only after the product owner has
    /// revalidated its authentication/currentness against the live trust
    /// frontier. This method deliberately does not authenticate raw records.
    /// It only fixes the canonical durable-owner -> daemon-owner projection.
    pub(crate) fn start_revalidated_run_start(
        &mut self,
        now_ms: u64,
        record: &RunStartRecordV1,
    ) -> Result<RunReceipt, AgentRunError> {
        self.start_run(now_ms, revalidated_run_start_snapshot(record)?)
    }

    /// Explicit checkpointed compatibility admission keeps a conservative
    /// millisecond cutoff without changing the default journal's rounding.
    #[cfg(unix)]
    pub(crate) fn start_revalidated_checkpointed_run_start(
        &mut self,
        now_ms: u64,
        record: &codex_hepta_learning_ledger::checkpointed_run_start::RunStartRecordV1,
    ) -> Result<RunReceipt, AgentRunError> {
        self.start_run(now_ms, revalidated_checkpointed_run_start_snapshot(record)?)
    }

    pub fn attach_context(
        &mut self,
        now_ms: u64,
        expected_revision: u64,
        attachment: ContextAttachment,
    ) -> Result<RunReceipt, AgentRunError> {
        #[cfg(all(test, unix))]
        self.require_instance_access(&attachment.run_id)?;
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            return self
                .transact(|staged| staged.attach_context(now_ms, expected_revision, attachment));
        }
        if self.uses_effect_frontier() {
            return self.transact_effects(|staged| {
                staged.attach_context(now_ms, expected_revision, attachment)
            });
        }
        validate_attachment(&attachment)?;
        let record = self
            .runs
            .get_mut(&attachment.run_id)
            .ok_or(AgentRunError::RunNotFound)?;
        if attachment.request_digest != record.snapshot.request_digest
            || attachment.objective_digest != record.snapshot.objective_digest
            || attachment.body_digest != record.snapshot.body_digest
            || attachment.artifact_set_digest != record.snapshot.artifact_set_digest
            || attachment.authority_epoch != record.snapshot.authority_epoch
            || attachment.generation != record.snapshot.generation
            || attachment.fence_digest != record.snapshot.fence_digest
            || attachment.deadline_ms != record.snapshot.deadline_ms
        {
            return Err(AgentRunError::MixedSnapshot);
        }
        if record.phase == RunPhase::ContextAttached
            && record.context_digest.as_deref() == Some(attachment.context_digest.as_str())
            && record.compilation_receipt_digest.as_deref()
                == Some(attachment.compilation_receipt_digest.as_str())
        {
            return Ok(receipt(record, /*idempotent*/ true));
        }
        require_revision(record, expected_revision)?;
        require_live_deadline(record, now_ms)?;
        if record.phase != RunPhase::Admitted {
            return Err(AgentRunError::InvalidTransition);
        }
        advance_revision(record)?;
        record.context_digest = Some(attachment.context_digest);
        record.compilation_receipt_digest = Some(attachment.compilation_receipt_digest);
        record.phase = RunPhase::ContextAttached;
        Ok(receipt(record, /*idempotent*/ false))
    }

    pub fn mark_dispatched(
        &mut self,
        now_ms: u64,
        run_id: &str,
        expected_revision: u64,
    ) -> Result<RunReceipt, AgentRunError> {
        #[cfg(all(test, unix))]
        self.require_instance_access(run_id)?;
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            return self
                .transact(|staged| staged.mark_dispatched(now_ms, run_id, expected_revision));
        }
        validate_identity(run_id, "run")?;
        self.ensure_effect_frontier()?;
        let record = self
            .runs
            .get_mut(run_id)
            .ok_or(AgentRunError::RunNotFound)?;
        if record.phase == RunPhase::Dispatched {
            return Ok(receipt(record, /*idempotent*/ true));
        }
        require_revision(record, expected_revision)?;
        require_live_deadline(record, now_ms)?;
        if record.phase == RunPhase::Indeterminate {
            return Err(AgentRunError::InvalidTransition);
        }
        if record.phase != RunPhase::ContextAttached {
            return Err(AgentRunError::ContextRequired);
        }
        let mut next = record.clone();
        advance_revision(&mut next)?;
        next.phase = RunPhase::Dispatched;
        if let Some(effects) = &mut self.effects {
            let owner_revision = record
                .revision
                .checked_add(/*rhs*/ 1)
                .ok_or(AgentRunError::ArithmeticOverflow)?;
            effects.commit(
                &crate::CodexEffectReceipt {
                    binding: crate::CodexEffectBinding {
                        run_id: run_id.to_string(),
                        generation: record.snapshot.generation,
                        expected_revision: record.revision,
                        request_digest: record.snapshot.request_digest.clone(),
                        context_digest: record
                            .context_digest
                            .clone()
                            .ok_or(AgentRunError::ContextRequired)?,
                        compilation_receipt_digest: record
                            .compilation_receipt_digest
                            .clone()
                            .ok_or(AgentRunError::ContextRequired)?,
                    },
                    decision: crate::CodexEffectDecision::Entered,
                    reason: None,
                    owner_revision,
                    idempotent: false,
                },
                /*legacy*/ true,
                &next,
            )?;
        }
        *record = next;
        Ok(receipt(record, /*idempotent*/ false))
    }

    pub fn cancel_run(
        &mut self,
        now_ms: u64,
        run_id: &str,
        expected_revision: u64,
        reason: &str,
    ) -> Result<(CancellationDisposition, RunReceipt), AgentRunError> {
        #[cfg(all(test, unix))]
        self.require_instance_access(run_id)?;
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            return self.transact(|staged| {
                // The original owner intentionally expires a cancel
                // acknowledgement timeout before returning InvalidTransition. Preserve
                // only that completed transition, never arbitrary error-side
                // mutations such as a revision overflow.
                let timeout_due = staged.runs.get(run_id).is_some_and(|record| {
                    record.phase == RunPhase::Cancelling
                        && record
                            .cancel_ack_deadline_ms
                            .is_some_and(|deadline| deadline <= now_ms)
                });
                let result = staged.cancel_run(now_ms, run_id, expected_revision, reason);
                if timeout_due && result == Err(AgentRunError::InvalidTransition) {
                    Ok(result)
                } else {
                    result.map(Ok)
                }
            })?;
        }
        if self.uses_effect_frontier() {
            return self.transact_effects(|staged| {
                staged.cancel_run(now_ms, run_id, expected_revision, reason)
            });
        }
        validate_identity(run_id, "run")?;
        validate_cancel_reason(reason)?;
        let record = self
            .runs
            .get_mut(run_id)
            .ok_or(AgentRunError::RunNotFound)?;
        require_revision(record, expected_revision)?;
        let expired = expire_record(record, now_ms)?;
        if expired {
            let disposition = match record.phase {
                RunPhase::Cancelled => CancellationDisposition::AlreadyTerminal,
                RunPhase::Cancelling => CancellationDisposition::CancellingAfterDispatch,
                _ => return Err(AgentRunError::InvalidTransition),
            };
            return Ok((disposition, receipt(record, /*idempotent*/ false)));
        }

        let disposition = match record.phase {
            RunPhase::Admitted | RunPhase::ContextAttached => {
                advance_revision(record)?;
                record.phase = RunPhase::Cancelled;
                record.cancel_reason = Some(reason.to_string());
                CancellationDisposition::CancelledBeforeDispatch
            }
            RunPhase::Dispatched => {
                let ack_deadline = cancel_ack_deadline(now_ms)?;
                advance_revision(record)?;
                record.phase = RunPhase::Cancelling;
                record.cancel_reason = Some(reason.to_string());
                record.cancel_ack_deadline_ms = Some(ack_deadline);
                CancellationDisposition::CancellingAfterDispatch
            }
            RunPhase::Cancelling => {
                if record.cancel_reason.as_deref() != Some(reason) {
                    return Err(AgentRunError::Conflict);
                }
                return Ok((
                    CancellationDisposition::CancellingAfterDispatch,
                    receipt(record, /*idempotent*/ true),
                ));
            }
            RunPhase::Cancelled | RunPhase::Succeeded | RunPhase::Failed => {
                return Ok((
                    CancellationDisposition::AlreadyTerminal,
                    receipt(record, /*idempotent*/ true),
                ));
            }
            RunPhase::Indeterminate => return Err(AgentRunError::TerminalObservationRequired),
        };
        Ok((disposition, receipt(record, /*idempotent*/ false)))
    }

    pub fn observe_terminal(
        &mut self,
        run_id: &str,
        expected_revision: u64,
        phase: RunPhase,
        terminal_observed: bool,
    ) -> Result<RunReceipt, AgentRunError> {
        #[cfg(all(test, unix))]
        self.require_instance_access(run_id)?;
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            return self.transact(|staged| {
                staged.observe_terminal(run_id, expected_revision, phase, terminal_observed)
            });
        }
        if self.uses_effect_frontier() {
            return self.observe_terminal_persisted(
                run_id,
                expected_revision,
                phase,
                terminal_observed,
            );
        }
        validate_identity(run_id, "run")?;
        let record = self
            .runs
            .get_mut(run_id)
            .ok_or(AgentRunError::RunNotFound)?;
        if record.phase == phase
            && ((terminal_observed && phase.terminal_observed())
                || (!terminal_observed && phase == RunPhase::Indeterminate))
        {
            return Ok(receipt(record, /*idempotent*/ true));
        }
        require_revision(record, expected_revision)?;
        if !record.phase.unresolved_after_dispatch() {
            return Err(AgentRunError::InvalidTransition);
        }
        if terminal_observed {
            if !matches!(
                phase,
                RunPhase::Cancelled | RunPhase::Succeeded | RunPhase::Failed
            ) {
                return Err(AgentRunError::TerminalObservationRequired);
            }
        } else if phase != RunPhase::Indeterminate {
            return Err(AgentRunError::TerminalObservationRequired);
        }
        // A rejected observation must leave the retained unresolved record
        // intact, including its capacity hold and non-redispatchable phase.
        advance_revision(record)?;
        record.phase = phase;
        record.cancel_ack_deadline_ms = None;
        Ok(receipt(record, /*idempotent*/ false))
    }

    pub fn recover_indeterminate(
        &mut self,
        recovery: RunRecovery,
    ) -> Result<RunReceipt, AgentRunError> {
        #[cfg(all(test, unix))]
        self.require_instance_access(&recovery.snapshot.run_id)?;
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            return self.transact(|staged| staged.recover_indeterminate(recovery));
        }
        self.ensure_effect_frontier()?;
        validate_recovery(&recovery)?;
        let run_id = recovery.snapshot.run_id.clone();
        if let Some(current) = self.runs.get(&run_id) {
            let same = current.snapshot == recovery.snapshot
                && current.revision == recovery.revision
                && current.phase == RunPhase::Indeterminate
                && current.context_digest.as_deref() == Some(recovery.context_digest.as_str())
                && current.compilation_receipt_digest.as_deref()
                    == Some(recovery.compilation_receipt_digest.as_str())
                && current.cancel_reason == recovery.cancel_reason;
            if same {
                return Ok(receipt(current, /*idempotent*/ true));
            }
            return Err(AgentRunError::Conflict);
        }
        // A configured production owner may only recover the complete record
        // already restored from its effect journal. Importing a RAM-only
        // snapshot would bypass durable incarnation and release tombstones.
        if self.uses_effect_frontier() {
            return Err(AgentRunError::Conflict);
        }
        if self.active_run_count() >= self.max_active_runs || self.runs.len() >= MAX_RETAINED_RUNS {
            return Err(AgentRunError::CapacityExceeded);
        }
        let incarnation = self
            .admission_sequence
            .checked_add(1)
            .ok_or(AgentRunError::ArithmeticOverflow)?;
        let record = RunRecord {
            snapshot: recovery.snapshot,
            incarnation,
            pre_effect_aborted: false,
            revision: recovery.revision,
            phase: RunPhase::Indeterminate,
            context_digest: Some(recovery.context_digest),
            compilation_receipt_digest: Some(recovery.compilation_receipt_digest),
            cancel_reason: recovery.cancel_reason,
            cancel_ack_deadline_ms: None,
        };
        let result = receipt(&record, /*idempotent*/ false);
        self.runs.insert(run_id, record);
        self.admission_sequence = incarnation;
        Ok(result)
    }

    pub fn expire_deadlines(&mut self, now_ms: u64) -> Result<usize, AgentRunError> {
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            return self.transact(|staged| staged.expire_deadlines(now_ms));
        }
        if self.uses_effect_frontier() {
            return self.transact_effects(|staged| staged.expire_deadlines(now_ms));
        }
        let mut changed = 0usize;
        for record in self.runs.values_mut() {
            let next_changed = changed
                .checked_add(1)
                .ok_or(AgentRunError::ArithmeticOverflow)?;
            if expire_record(record, now_ms)? {
                changed = next_changed;
            }
        }
        Ok(changed)
    }

    pub fn begin_drain(&mut self, now_ms: u64, reason: &str) -> Result<usize, AgentRunError> {
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            return self.transact(|staged| staged.begin_drain(now_ms, reason));
        }
        if self.uses_effect_frontier() {
            return self.transact_effects(|staged| staged.begin_drain(now_ms, reason));
        }
        validate_cancel_reason(reason)?;
        self.accepting_runs = false;
        for record in self.runs.values_mut() {
            if expire_record(record, now_ms)? {
                continue;
            }
            match record.phase {
                RunPhase::Admitted | RunPhase::ContextAttached => {
                    advance_revision(record)?;
                    record.phase = RunPhase::Cancelled;
                    record.cancel_reason = Some(reason.to_string());
                }
                RunPhase::Dispatched => {
                    let ack_deadline = cancel_ack_deadline(now_ms)?;
                    advance_revision(record)?;
                    record.phase = RunPhase::Cancelling;
                    record.cancel_reason = Some(reason.to_string());
                    record.cancel_ack_deadline_ms = Some(ack_deadline);
                }
                RunPhase::Cancelling
                | RunPhase::Cancelled
                | RunPhase::Succeeded
                | RunPhase::Failed
                | RunPhase::Indeterminate => {}
            }
        }
        Ok(self.unresolved_run_count())
    }

    pub fn mark_unresolved_indeterminate(&mut self, reason: &str) -> Result<usize, AgentRunError> {
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            return self.transact(|staged| staged.mark_unresolved_indeterminate(reason));
        }
        if self.uses_effect_frontier() {
            return self.transact_effects(|staged| staged.mark_unresolved_indeterminate(reason));
        }
        validate_cancel_reason(reason)?;
        let mut changed = 0usize;
        for record in self.runs.values_mut() {
            if matches!(record.phase, RunPhase::Dispatched | RunPhase::Cancelling) {
                let next_changed = changed
                    .checked_add(1)
                    .ok_or(AgentRunError::ArithmeticOverflow)?;
                advance_revision(record)?;
                record.phase = RunPhase::Indeterminate;
                record.cancel_ack_deadline_ms = None;
                if record.cancel_reason.is_none() {
                    record.cancel_reason = Some(reason.to_string());
                }
                changed = next_changed;
            }
        }
        Ok(changed)
    }

    pub fn remove_closed_run(
        &mut self,
        run_id: &str,
        expected_revision: u64,
    ) -> Result<RunReceipt, AgentRunError> {
        #[cfg(all(test, unix))]
        self.require_instance_access(run_id)?;
        #[cfg(all(test, unix))]
        if self.journal.is_some() {
            return self.transact(|staged| staged.remove_closed_run(run_id, expected_revision));
        }
        if self.uses_effect_frontier() {
            validate_identity(run_id, "run")?;
            self.ensure_effect_frontier()?;
            if let Some(record) = self
                .effects
                .as_ref()
                .and_then(|effects| effects.released_run(run_id))
            {
                require_revision(record, expected_revision)?;
                return Ok(receipt(record, /*idempotent*/ true));
            }
            return self
                .transact_effects(|staged| staged.remove_closed_run(run_id, expected_revision));
        }
        validate_identity(run_id, "run")?;
        let record = self.runs.get(run_id).ok_or(AgentRunError::RunNotFound)?;
        require_revision(record, expected_revision)?;
        if !record.phase.closed() {
            return Err(AgentRunError::InvalidTransition);
        }
        let receipt = receipt(record, /*idempotent*/ false);
        #[cfg(all(test, unix))]
        self.retain_released_instance(run_id)?;
        self.runs.remove(run_id);
        Ok(receipt)
    }

    pub fn run(&self, run_id: &str) -> Option<RunReceipt> {
        self.runs
            .get(run_id)
            .or_else(|| self.effects.as_ref()?.released_run(run_id))
            .map(|record| receipt(record, /*idempotent*/ false))
    }

    pub(crate) fn run_observation(&self, run_id: &str) -> Option<(RunSnapshot, u64, RunReceipt)> {
        self.runs
            .get(run_id)
            .or_else(|| self.effects.as_ref()?.released_run(run_id))
            .map(|record| {
                (
                    record.snapshot.clone(),
                    record.incarnation,
                    receipt(record, /*idempotent*/ false),
                )
            })
    }

    pub fn active_run_count(&self) -> usize {
        self.runs
            .values()
            .filter(|record| !record.phase.closed())
            .count()
    }

    pub fn unresolved_run_count(&self) -> usize {
        self.runs
            .values()
            .filter(|record| record.phase.unresolved_after_dispatch())
            .count()
    }
}

fn validate_snapshot(now_ms: u64, value: &RunSnapshot) -> Result<(), AgentRunError> {
    validate_snapshot_fields(value)?;
    if value.deadline_ms <= now_ms {
        return Err(AgentRunError::InvalidDeadline);
    }
    Ok(())
}

fn validate_snapshot_fields(value: &RunSnapshot) -> Result<(), AgentRunError> {
    validate_identity(&value.run_id, "run")?;
    for (digest, field) in [
        (&value.request_digest, "request"),
        (&value.objective_digest, "objective"),
        (&value.body_digest, "body"),
        (&value.artifact_set_digest, "artifact set"),
        (&value.fence_digest, "fence"),
    ] {
        validate_digest(digest, field)?;
    }
    if value.authority_epoch == 0 || value.generation == 0 {
        return Err(AgentRunError::InvalidGeneration);
    }
    if value.deadline_ms == 0 {
        return Err(AgentRunError::InvalidDeadline);
    }
    Ok(())
}

fn validate_attachment(value: &ContextAttachment) -> Result<(), AgentRunError> {
    validate_identity(&value.run_id, "run")?;
    for (digest, field) in [
        (&value.request_digest, "request"),
        (&value.objective_digest, "objective"),
        (&value.body_digest, "body"),
        (&value.artifact_set_digest, "artifact set"),
        (&value.fence_digest, "fence"),
        (&value.context_digest, "context"),
        (&value.compilation_receipt_digest, "compilation receipt"),
    ] {
        validate_digest(digest, field)?;
    }
    if value.authority_epoch == 0 || value.generation == 0 {
        return Err(AgentRunError::InvalidGeneration);
    }
    if value.deadline_ms == 0 {
        return Err(AgentRunError::InvalidDeadline);
    }
    Ok(())
}

fn validate_recovery(value: &RunRecovery) -> Result<(), AgentRunError> {
    validate_snapshot_fields(&value.snapshot)?;
    if value.revision == 0 {
        return Err(AgentRunError::StaleRevision);
    }
    validate_digest(&value.context_digest, "context")?;
    validate_digest(&value.compilation_receipt_digest, "compilation receipt")?;
    if let Some(reason) = value.cancel_reason.as_deref() {
        validate_cancel_reason(reason)?;
    }
    Ok(())
}

fn validate_identity(value: &str, field: &'static str) -> Result<(), AgentRunError> {
    if value.is_empty()
        || value.len() > 128
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"._:-".contains(&byte))
    {
        return Err(AgentRunError::InvalidIdentity(field));
    }
    Ok(())
}

fn validate_digest(value: &str, field: &'static str) -> Result<(), AgentRunError> {
    if value.len() != 64
        || value.bytes().all(|byte| byte == b'0')
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(AgentRunError::InvalidDigest(field));
    }
    Ok(())
}

fn validate_cancel_reason(reason: &str) -> Result<(), AgentRunError> {
    if reason.trim().is_empty()
        || reason.len() > MAX_CANCEL_REASON_BYTES
        || reason.as_bytes().contains(&0)
    {
        return Err(AgentRunError::InvalidCancelReason);
    }
    Ok(())
}

fn require_revision(record: &RunRecord, expected_revision: u64) -> Result<(), AgentRunError> {
    if record.revision != expected_revision {
        return Err(AgentRunError::StaleRevision);
    }
    Ok(())
}

fn require_live_deadline(record: &RunRecord, now_ms: u64) -> Result<(), AgentRunError> {
    if record.snapshot.deadline_ms <= now_ms {
        Err(AgentRunError::DeadlineElapsed)
    } else {
        Ok(())
    }
}

fn expire_record(record: &mut RunRecord, now_ms: u64) -> Result<bool, AgentRunError> {
    if record.phase == RunPhase::Cancelling
        && record
            .cancel_ack_deadline_ms
            .is_some_and(|deadline| deadline <= now_ms)
    {
        advance_revision(record)?;
        record.phase = RunPhase::Indeterminate;
        record.cancel_ack_deadline_ms = None;
        return Ok(true);
    }
    if record.snapshot.deadline_ms > now_ms {
        return Ok(false);
    }
    match record.phase {
        RunPhase::Admitted | RunPhase::ContextAttached => {
            advance_revision(record)?;
            record.phase = RunPhase::Cancelled;
            record.cancel_reason = Some(DEADLINE_CANCEL_REASON.to_string());
            Ok(true)
        }
        RunPhase::Dispatched => {
            let ack_deadline = cancel_ack_deadline(now_ms)?;
            advance_revision(record)?;
            record.phase = RunPhase::Cancelling;
            record.cancel_reason = Some(DEADLINE_CANCEL_REASON.to_string());
            record.cancel_ack_deadline_ms = Some(ack_deadline);
            Ok(true)
        }
        RunPhase::Cancelling
        | RunPhase::Cancelled
        | RunPhase::Succeeded
        | RunPhase::Failed
        | RunPhase::Indeterminate => Ok(false),
    }
}

fn cancel_ack_deadline(now_ms: u64) -> Result<u64, AgentRunError> {
    now_ms
        .checked_add(CANCEL_ACK_TIMEOUT_MS)
        .ok_or(AgentRunError::ArithmeticOverflow)
}

// Validate all other fallible inputs before committing this record revision.
fn advance_revision(record: &mut RunRecord) -> Result<(), AgentRunError> {
    record.revision = record
        .revision
        .checked_add(1)
        .ok_or(AgentRunError::ArithmeticOverflow)?;
    Ok(())
}

fn receipt(record: &RunRecord, idempotent: bool) -> RunReceipt {
    RunReceipt {
        run_id: record.snapshot.run_id.clone(),
        revision: record.revision,
        phase: record.phase,
        context_digest: record.context_digest.clone(),
        authority_epoch: record.snapshot.authority_epoch,
        generation: record.snapshot.generation,
        fence_digest: record.snapshot.fence_digest.clone(),
        deadline_ms: record.snapshot.deadline_ms,
        cancel_reason: record.cancel_reason.clone(),
        cancel_ack_deadline_ms: record.cancel_ack_deadline_ms,
        compilation_receipt_digest: record.compilation_receipt_digest.clone(),
        terminal_observed: record.phase.terminal_observed() && !record.pre_effect_aborted,
        idempotent,
    }
}

#[cfg(test)]
#[path = "lane_b_runtime_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "lane_b_runtime_fault_tests.rs"]
mod fault_tests;

fn is_false(value: &bool) -> bool {
    !*value
}
