//! DecisionCell split proposal and bounded lifecycle observation.
//!
//! The coordinator advances a journal only from structurally checked records
//! returned by a registered durable effect owner. It does not dispatch effects.
//! Missing or ambiguous observations stay pending; digests identify records and
//! do not grant authority or prove external completion. Production admission,
//! ownership, fresh trust and final-use checks remain external dependencies.
//! TaskFlow and learning-ledger owners retain the journal; the in-memory owner
//! below is a deterministic source qualification fixture.

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;
use std::str::FromStr;

use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::TaskFlowCommand;
use codex_hepta_automation::TaskFlowDefinition;
use codex_hepta_automation::TaskFlowEdgeSpec;
use codex_hepta_automation::TaskFlowError;
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_automation::TaskFlowNodeKind;
use codex_hepta_automation::TaskFlowNodeSpec;
use codex_hepta_automation::TaskFlowRun;
use codex_hepta_automation::TaskFlowRunState;
use codex_hepta_automation::TaskFlowTransition;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::CellSplitLearningLedgerV1;
use codex_hepta_learning_ledger::CellSplitLifecycleRecordV1;
use codex_hepta_learning_ledger::DurableLedgerError;
use codex_hepta_types::CellSplitV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellRoleQualificationReplayV1;
use crate::CellSplitCanaryReceiptV1;
use crate::CellSplitLifecycleErrorV1;
use crate::CellSplitLifecycleEventV1;
use crate::CellSplitLifecycleJournalV1;
use crate::CellSplitLifecycleStateV1;
use crate::CellSplitLongHorizonEvaluationReceiptV1;
use crate::cell_role_qualification_replay::MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES;

pub const CELL_SPLIT_TASKFLOW_ID_V1: &str = "hepta.learning.cell-split.v1";

/// A machine-observed reason for asking the proposal source to emit a split.
/// There is intentionally no manual trigger variant: a human may change the
/// policy, but the proposal event must carry an observed parent signal.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellSplitProposalTriggerV1 {
    UtilityRegression,
    TaskCoverageOpportunity,
    ResourcePressure,
}

impl CellSplitProposalTriggerV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::UtilityRegression => 0,
            Self::TaskCoverageOpportunity => 1,
            Self::ResourcePressure => 2,
        }
    }
}

/// Parent-owned observation from which an autonomous proposal may be emitted.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitProposalSignalV1 {
    pub parent_cell_id: StableId,
    pub parent_generation: Generation,
    pub parent_bundle_digest: Digest32,
    pub trigger: CellSplitProposalTriggerV1,
    pub trigger_evidence_digest: Digest32,
    pub policy_digest: Digest32,
    pub observation_sequence: u64,
    pub observed_at_micros: u64,
    signal_digest: Digest32,
}

/// Unsealed inputs checked by the corresponding receipt or policy constructor.
/// The constructor retains validation and computes the bound digest.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitProposalSignalInputsV1 {
    pub parent_cell_id: StableId,
    pub parent_generation: Generation,
    pub parent_bundle_digest: Digest32,
    pub trigger: CellSplitProposalTriggerV1,
    pub trigger_evidence_digest: Digest32,
    pub policy_digest: Digest32,
    pub observation_sequence: u64,
    pub observed_at_micros: u64,
}

impl CellSplitProposalSignalV1 {
    pub fn new(
        inputs: CellSplitProposalSignalInputsV1,
    ) -> Result<Self, CellSplitAutomationErrorV1> {
        let CellSplitProposalSignalInputsV1 {
            parent_cell_id,
            parent_generation,
            parent_bundle_digest,
            trigger,
            trigger_evidence_digest,
            policy_digest,
            observation_sequence,
            observed_at_micros,
        } = inputs;
        if parent_cell_id.as_str().is_empty()
            || parent_bundle_digest.is_zero()
            || trigger_evidence_digest.is_zero()
            || policy_digest.is_zero()
            || observation_sequence == 0
            || observed_at_micros == 0
        {
            return Err(CellSplitAutomationErrorV1::InvalidProposalSignal);
        }
        let mut signal = Self {
            parent_cell_id,
            parent_generation,
            parent_bundle_digest,
            trigger,
            trigger_evidence_digest,
            policy_digest,
            observation_sequence,
            observed_at_micros,
            signal_digest: Digest32::ZERO,
        };
        signal.signal_digest = signal.digest();
        Ok(signal)
    }

    #[must_use]
    pub fn signal_digest(&self) -> Digest32 {
        self.signal_digest
    }

    pub fn verify_digest(&self) -> Result<(), CellSplitAutomationErrorV1> {
        if self.signal_digest != self.digest() {
            return Err(CellSplitAutomationErrorV1::Digest);
        }
        Ok(())
    }

    fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning.cell-split.proposal-signal.v1".to_vec();
        push_id(&mut bytes, &self.parent_cell_id);
        bytes.extend_from_slice(&self.parent_generation.get().to_be_bytes());
        bytes.extend_from_slice(self.parent_bundle_digest.as_array());
        bytes.push(self.trigger.tag());
        bytes.extend_from_slice(self.trigger_evidence_digest.as_array());
        bytes.extend_from_slice(self.policy_digest.as_array());
        bytes.extend_from_slice(&self.observation_sequence.to_be_bytes());
        bytes.extend_from_slice(&self.observed_at_micros.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }
}

/// Receipt emitted by the autonomous proposal source.  It binds the complete
/// split subject to one parent observation and is the first TaskFlow input.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitProposalReceiptV1 {
    pub split_id: StableId,
    pub proposer_id: StableId,
    pub subject_digest: Digest32,
    pub signal_digest: Digest32,
    pub proposal_digest: Digest32,
    pub receipt_digest: Digest32,
}

impl CellSplitProposalReceiptV1 {
    pub fn verify_digest(&self) -> Result<(), CellSplitAutomationErrorV1> {
        if self.receipt_digest != self.digest() {
            return Err(CellSplitAutomationErrorV1::Digest);
        }
        Ok(())
    }

    fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning.cell-split.proposal-receipt.v1".to_vec();
        push_id(&mut bytes, &self.split_id);
        push_id(&mut bytes, &self.proposer_id);
        for digest in [
            self.subject_digest,
            self.signal_digest,
            self.proposal_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        Digest32::of_bytes(&bytes)
    }
}

/// Stateless source.  It is intentionally deterministic, so a durable owner
/// can retry a trigger without emitting a second proposal for the same signal.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellSplitProposalSourceV1;

impl CellSplitProposalSourceV1 {
    pub fn emit(
        &self,
        split: &CellSplitV1,
        signal: &CellSplitProposalSignalV1,
    ) -> Result<CellSplitProposalReceiptV1, CellSplitAutomationErrorV1> {
        split
            .validate_plan()
            .map_err(|_| CellSplitAutomationErrorV1::Binding("split plan"))?;
        signal.verify_digest()?;
        if signal.parent_cell_id != split.parent_cell_id
            || signal.parent_generation != split.predecessor_generation
            || signal.parent_bundle_digest != split.parent_bundle_digest
        {
            return Err(CellSplitAutomationErrorV1::Binding("parent observation"));
        }
        let subject_digest = split
            .evaluation_subject_digest()
            .map_err(|_| CellSplitAutomationErrorV1::Binding("split subject"))?;
        let mut proposal_bytes = b"hepta.learning.cell-split.proposal.v1".to_vec();
        proposal_bytes.extend_from_slice(subject_digest.as_array());
        proposal_bytes.extend_from_slice(signal.signal_digest.as_array());
        let proposal_digest = Digest32::of_bytes(&proposal_bytes);
        let mut receipt = CellSplitProposalReceiptV1 {
            split_id: split.split_id.clone(),
            proposer_id: split.proposer_id.clone(),
            subject_digest,
            signal_digest: signal.signal_digest,
            proposal_digest,
            receipt_digest: Digest32::ZERO,
        };
        receipt.receipt_digest = receipt.digest();
        Ok(receipt)
    }
}

/// Durable owner boundary for the lifecycle journal.  A production adapter
/// should implement this by appending a fenced TaskFlow/ledger event and only
/// returning after its commit witness is durable.
pub trait CellSplitAutomationJournalOwnerV1 {
    fn load(
        &self,
        split_id: &StableId,
    ) -> Result<Option<CellSplitLifecycleJournalV1>, CellSplitAutomationErrorV1>;

    fn commit(
        &mut self,
        journal: &CellSplitLifecycleJournalV1,
    ) -> Result<(), CellSplitAutomationErrorV1>;
}

/// In-memory owner for deterministic source qualification.  It enforces the
/// same append-only and replay checks expected from the durable owner but does
/// not claim fsync, CAS or cross-process fencing.
#[derive(Clone, Debug, Default)]
pub struct CellSplitInMemoryJournalOwnerV1 {
    journals: BTreeMap<StableId, CellSplitLifecycleJournalV1>,
}

impl CellSplitAutomationJournalOwnerV1 for CellSplitInMemoryJournalOwnerV1 {
    fn load(
        &self,
        split_id: &StableId,
    ) -> Result<Option<CellSplitLifecycleJournalV1>, CellSplitAutomationErrorV1> {
        Ok(self.journals.get(split_id).cloned())
    }

    fn commit(
        &mut self,
        journal: &CellSplitLifecycleJournalV1,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        let replayed =
            CellSplitLifecycleJournalV1::replay(journal.split_id.clone(), journal.events.clone())
                .map_err(CellSplitAutomationErrorV1::Lifecycle)?;
        if replayed.current_state != journal.current_state
            || replayed.head_digest != journal.head_digest
        {
            return Err(CellSplitAutomationErrorV1::Store(
                "journal replay does not match commit".to_string(),
            ));
        }
        if let Some(previous) = self.journals.get(&journal.split_id)
            && (previous.events.len() > journal.events.len()
                || previous.events != journal.events[..previous.events.len()])
        {
            return Err(CellSplitAutomationErrorV1::Store(
                "journal append regressed or rewrote history".to_string(),
            ));
        }
        self.journals
            .insert(journal.split_id.clone(), journal.clone());
        Ok(())
    }
}

/// Durable learning-ledger owner for the lifecycle journal.
///
/// This adapter is intentionally separate from [`CellSplitTaskFlowJournalOwnerV1`].
/// The learning ledger supplies the append-only, fsync and independently
/// witnessed lifecycle chain; a production deployment that also uses TaskFlow
/// must bind the two chains at the host boundary.  The deterministic
/// `taskflow_event_digest` field in the ledger record is therefore an owner
/// event binding, not evidence that a TaskFlow run was executed.  Callers must
/// keep the TaskFlow owner in the same transaction/fence protocol before
/// claiming the combined target-host qualification gate.
pub struct CellSplitLearningLedgerJournalOwnerV1 {
    ledger: CellSplitLearningLedgerV1,
    max_records: usize,
}

impl CellSplitLearningLedgerJournalOwnerV1 {
    pub fn create(
        file: std::fs::File,
        witness_file: std::fs::File,
        binding: Digest32,
        max_records: usize,
    ) -> Result<Self, CellSplitAutomationErrorV1> {
        Ok(Self {
            ledger: CellSplitLearningLedgerV1::create(file, witness_file, binding, max_records)
                .map_err(learning_ledger_error)?,
            max_records,
        })
    }

    pub fn recover(
        file: std::fs::File,
        witness_file: std::fs::File,
        binding: Digest32,
        max_records: usize,
    ) -> Result<Self, CellSplitAutomationErrorV1> {
        Ok(Self {
            ledger: CellSplitLearningLedgerV1::recover(file, witness_file, binding, max_records)
                .map_err(learning_ledger_error)?,
            max_records,
        })
    }

    #[must_use]
    pub fn ledger(&self) -> &CellSplitLearningLedgerV1 {
        &self.ledger
    }

    #[must_use]
    pub fn ledger_mut(&mut self) -> &mut CellSplitLearningLedgerV1 {
        &mut self.ledger
    }

    /// Append a lifecycle journal and retain the complete, bounded typed role
    /// qualification/evaluator payload in the same witnessed ledger frame as
    /// the final newly appended transition.  The payload is deliberately
    /// opaque to this owner: the role owner validates its schema, while this
    /// owner guarantees durability, idempotent retry and replay.  An empty
    /// payload is equivalent to [`CellSplitAutomationJournalOwnerV1::commit`].
    pub fn commit_with_role_qualification_payload(
        &mut self,
        journal: &CellSplitLifecycleJournalV1,
        payload: &[u8],
    ) -> Result<(), CellSplitAutomationErrorV1> {
        if payload.len() > 16 * 1024 {
            return Err(CellSplitAutomationErrorV1::Store(
                "role qualification payload exceeds bounded ledger capacity".to_string(),
            ));
        }
        let replayed =
            CellSplitLifecycleJournalV1::replay(journal.split_id.clone(), journal.events.clone())
                .map_err(CellSplitAutomationErrorV1::Lifecycle)?;
        if replayed != *journal {
            return Err(CellSplitAutomationErrorV1::Store(
                "journal replay does not match learning-ledger commit".to_string(),
            ));
        }
        let current = self.load(&journal.split_id)?;
        let current_len = current.as_ref().map_or(0, |value| value.events.len());
        if current_len > journal.events.len()
            || current
                .as_ref()
                .is_some_and(|value| value.events != journal.events[..value.events.len()])
        {
            return Err(CellSplitAutomationErrorV1::Store(
                "learning-ledger append regressed or rewrote history".to_string(),
            ));
        }
        if current_len == journal.events.len() {
            if !payload.is_empty() {
                let records = self.ledger.records().map_err(learning_ledger_error)?;
                let event = journal
                    .events
                    .last()
                    .ok_or(CellSplitAutomationErrorV1::Binding(
                        "role payload without final event",
                    ))?;
                let record = records.last().ok_or(CellSplitAutomationErrorV1::Binding(
                    "role payload without final record",
                ))?;
                if record.record_id != lifecycle_record_id(&journal.split_id, event.sequence)?
                    || record.split_id != journal.split_id
                    || record.lifecycle_sequence != event.sequence
                    || record.from_state != ledger_lifecycle_state_tag(event.from)
                    || record.to_state != ledger_lifecycle_state_tag(event.to)
                    || record.evidence_digest != event.evidence_digest
                    || record.state_digest != event.state_digest
                    || record.taskflow_event_digest != owner_event_digest(&journal.split_id, event)
                    || record.support_digest != lifecycle_support_digest(journal)
                    || record.role_qualification_payload.as_slice() != payload
                {
                    return Err(CellSplitAutomationErrorV1::Store(
                        "role qualification payload differs on idempotent retry".to_string(),
                    ));
                }
            }
            return Ok(());
        }
        for (offset, event) in journal.events[current_len..].iter().enumerate() {
            let sequence = event.sequence;
            let prefix_end = usize::try_from(sequence).map_err(|_| {
                CellSplitAutomationErrorV1::Store(
                    "learning-ledger lifecycle sequence exceeds addressable range".to_string(),
                )
            })?;
            if prefix_end >= journal.events.len() {
                return Err(CellSplitAutomationErrorV1::Store(
                    "learning-ledger lifecycle sequence is outside journal".to_string(),
                ));
            }
            let prefix = CellSplitLifecycleJournalV1::replay(
                journal.split_id.clone(),
                journal.events[..=prefix_end].to_vec(),
            )
            .map_err(CellSplitAutomationErrorV1::Lifecycle)?;
            let record = CellSplitLifecycleRecordV1 {
                record_id: lifecycle_record_id(&journal.split_id, sequence)?,
                split_id: journal.split_id.clone(),
                lifecycle_sequence: sequence,
                from_state: ledger_lifecycle_state_tag(event.from),
                to_state: ledger_lifecycle_state_tag(event.to),
                evidence_digest: event.evidence_digest,
                state_digest: event.state_digest,
                taskflow_event_digest: owner_event_digest(&journal.split_id, event),
                support_digest: lifecycle_support_digest(&prefix),
                role_qualification_payload: if offset + 1 == journal.events.len() - current_len {
                    payload.to_vec()
                } else {
                    Vec::new()
                },
            };
            let predecessor = self
                .ledger
                .anchor()
                .map_err(learning_ledger_error)?
                .chain_digest;
            self.ledger
                .append(predecessor, record)
                .map_err(learning_ledger_error)?;
        }
        let persisted = self.load(&journal.split_id)?.ok_or_else(|| {
            CellSplitAutomationErrorV1::Store(
                "learning-ledger journal disappeared after commit".to_string(),
            )
        })?;
        if persisted != *journal {
            return Err(CellSplitAutomationErrorV1::Store(
                "learning-ledger replay differs after commit".to_string(),
            ));
        }
        Ok(())
    }

    /// Return the complete typed payloads retained alongside this split's
    /// lifecycle transitions.  Empty payloads are omitted.  The ledger itself
    /// does not decode them, preserving the external role/target-host evidence
    /// boundary.
    pub fn role_qualification_payloads(
        &self,
        split_id: &StableId,
    ) -> Result<Vec<Vec<u8>>, CellSplitAutomationErrorV1> {
        let records = self.ledger.records().map_err(learning_ledger_error)?;
        if records.iter().any(|record| &record.split_id != split_id) {
            return Err(CellSplitAutomationErrorV1::Store(
                "learning-ledger contains another split".to_string(),
            ));
        }
        Ok(records
            .iter()
            .filter(|record| &record.split_id == split_id)
            .filter(|record| !record.role_qualification_payload.is_empty())
            .map(|record| record.role_qualification_payload.clone())
            .collect())
    }
}

impl CellSplitAutomationJournalOwnerV1 for CellSplitLearningLedgerJournalOwnerV1 {
    fn load(
        &self,
        split_id: &StableId,
    ) -> Result<Option<CellSplitLifecycleJournalV1>, CellSplitAutomationErrorV1> {
        let records = self.ledger.records().map_err(learning_ledger_error)?;
        if records.is_empty() {
            return Ok(None);
        }
        if records.iter().any(|record| &record.split_id != split_id) {
            return Err(CellSplitAutomationErrorV1::Store(
                "learning-ledger contains another split".to_string(),
            ));
        }
        let mut events = Vec::with_capacity(records.len());
        for (index, record) in records.iter().enumerate() {
            let sequence = u64::try_from(index)
                .map_err(|_| CellSplitAutomationErrorV1::Store("sequence overflow".into()))?;
            if record.lifecycle_sequence != sequence
                || record.record_id != lifecycle_record_id(split_id, sequence)?
            {
                return Err(CellSplitAutomationErrorV1::Store(
                    "learning-ledger lifecycle sequence is not replayable".to_string(),
                ));
            }
            let from = ledger_lifecycle_state_from_tag(record.from_state)?;
            let to = ledger_lifecycle_state_from_tag(record.to_state)?;
            let event = CellSplitLifecycleEventV1 {
                sequence,
                from,
                to,
                evidence_digest: record.evidence_digest,
                state_digest: record.state_digest,
            };
            if record.taskflow_event_digest != owner_event_digest(split_id, &event)
                || record.support_digest
                    != lifecycle_support_digest(
                        &CellSplitLifecycleJournalV1::replay(
                            split_id.clone(),
                            events
                                .iter()
                                .cloned()
                                .chain(std::iter::once(event.clone()))
                                .collect(),
                        )
                        .map_err(CellSplitAutomationErrorV1::Lifecycle)?,
                    )
            {
                return Err(CellSplitAutomationErrorV1::Store(
                    "learning-ledger lifecycle evidence binding mismatch".to_string(),
                ));
            }
            events.push(event);
        }
        CellSplitLifecycleJournalV1::replay(split_id.clone(), events)
            .map(Some)
            .map_err(CellSplitAutomationErrorV1::Lifecycle)
    }

    fn commit(
        &mut self,
        journal: &CellSplitLifecycleJournalV1,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        self.commit_with_role_qualification_payload(journal, &[])
    }
}

fn learning_ledger_error(error: DurableLedgerError) -> CellSplitAutomationErrorV1 {
    CellSplitAutomationErrorV1::Store(format!("learning-ledger: {error:?}"))
}

fn lifecycle_record_id(
    split_id: &StableId,
    sequence: u64,
) -> Result<StableId, CellSplitAutomationErrorV1> {
    StableId::new(format!(
        "cell-split-lifecycle:{}:{sequence}",
        split_id.as_str()
    ))
    .map_err(|_| CellSplitAutomationErrorV1::Store("invalid lifecycle record id".to_string()))
}

fn ledger_lifecycle_state_tag(state: CellSplitLifecycleStateV1) -> u8 {
    match state {
        CellSplitLifecycleStateV1::Proposed => 0,
        CellSplitLifecycleStateV1::EvaluationPending => 1,
        CellSplitLifecycleStateV1::EvaluationAccepted => 2,
        CellSplitLifecycleStateV1::CanaryRunning => 3,
        CellSplitLifecycleStateV1::Retained => 4,
        CellSplitLifecycleStateV1::Quarantined => 5,
        CellSplitLifecycleStateV1::Retired => 6,
        CellSplitLifecycleStateV1::RolledBack => 7,
    }
}

fn ledger_lifecycle_state_from_tag(
    tag: u8,
) -> Result<CellSplitLifecycleStateV1, CellSplitAutomationErrorV1> {
    match tag {
        0 => Ok(CellSplitLifecycleStateV1::Proposed),
        1 => Ok(CellSplitLifecycleStateV1::EvaluationPending),
        2 => Ok(CellSplitLifecycleStateV1::EvaluationAccepted),
        3 => Ok(CellSplitLifecycleStateV1::CanaryRunning),
        4 => Ok(CellSplitLifecycleStateV1::Retained),
        5 => Ok(CellSplitLifecycleStateV1::Quarantined),
        6 => Ok(CellSplitLifecycleStateV1::Retired),
        7 => Ok(CellSplitLifecycleStateV1::RolledBack),
        _ => Err(CellSplitAutomationErrorV1::Store(
            "learning-ledger lifecycle state tag".to_string(),
        )),
    }
}

fn owner_event_digest(split_id: &StableId, event: &CellSplitLifecycleEventV1) -> Digest32 {
    let mut bytes = b"hepta.learning.cell-split.learning-ledger-owner-event.v1".to_vec();
    push_id(&mut bytes, split_id);
    bytes.extend_from_slice(&event.sequence.to_be_bytes());
    bytes.extend_from_slice(event.state_digest.as_array());
    Digest32::of_bytes(&bytes)
}

fn lifecycle_support_digest(journal: &CellSplitLifecycleJournalV1) -> Digest32 {
    let mut bytes = b"hepta.learning.cell-split.learning-ledger-support.v1".to_vec();
    bytes.extend_from_slice(&journal.canonical_bytes());
    Digest32::of_bytes(&bytes)
}

/// Production composition boundary for the cell-split lifecycle journal.
///
/// The synchronous in-memory owner above is intentionally retained for pure
/// source qualification.  This owner is the async adapter used by an actual
/// Agent-local TaskFlow store: every lifecycle append becomes a fenced,
/// append-only TaskFlow event, and reopen reconstructs the exact
/// `CellSplitLifecycleJournalV1` from that verified event chain.  The adapter
/// does not execute a provider effect; it only persists and replays owner
/// state.  A deployment must supply a fresh, strictly higher generation when
/// taking over an expired lease after restart.
pub struct CellSplitTaskFlowJournalOwnerV1 {
    store: AutomationStore,
    fence: TaskFlowFence,
    lease_duration_ms: u64,
}

// Consumer bounds leave TaskFlow's MAX_ID_BYTES and complete verifier unchanged.
const CELL_SPLIT_TASKFLOW_TOKEN_BYTES: usize = 256;
const CELL_SPLIT_MAX_LIFECYCLE_EVENTS: usize = 256;
const CELL_SPLIT_MAX_TASKFLOW_EVENTS: usize = 4_096;
const CELL_SPLIT_MAX_TASKFLOW_PAYLOAD_BYTES: usize = 4 * 1024 * 1024;

struct CellSplitTaskFlowSnapshotV1 {
    run: TaskFlowRun,
    journal: CellSplitLifecycleJournalV1,
    role_payloads: Vec<Vec<u8>>,
    pending_wait: Option<String>,
    last_wait_token: Option<String>,
    last_role_payload: Vec<u8>,
    event_count: usize,
    payload_bytes: usize,
}

struct CellSplitTaskFlowCommitPlanV1 {
    definition: TaskFlowDefinition,
    tokens: Vec<String>,
    before: Option<CellSplitTaskFlowSnapshotV1>,
}

impl CellSplitTaskFlowJournalOwnerV1 {
    pub const DEFAULT_LEASE_DURATION_MS: u64 = 300_000;

    pub fn new(
        store: AutomationStore,
        fence: TaskFlowFence,
        lease_duration_ms: u64,
    ) -> Result<Self, CellSplitAutomationErrorV1> {
        if lease_duration_ms == 0 {
            return Err(CellSplitAutomationErrorV1::TaskFlow(
                "TaskFlow lease duration must be non-zero".to_string(),
            ));
        }
        Ok(Self {
            store,
            fence,
            lease_duration_ms,
        })
    }

    #[must_use]
    pub fn store(&self) -> &AutomationStore {
        &self.store
    }

    #[must_use]
    pub fn fence(&self) -> &TaskFlowFence {
        &self.fence
    }

    async fn snapshot(
        &self,
        split_id: &StableId,
    ) -> Result<Option<CellSplitTaskFlowSnapshotV1>, CellSplitAutomationErrorV1> {
        self.snapshot_with_role_ledger(split_id, /* role_ledger */ None)
            .await
    }

    /// Uses page.run and opaque continuations after the complete verifier.
    /// csl2 is resolved only from this actual witnessed owner, never from a
    /// caller-supplied digest map. The legacy entry supplies no resolver.
    async fn snapshot_with_role_ledger(
        &self,
        split_id: &StableId,
        role_ledger: Option<&CellSplitLearningLedgerJournalOwnerV1>,
    ) -> Result<Option<CellSplitTaskFlowSnapshotV1>, CellSplitAutomationErrorV1> {
        validate_cell_split_taskflow_ids(split_id)?;
        let role_view = role_ledger
            .map(|owner| CellSplitRoleLedgerViewV1::read(owner, split_id))
            .transpose()?;
        let run_id = cell_split_run_id(split_id);
        // Keep the full owner projection private and bind every verified page
        // to it, including lease, fence, and wait state. A concurrent change
        // between this lookup and the first page is rejected conservatively.
        let Some(observed_run) = self
            .store
            .taskflow_run(&run_id)
            .await
            .map_err(taskflow_error)?
        else {
            return Ok(None);
        };
        let definition = cell_split_taskflow_definition().map_err(taskflow_error)?;
        let registered = self
            .store
            .taskflow_definition(CELL_SPLIT_TASKFLOW_ID_V1, CELL_SPLIT_TASKFLOW_VERSION_V1)
            .await
            .map_err(taskflow_error)?
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "TaskFlow definition missing",
            ))?;
        if registered != definition {
            return Err(CellSplitAutomationErrorV1::Binding("TaskFlow definition"));
        }
        let mut cursor = None;
        let mut pinned_run: Option<TaskFlowRun> = None;
        let mut lifecycle_events = Vec::new();
        let mut role_payloads = Vec::new();
        let mut pending_wait: Option<String> = None;
        let mut last_wait_token: Option<String> = None;
        let mut last_role_payload = Vec::new();
        let mut total_events = 0_usize;
        let mut total_payload_bytes = 0_usize;
        let mut terminal = None;
        loop {
            let page = self
                .store
                .taskflow_event_page(&run_id, cursor.as_ref())
                .await
                .map_err(taskflow_error)?;
            if !page.run.matches_verified_snapshot(&observed_run) {
                return Err(CellSplitAutomationErrorV1::Binding(
                    "TaskFlow pagination changed",
                ));
            }
            validate_cell_split_taskflow_binding(
                &observed_run,
                split_id,
                &definition,
                &self.fence,
            )?;
            if let Some(pinned) = &pinned_run {
                if !page.run.matches_verified_snapshot(pinned) {
                    return Err(CellSplitAutomationErrorV1::Binding(
                        "TaskFlow pagination changed",
                    ));
                }
            } else {
                pinned_run = Some(observed_run.clone());
            }
            if page.events.is_empty() {
                return Err(CellSplitAutomationErrorV1::Binding("empty TaskFlow page"));
            }
            for event in &page.events {
                total_events = total_events
                    .checked_add(1)
                    .ok_or(CellSplitAutomationErrorV1::Binding("TaskFlow event count"))?;
                total_payload_bytes = total_payload_bytes
                    .checked_add(event.payload_json.len())
                    .ok_or(CellSplitAutomationErrorV1::Binding(
                        "TaskFlow payload count",
                    ))?;
                if total_events > CELL_SPLIT_MAX_TASKFLOW_EVENTS
                    || total_payload_bytes > CELL_SPLIT_MAX_TASKFLOW_PAYLOAD_BYTES
                    || event.event_seq != total_events as u64
                    || event.owner_agent_id != self.fence.owner_agent_id
                    || event.run_id != run_id
                    || terminal.is_some()
                {
                    return Err(CellSplitAutomationErrorV1::Binding(
                        "TaskFlow history bound",
                    ));
                }
                match event.transition.as_str() {
                    "run_created" | "lease_claimed" => {
                        if event.payload_json != "{}" {
                            return Err(CellSplitAutomationErrorV1::Binding("TaskFlow metadata"));
                        }
                    }
                    "started" => {
                        let value: TaskFlowTransition = serde_json::from_str(&event.payload_json)
                            .map_err(|_| {
                            CellSplitAutomationErrorV1::Binding("TaskFlow start")
                        })?;
                        if !matches!(value, TaskFlowTransition::Start)
                            || !lifecycle_events.is_empty()
                            || pending_wait.is_some()
                        {
                            return Err(CellSplitAutomationErrorV1::Binding("TaskFlow start"));
                        }
                    }
                    "waiting" => {
                        let value: TaskFlowTransition = serde_json::from_str(&event.payload_json)
                            .map_err(|_| {
                            CellSplitAutomationErrorV1::Binding("TaskFlow wait")
                        })?;
                        let TaskFlowTransition::Wait { token, resume_node } = value else {
                            return Err(CellSplitAutomationErrorV1::Binding("TaskFlow wait"));
                        };
                        let (lifecycle, payload) =
                            decode_lifecycle_event_with_role_ledger(&token, role_view.as_ref())?;
                        let expected_resume = (lifecycle.from != lifecycle.to)
                            .then(|| lifecycle_node(lifecycle.to).to_string());
                        if pending_wait.is_some()
                            || resume_node != expected_resume
                            || lifecycle_events.len() >= CELL_SPLIT_MAX_LIFECYCLE_EVENTS
                        {
                            return Err(CellSplitAutomationErrorV1::Binding(
                                "TaskFlow lifecycle wait",
                            ));
                        }
                        lifecycle_events.push(lifecycle);
                        last_role_payload = payload.clone();
                        if !payload.is_empty() {
                            role_payloads.push(payload);
                        }
                        pending_wait = Some(token.clone());
                        last_wait_token = Some(token);
                    }
                    "resumed" => {
                        let value: TaskFlowTransition = serde_json::from_str(&event.payload_json)
                            .map_err(|_| {
                            CellSplitAutomationErrorV1::Binding("TaskFlow resume")
                        })?;
                        let TaskFlowTransition::Resume { token } = value else {
                            return Err(CellSplitAutomationErrorV1::Binding("TaskFlow resume"));
                        };
                        if pending_wait.as_deref() != Some(token.as_str()) {
                            return Err(CellSplitAutomationErrorV1::Binding(
                                "TaskFlow resume binding",
                            ));
                        }
                        pending_wait = None;
                    }
                    "succeeded" | "failed" => {
                        if pending_wait.is_some() {
                            return Err(CellSplitAutomationErrorV1::Binding(
                                "terminal before resume",
                            ));
                        }
                        let lifecycle =
                            lifecycle_events
                                .last()
                                .ok_or(CellSplitAutomationErrorV1::Binding(
                                    "TaskFlow terminal intent",
                                ))?;
                        let token = last_wait_token.as_deref().ok_or(
                            CellSplitAutomationErrorV1::Binding("TaskFlow terminal token"),
                        )?;
                        let value: TaskFlowTransition = serde_json::from_str(&event.payload_json)
                            .map_err(|_| {
                            CellSplitAutomationErrorV1::Binding("TaskFlow terminal")
                        })?;
                        let expected = terminal_transition(lifecycle, token)?.ok_or(
                            CellSplitAutomationErrorV1::Binding("TaskFlow unexpected terminal"),
                        )?;
                        if value != expected {
                            return Err(CellSplitAutomationErrorV1::Binding(
                                "terminal intent differs",
                            ));
                        }
                        terminal = Some(if lifecycle.to == CellSplitLifecycleStateV1::Retired {
                            TaskFlowRunState::Succeeded
                        } else {
                            TaskFlowRunState::Failed
                        });
                    }
                    _ => {
                        return Err(CellSplitAutomationErrorV1::Binding(
                            "TaskFlow transition requires its separate owner",
                        ));
                    }
                }
            }
            cursor = page.next_cursor;
            if cursor.is_none() {
                break;
            }
        }
        let run = pinned_run.ok_or(CellSplitAutomationErrorV1::Binding("TaskFlow history"))?;
        let journal = CellSplitLifecycleJournalV1::replay(split_id.clone(), lifecycle_events)?;
        if run.current_node != lifecycle_node(journal.current_state)
            || (run.state == TaskFlowRunState::Waiting) != pending_wait.is_some()
            || run.wait_token != pending_wait
            || terminal.is_some_and(|state| state != run.state)
            || (matches!(
                run.state,
                TaskFlowRunState::Succeeded | TaskFlowRunState::Failed
            ) && terminal.is_none())
            || !matches!(
                run.state,
                TaskFlowRunState::Queued
                    | TaskFlowRunState::Running
                    | TaskFlowRunState::Waiting
                    | TaskFlowRunState::Succeeded
                    | TaskFlowRunState::Failed
            )
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow lifecycle projection",
            ));
        }
        Ok(Some(CellSplitTaskFlowSnapshotV1 {
            run,
            journal,
            role_payloads,
            pending_wait,
            last_wait_token,
            last_role_payload,
            event_count: total_events,
            payload_bytes: total_payload_bytes,
        }))
    }

    pub async fn load_async(
        &self,
        split_id: &StableId,
    ) -> Result<Option<CellSplitLifecycleJournalV1>, CellSplitAutomationErrorV1> {
        Ok(self
            .snapshot(split_id)
            .await?
            .and_then(|snapshot| (!snapshot.journal.events.is_empty()).then_some(snapshot.journal)))
    }

    /// Full bytes only: a digest or truncated record never replaces evidence.
    pub async fn role_qualification_payloads_async(
        &self,
        split_id: &StableId,
    ) -> Result<Vec<Vec<u8>>, CellSplitAutomationErrorV1> {
        Ok(self
            .snapshot(split_id)
            .await?
            .map_or_else(Vec::new, |snapshot| snapshot.role_payloads))
    }

    pub async fn commit_async(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        now_ms: u64,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        self.commit_async_with_role_qualification_payload(journal, &[], now_ms)
            .await
    }

    /// Oversize complete role evidence fails before any write. The global
    /// TaskFlow token bound stays 256; learning-ledger storage is separate.
    pub async fn commit_async_with_role_qualification(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        evidence: &CellRoleQualificationReplayV1,
        now_ms: u64,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        let payload = evidence
            .encode_bounded()
            .map_err(CellSplitAutomationErrorV1::Binding)?;
        self.commit_async_with_role_qualification_payload(journal, &payload, now_ms)
            .await
    }

    async fn commit_async_with_role_qualification_payload(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        role_qualification_payload: &[u8],
        now_ms: u64,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        validate_complete_cell_split_journal(journal)?;
        if role_qualification_payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow role payload capacity",
            ));
        }
        let mut tokens = Vec::with_capacity(journal.events.len());
        for (index, event) in journal.events.iter().enumerate() {
            let payload = (index + 1 == journal.events.len()
                && !role_qualification_payload.is_empty())
            .then_some(role_qualification_payload);
            tokens.push(encode_lifecycle_event(event, payload)?);
        }
        let plan = self
            .preflight_taskflow_commit(
                journal,
                role_qualification_payload,
                now_ms,
                tokens,
                /* role_ledger */ None,
            )
            .await?;
        self.publish_taskflow_commit(
            journal,
            role_qualification_payload,
            now_ms,
            plan,
            /* role_ledger */ None,
        )
        .await
    }

    /// No writes: validate the whole requested append and observe the exact
    /// TaskFlow prefix before a separate ledger may persist any full payload.
    async fn preflight_taskflow_commit(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        role_qualification_payload: &[u8],
        now_ms: u64,
        tokens: Vec<String>,
        role_ledger: Option<&CellSplitLearningLedgerJournalOwnerV1>,
    ) -> Result<CellSplitTaskFlowCommitPlanV1, CellSplitAutomationErrorV1> {
        validate_complete_cell_split_journal(journal)?;
        validate_cell_split_taskflow_ids(&journal.split_id)?;
        let expires = now_ms.checked_add(self.lease_duration_ms).ok_or(
            CellSplitAutomationErrorV1::Binding("TaskFlow timestamp range"),
        )?;
        if now_ms == 0
            || expires > i64::MAX as u64
            || role_qualification_payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES
            || (!role_qualification_payload.is_empty() && journal.events.is_empty())
            || tokens.len() != journal.events.len()
        {
            return Err(CellSplitAutomationErrorV1::Binding("TaskFlow commit input"));
        }
        for (event, token) in journal.events.iter().zip(&tokens) {
            if token.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES {
                return Err(CellSplitAutomationErrorV1::Binding(
                    "TaskFlow token capacity",
                ));
            }
            let _ = terminal_transition(event, token)?;
        }
        let definition = cell_split_taskflow_definition().map_err(taskflow_error)?;
        let _ = TaskFlowCommand::new(
            cell_split_run_id(&journal.split_id),
            "cell-split:input-validation",
            self.fence.clone(),
            /*expected_revision*/ 1,
            TaskFlowTransition::Start,
            now_ms,
        )
        .map_err(taskflow_error)?;
        let before = self
            .snapshot_with_role_ledger(&journal.split_id, role_ledger)
            .await?;
        validate_taskflow_append_budget(before.as_ref(), journal)?;
        if let Some(current) = &before {
            validate_cell_split_append(&current.journal, journal)?;
            validate_exact_retry_payload(current, journal, role_qualification_payload)?;
        }
        Ok(CellSplitTaskFlowCommitPlanV1 {
            definition,
            tokens,
            before,
        })
    }

    /// A prepared ledger is not an atomic TaskFlow commit. Re-read the exact
    /// TaskFlow state, retain its original full verifier/CAS and expose failure.
    async fn publish_taskflow_commit(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        role_qualification_payload: &[u8],
        now_ms: u64,
        plan: CellSplitTaskFlowCommitPlanV1,
        role_ledger: Option<&CellSplitLearningLedgerJournalOwnerV1>,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        let CellSplitTaskFlowCommitPlanV1 {
            definition,
            tokens,
            before,
        } = plan;
        let mut snapshot = self
            .snapshot_with_role_ledger(&journal.split_id, role_ledger)
            .await?;
        if !same_taskflow_snapshot(before.as_ref(), snapshot.as_ref()) {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow changed after preflight",
            ));
        }
        if snapshot.is_none() {
            self.store
                .register_taskflow_definition(&definition, &self.fence, now_ms)
                .await
                .map_err(taskflow_error)?;
            self.store
                .create_taskflow_run(
                    cell_split_run_id(&journal.split_id),
                    CELL_SPLIT_TASKFLOW_ID_V1,
                    CELL_SPLIT_TASKFLOW_VERSION_V1,
                    definition.definition_digest(),
                    cell_split_thread_id(&journal.split_id),
                    now_ms,
                )
                .await
                .map_err(taskflow_error)?;
            snapshot = self
                .snapshot_with_role_ledger(&journal.split_id, role_ledger)
                .await?;
        }
        let current =
            snapshot.ok_or(CellSplitAutomationErrorV1::Binding("TaskFlow run missing"))?;
        validate_cell_split_append(&current.journal, journal)?;
        validate_exact_retry_payload(&current, journal, role_qualification_payload)?;
        validate_taskflow_append_budget(Some(&current), journal)?;
        let mut current = self.ensure_run_ready(current, now_ms, role_ledger).await?;
        validate_cell_split_append(&current.journal, journal)?;
        current = self
            .finish_pending_terminal(current, now_ms, role_ledger)
            .await?;
        if current.journal.events.len() == journal.events.len() {
            validate_taskflow_state_for_journal(&current.run, journal)?;
            return Ok(());
        }
        let first_new = current.journal.events.len();
        for (index, event) in journal.events.iter().enumerate().skip(first_new) {
            if current.run.state != TaskFlowRunState::Running
                || current.journal.current_state != event.from
            {
                return Err(CellSplitAutomationErrorV1::Binding("TaskFlow append state"));
            }
            let transition = TaskFlowTransition::Wait {
                token: tokens[index].clone(),
                resume_node: (event.from != event.to).then(|| lifecycle_node(event.to).to_string()),
            };
            let command_id = format!("{}:event:{}:wait", current.run.run_id, event.sequence);
            current = self
                .apply_bound_command(current, command_id, transition, now_ms, role_ledger)
                .await?;
            validate_cell_split_append(&current.journal, journal)?;
            current = self.ensure_run_ready(current, now_ms, role_ledger).await?;
            current = self
                .finish_pending_terminal(current, now_ms, role_ledger)
                .await?;
        }
        if &current.journal != journal {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow committed journal",
            ));
        }
        validate_taskflow_state_for_journal(&current.run, journal)
    }

    async fn apply_bound_command(
        &self,
        expected: CellSplitTaskFlowSnapshotV1,
        command_id: String,
        transition: TaskFlowTransition,
        now_ms: u64,
        role_ledger: Option<&CellSplitLearningLedgerJournalOwnerV1>,
    ) -> Result<CellSplitTaskFlowSnapshotV1, CellSplitAutomationErrorV1> {
        let current = self
            .snapshot_with_role_ledger(&expected.journal.split_id, role_ledger)
            .await?
            .ok_or(CellSplitAutomationErrorV1::Binding("TaskFlow run missing"))?;
        if current.run != expected.run || current.journal != expected.journal {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow changed before mutation",
            ));
        }
        let command = TaskFlowCommand::new(
            current.run.run_id,
            command_id,
            self.fence.clone(),
            current.run.revision,
            transition,
            now_ms,
        )
        .map_err(taskflow_error)?;
        self.store
            .apply_taskflow_command(&command)
            .await
            .map_err(taskflow_error)?;
        self.snapshot_with_role_ledger(&current.journal.split_id, role_ledger)
            .await?
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "TaskFlow run missing after mutation",
            ))
    }

    async fn ensure_run_ready(
        &self,
        expected: CellSplitTaskFlowSnapshotV1,
        now_ms: u64,
        role_ledger: Option<&CellSplitLearningLedgerJournalOwnerV1>,
    ) -> Result<CellSplitTaskFlowSnapshotV1, CellSplitAutomationErrorV1> {
        if matches!(
            expected.run.state,
            TaskFlowRunState::Succeeded | TaskFlowRunState::Failed
        ) {
            validate_taskflow_state_for_journal(&expected.run, &expected.journal)?;
            return Ok(expected);
        }
        let before = self
            .snapshot_with_role_ledger(&expected.journal.split_id, role_ledger)
            .await?
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "TaskFlow claim run missing",
            ))?;
        if before.run != expected.run || before.journal != expected.journal {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow changed before claim",
            ));
        }
        let claimed = self
            .store
            .claim_taskflow_run(
                &before.run.run_id,
                &self.fence,
                now_ms,
                self.lease_duration_ms,
            )
            .await
            .map_err(taskflow_error)?;
        let mut current = self
            .snapshot_with_role_ledger(&before.journal.split_id, role_ledger)
            .await?
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "TaskFlow claim run missing",
            ))?;
        if current.run != claimed || current.journal != before.journal {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow changed during claim",
            ));
        }
        if current.run.state == TaskFlowRunState::Queued {
            let command_id = format!("{}:start", current.run.run_id);
            current = self
                .apply_bound_command(
                    current,
                    command_id,
                    TaskFlowTransition::Start,
                    now_ms,
                    role_ledger,
                )
                .await?;
        }
        if current.run.state == TaskFlowRunState::Waiting {
            let token = current
                .pending_wait
                .clone()
                .ok_or(CellSplitAutomationErrorV1::Binding(
                    "TaskFlow pending lifecycle token",
                ))?;
            let command_id = format!("{}:resume:{}", current.run.run_id, current.run.revision);
            current = self
                .apply_bound_command(
                    current,
                    command_id,
                    TaskFlowTransition::Resume { token },
                    now_ms,
                    role_ledger,
                )
                .await?;
        }
        if current.run.state != TaskFlowRunState::Running {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow writable state",
            ));
        }
        Ok(current)
    }

    /// Finish only the recorded lifecycle terminal intent under the current
    /// fence. This never invokes or infers completion of an external effect.
    async fn finish_pending_terminal(
        &self,
        current: CellSplitTaskFlowSnapshotV1,
        now_ms: u64,
        role_ledger: Option<&CellSplitLearningLedgerJournalOwnerV1>,
    ) -> Result<CellSplitTaskFlowSnapshotV1, CellSplitAutomationErrorV1> {
        let Some(event) = current.journal.events.last() else {
            return Ok(current);
        };
        let Some(token) = current.last_wait_token.as_deref() else {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow terminal token",
            ));
        };
        let Some(transition) = terminal_transition(event, token)? else {
            return Ok(current);
        };
        if matches!(
            current.run.state,
            TaskFlowRunState::Succeeded | TaskFlowRunState::Failed
        ) {
            validate_taskflow_state_for_journal(&current.run, &current.journal)?;
            return Ok(current);
        }
        if current.run.state != TaskFlowRunState::Running || current.pending_wait.is_some() {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow terminal recovery state",
            ));
        }
        let command_id = format!("{}:event:{}:terminal", current.run.run_id, event.sequence);
        self.apply_bound_command(current, command_id, transition, now_ms, role_ledger)
            .await
    }
}

fn same_taskflow_snapshot(
    left: Option<&CellSplitTaskFlowSnapshotV1>,
    right: Option<&CellSplitTaskFlowSnapshotV1>,
) -> bool {
    match (left, right) {
        (None, None) => true,
        (Some(left), Some(right)) => {
            left.run == right.run
                && left.journal == right.journal
                && left.role_payloads == right.role_payloads
                && left.last_role_payload == right.last_role_payload
        }
        _ => false,
    }
}

/// A bounded read of an actual owned, witnessed ledger. This is not an
/// independently constructible completion certificate or an authorization.
struct CellSplitRoleLedgerViewV1 {
    binding: Digest32,
    journal: CellSplitLifecycleJournalV1,
    records: Vec<CellSplitLifecycleRecordV1>,
}

impl CellSplitRoleLedgerViewV1 {
    fn read(
        owner: &CellSplitLearningLedgerJournalOwnerV1,
        split_id: &StableId,
    ) -> Result<Self, CellSplitAutomationErrorV1> {
        let anchor = owner.ledger.anchor().map_err(learning_ledger_error)?;
        if anchor.sequence > CELL_SPLIT_MAX_LIFECYCLE_EVENTS as u64
            || owner
                .ledger
                .witness_frontier()
                .map_err(learning_ledger_error)?
                .anchor
                != anchor
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role ledger witness or capacity",
            ));
        }
        let records = owner.ledger.records().map_err(learning_ledger_error)?;
        let journal = match owner.load(split_id)? {
            Some(journal) => journal,
            None => CellSplitLifecycleJournalV1::replay(split_id.clone(), Vec::new())?,
        };
        validate_complete_cell_split_journal(&journal)?;
        if records.len() != journal.events.len()
            || records.len() as u64 != anchor.sequence
            || owner.ledger.anchor().map_err(learning_ledger_error)? != anchor
            || owner
                .ledger
                .witness_frontier()
                .map_err(learning_ledger_error)?
                .anchor
                != anchor
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role ledger changed during read",
            ));
        }
        let mut payload_bytes = 0_usize;
        for record in &records {
            payload_bytes = payload_bytes
                .checked_add(record.role_qualification_payload.len())
                .ok_or(CellSplitAutomationErrorV1::Binding(
                    "role ledger payload capacity",
                ))?;
            if record.role_qualification_payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES
                || payload_bytes > CELL_SPLIT_MAX_TASKFLOW_PAYLOAD_BYTES
            {
                return Err(CellSplitAutomationErrorV1::Binding(
                    "role ledger payload capacity",
                ));
            }
        }
        Ok(Self {
            binding: owner.ledger.binding_digest(),
            journal,
            records,
        })
    }

    fn record(
        &self,
        event: &CellSplitLifecycleEventV1,
    ) -> Result<&CellSplitLifecycleRecordV1, CellSplitAutomationErrorV1> {
        let index = usize::try_from(event.sequence)
            .map_err(|_| CellSplitAutomationErrorV1::Binding("role ledger sequence"))?;
        let record = self
            .records
            .get(index)
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "role ledger record missing",
            ))?;
        if self.journal.events.get(index) != Some(event)
            || record.split_id != self.journal.split_id
            || record.record_id != lifecycle_record_id(&self.journal.split_id, event.sequence)?
            || record.lifecycle_sequence != event.sequence
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role ledger exact event",
            ));
        }
        Ok(record)
    }

    fn resolve(
        &self,
        event: &CellSplitLifecycleEventV1,
        reference: Digest32,
    ) -> Result<Vec<u8>, CellSplitAutomationErrorV1> {
        let record = self.record(event)?;
        if role_ledger_reference(self.binding, record)? != reference {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role ledger reference differs",
            ));
        }
        // Full bytes from the witnessed record, not a digest substitute.
        // No decoder is provided by CellRoleQualificationReplayV1.
        Ok(record.role_qualification_payload.clone())
    }
}

fn role_ledger_reference(
    binding: Digest32,
    record: &CellSplitLifecycleRecordV1,
) -> Result<Digest32, CellSplitAutomationErrorV1> {
    let payload = &record.role_qualification_payload;
    if binding.is_zero()
        || payload.is_empty()
        || payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES
        || !payload.starts_with(
            crate::cell_role_qualification_replay::CELL_ROLE_QUALIFICATION_REPLAY_SCHEMA_V1
                .as_bytes(),
        )
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "role ledger payload schema or capacity",
        ));
    }
    let mut bytes = b"hepta.cell-split.taskflow-role-ledger-reference.v2".to_vec();
    bytes.extend_from_slice(binding.as_array());
    push_id(&mut bytes, &record.record_id);
    push_id(&mut bytes, &record.split_id);
    bytes.extend_from_slice(&record.lifecycle_sequence.to_be_bytes());
    bytes.push(record.from_state);
    bytes.push(record.to_state);
    bytes.extend_from_slice(record.evidence_digest.as_array());
    bytes.extend_from_slice(record.state_digest.as_array());
    bytes.extend_from_slice(record.taskflow_event_digest.as_array());
    bytes.extend_from_slice(record.support_digest.as_array());
    let payload_len = u32::try_from(payload.len())
        .map_err(|_| CellSplitAutomationErrorV1::Binding("role ledger payload length"))?;
    bytes.extend_from_slice(&payload_len.to_be_bytes());
    bytes.extend_from_slice(payload);
    Ok(Digest32::of_bytes(&bytes))
}

fn encode_lifecycle_event_with_role_reference(
    event: &CellSplitLifecycleEventV1,
    reference: Digest32,
) -> Result<String, CellSplitAutomationErrorV1> {
    let token = format!(
        "csl2:{}:{}:{}:{}:{}:{}",
        event.sequence,
        lifecycle_state_tag(event.from),
        lifecycle_state_tag(event.to),
        event.evidence_digest,
        event.state_digest,
        reference,
    );
    if token.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow role reference capacity",
        ));
    }
    Ok(token)
}

fn decode_lifecycle_event_with_role_ledger(
    token: &str,
    role_view: Option<&CellSplitRoleLedgerViewV1>,
) -> Result<(CellSplitLifecycleEventV1, Vec<u8>), CellSplitAutomationErrorV1> {
    if token.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow token capacity",
        ));
    }
    if let Some(fields) = token.strip_prefix("csl2:") {
        let view = role_view.ok_or(CellSplitAutomationErrorV1::Binding(
            "csl2 requires the actual witnessed role ledger",
        ))?;
        let (event_fields, reference) = fields
            .rsplit_once(':')
            .ok_or(CellSplitAutomationErrorV1::Binding("csl2 reference fields"))?;
        if event_fields.split(':').count() != 5 {
            return Err(CellSplitAutomationErrorV1::Binding("csl2 event fields"));
        }
        let reference = Digest32::from_str(reference)
            .map_err(|_| CellSplitAutomationErrorV1::Binding("csl2 reference digest"))?;
        let (event, inline) = decode_lifecycle_event_with_payload(&format!("csl1:{event_fields}"))?;
        if !inline.is_empty() {
            return Err(CellSplitAutomationErrorV1::Binding(
                "csl2 unexpected inline payload",
            ));
        }
        let payload = view.resolve(&event, reference)?;
        return Ok((event, payload));
    }
    let (event, payload) = decode_lifecycle_event_with_payload(token)?;
    if let Some(view) = role_view {
        // A joint reader does not silently backfill or reinterpret legacy
        // records: any existing csl1 payload must match its actual ledger row.
        if view.record(&event)?.role_qualification_payload.as_slice() != payload.as_slice() {
            return Err(CellSplitAutomationErrorV1::Binding(
                "csl1 ledger payload differs",
            ));
        }
    }
    Ok((event, payload))
}

fn prepare_role_ledger_append(
    owner: &CellSplitLearningLedgerJournalOwnerV1,
    journal: &CellSplitLifecycleJournalV1,
    payload: &[u8],
) -> Result<Vec<CellSplitLifecycleRecordV1>, CellSplitAutomationErrorV1> {
    validate_complete_cell_split_journal(journal)?;
    if journal.events.is_empty()
        || journal.events.len() > owner.max_records
        || payload.is_empty()
        || payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "complete role ledger append capacity",
        ));
    }
    let current = CellSplitRoleLedgerViewV1::read(owner, &journal.split_id)?;
    validate_cell_split_append(&current.journal, journal)?;
    let mut records = Vec::with_capacity(journal.events.len());
    for (index, event) in journal.events.iter().enumerate() {
        let prefix = CellSplitLifecycleJournalV1::replay(
            journal.split_id.clone(),
            journal.events[..=index].to_vec(),
        )?;
        let role_payload = if let Some(existing) = current.records.get(index) {
            if index + 1 == journal.events.len()
                && existing.role_qualification_payload.as_slice() != payload
            {
                return Err(CellSplitAutomationErrorV1::Binding(
                    "exact final ledger payload differs",
                ));
            }
            existing.role_qualification_payload.clone()
        } else if index + 1 == journal.events.len() {
            payload.to_vec()
        } else {
            Vec::new()
        };
        let record = CellSplitLifecycleRecordV1 {
            record_id: lifecycle_record_id(&journal.split_id, event.sequence)?,
            split_id: journal.split_id.clone(),
            lifecycle_sequence: event.sequence,
            from_state: ledger_lifecycle_state_tag(event.from),
            to_state: ledger_lifecycle_state_tag(event.to),
            evidence_digest: event.evidence_digest,
            state_digest: event.state_digest,
            taskflow_event_digest: owner_event_digest(&journal.split_id, event),
            support_digest: lifecycle_support_digest(&prefix),
            role_qualification_payload: role_payload,
        };
        // These original record limits and full journal replay make every
        // planned frame fit the existing 64 KiB frame ceiling before append.
        if record.record_id.as_str().len() > 4_096
            || record.split_id.as_str().len() > 4_096
            || record.evidence_digest.is_zero()
            || record.state_digest.is_zero()
            || record.taskflow_event_digest.is_zero()
            || record.support_digest.is_zero()
            || record.role_qualification_payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role ledger record shape",
            ));
        }
        if current
            .records
            .get(index)
            .is_some_and(|existing| existing != &record)
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role ledger prefix differs",
            ));
        }
        records.push(record);
    }
    Ok(records)
}

fn commit_prepared_role_ledger_append(
    owner: &mut CellSplitLearningLedgerJournalOwnerV1,
    journal: &CellSplitLifecycleJournalV1,
    records: &[CellSplitLifecycleRecordV1],
) -> Result<(), CellSplitAutomationErrorV1> {
    let current = CellSplitRoleLedgerViewV1::read(owner, &journal.split_id)?;
    if current.records.len() > records.len()
        || current.records.as_slice() != &records[..current.records.len()]
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "role ledger changed before append",
        ));
    }
    for record in &records[current.records.len()..] {
        let predecessor = owner
            .ledger
            .anchor()
            .map_err(learning_ledger_error)?
            .chain_digest;
        owner
            .ledger
            .append(predecessor, record.clone())
            .map_err(learning_ledger_error)?;
    }
    let witnessed = CellSplitRoleLedgerViewV1::read(owner, &journal.split_id)?;
    if witnessed.journal != *journal || witnessed.records.as_slice() != records {
        return Err(CellSplitAutomationErrorV1::Binding(
            "role ledger witnessed append differs",
        ));
    }
    Ok(())
}

impl CellSplitTaskFlowJournalOwnerV1 {
    /// Full journal read with explicit resolution of every csl2 reference.
    /// Legacy load_async remains compatible with csl1 and rejects unresolved csl2.
    pub async fn load_async_with_role_ledger(
        &self,
        split_id: &StableId,
        ledger: &CellSplitLearningLedgerJournalOwnerV1,
    ) -> Result<Option<CellSplitLifecycleJournalV1>, CellSplitAutomationErrorV1> {
        Ok(self
            .snapshot_with_role_ledger(split_id, Some(ledger))
            .await?
            .and_then(|snapshot| (!snapshot.journal.events.is_empty()).then_some(snapshot.journal)))
    }

    /// Return complete schema-labelled bytes from actual witnessed records.
    /// This is not a decode/validation API for business or host authority.
    pub async fn role_qualification_payloads_async_with_ledger(
        &self,
        split_id: &StableId,
        ledger: &CellSplitLearningLedgerJournalOwnerV1,
    ) -> Result<Vec<Vec<u8>>, CellSplitAutomationErrorV1> {
        Ok(self
            .snapshot_with_role_ledger(split_id, Some(ledger))
            .await?
            .map_or_else(Vec::new, |snapshot| snapshot.role_payloads))
    }

    /// Preflight all records, tokens, capacities and the observed TaskFlow
    /// prefix; persist and re-read the witnessed ledger; then publish references.
    /// The two stores are NOT atomic. Any later error may leave a witnessed
    /// ledger prefix ahead of TaskFlow. Reconcile the same exact bytes; never
    /// redispatch an effect or treat a reference alone as completion evidence.
    pub async fn commit_async_with_role_qualification_in_ledger(
        &self,
        ledger: &mut CellSplitLearningLedgerJournalOwnerV1,
        journal: &CellSplitLifecycleJournalV1,
        evidence: &CellRoleQualificationReplayV1,
        now_ms: u64,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        let payload = evidence
            .encode_bounded()
            .map_err(CellSplitAutomationErrorV1::Binding)?;
        let records = prepare_role_ledger_append(ledger, journal, &payload)?;
        let binding = ledger.ledger.binding_digest();
        let mut tokens = Vec::with_capacity(records.len());
        for (event, record) in journal.events.iter().zip(&records) {
            let token = if record.role_qualification_payload.is_empty() {
                encode_lifecycle_event(event, /* payload */ None)?
            } else {
                encode_lifecycle_event_with_role_reference(
                    event,
                    role_ledger_reference(binding, record)?,
                )?
            };
            let _ = terminal_transition(event, &token)?;
            tokens.push(token);
        }
        let plan = self
            .preflight_taskflow_commit(journal, &payload, now_ms, tokens, Some(&*ledger))
            .await?;
        commit_prepared_role_ledger_append(ledger, journal, &records)?;
        self.publish_taskflow_commit(journal, &payload, now_ms, plan, Some(&*ledger))
            .await
    }
}

fn validate_taskflow_append_budget(
    current: Option<&CellSplitTaskFlowSnapshotV1>,
    target: &CellSplitLifecycleJournalV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    let old_lifecycle = current.map_or(0, |value| value.journal.events.len());
    let appended = target.events.len().checked_sub(old_lifecycle).ok_or(
        CellSplitAutomationErrorV1::Binding("TaskFlow append regression"),
    )?;
    let already_terminal = current.is_some_and(|value| {
        matches!(
            value.run.state,
            TaskFlowRunState::Succeeded | TaskFlowRunState::Failed
        )
    });
    // Wait/Resume/terminal per event, plus creation, claim and recovery.
    // Conservative admission reserves the complete append before any write.
    let extra_events = appended
        .checked_mul(3)
        .and_then(|count| count.checked_add(if already_terminal { 0 } else { 5 }))
        .ok_or(CellSplitAutomationErrorV1::Binding(
            "TaskFlow append event budget",
        ))?;
    let extra_bytes = extra_events
        .checked_mul(CELL_SPLIT_TASKFLOW_TOKEN_BYTES + 256)
        .ok_or(CellSplitAutomationErrorV1::Binding(
            "TaskFlow append byte budget",
        ))?;
    if current
        .map_or(0, |value| value.event_count)
        .checked_add(extra_events)
        .is_none_or(|count| count > CELL_SPLIT_MAX_TASKFLOW_EVENTS)
        || current
            .map_or(0, |value| value.payload_bytes)
            .checked_add(extra_bytes)
            .is_none_or(|count| count > CELL_SPLIT_MAX_TASKFLOW_PAYLOAD_BYTES)
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow complete append capacity",
        ));
    }
    Ok(())
}

fn validate_complete_cell_split_journal(
    journal: &CellSplitLifecycleJournalV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    if journal.events.len() > CELL_SPLIT_MAX_LIFECYCLE_EVENTS {
        return Err(CellSplitAutomationErrorV1::Binding(
            "lifecycle journal capacity",
        ));
    }
    let replayed =
        CellSplitLifecycleJournalV1::replay(journal.split_id.clone(), journal.events.clone())?;
    if &replayed != journal {
        return Err(CellSplitAutomationErrorV1::Binding(
            "complete lifecycle journal",
        ));
    }
    Ok(())
}

fn validate_cell_split_append(
    current: &CellSplitLifecycleJournalV1,
    proposed: &CellSplitLifecycleJournalV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    if current.split_id != proposed.split_id
        || current.events.len() > proposed.events.len()
        || current.events != proposed.events[..current.events.len()]
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "append-only lifecycle journal",
        ));
    }
    Ok(())
}

fn validate_exact_retry_payload(
    current: &CellSplitTaskFlowSnapshotV1,
    proposed: &CellSplitLifecycleJournalV1,
    payload: &[u8],
) -> Result<(), CellSplitAutomationErrorV1> {
    if current.journal.events.len() == proposed.events.len() && !payload.is_empty() {
        if current.last_wait_token.is_none() {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role payload without lifecycle event",
            ));
        }
        if current.last_role_payload.as_slice() != payload {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role payload differs on retry",
            ));
        }
    }
    Ok(())
}

fn cell_split_thread_id(split_id: &StableId) -> String {
    format!("cell-split:thread:{}", split_id.as_str())
}

fn validate_cell_split_taskflow_ids(split_id: &StableId) -> Result<(), CellSplitAutomationErrorV1> {
    for value in [
        cell_split_run_id(split_id),
        cell_split_thread_id(split_id),
        format!(
            "{}:event:{}:terminal",
            cell_split_run_id(split_id),
            u64::MAX
        ),
        format!("{}:resume:{}", cell_split_run_id(split_id), u64::MAX),
    ] {
        if value.is_empty()
            || value.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES
            || value.bytes().any(|byte| byte < 0x20)
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow identifier capacity",
            ));
        }
    }
    Ok(())
}

fn validate_cell_split_taskflow_binding(
    run: &TaskFlowRun,
    split_id: &StableId,
    definition: &TaskFlowDefinition,
    fence: &TaskFlowFence,
) -> Result<(), CellSplitAutomationErrorV1> {
    if run.owner_agent_id != fence.owner_agent_id
        || run.run_id != cell_split_run_id(split_id)
        || run.thread_id != cell_split_thread_id(split_id)
        || run.workflow_id != CELL_SPLIT_TASKFLOW_ID_V1
        || run.workflow_version != CELL_SPLIT_TASKFLOW_VERSION_V1
        || run.definition_digest != *definition.definition_digest()
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow immutable workflow/run identity",
        ));
    }
    Ok(())
}

fn terminal_transition(
    event: &CellSplitLifecycleEventV1,
    token: &str,
) -> Result<Option<TaskFlowTransition>, CellSplitAutomationErrorV1> {
    if event.to == CellSplitLifecycleStateV1::Retired {
        return Ok(Some(TaskFlowTransition::Succeed {
            output_digest: digest_to_sha(event.state_digest)?,
        }));
    }
    if matches!(
        event.to,
        CellSplitLifecycleStateV1::Quarantined | CellSplitLifecycleStateV1::RolledBack
    ) {
        let reason = format!("cell-split-terminal:{token}");
        if reason.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow terminal reason capacity",
            ));
        }
        return Ok(Some(TaskFlowTransition::Fail { reason }));
    }
    Ok(None)
}

const CELL_SPLIT_TASKFLOW_VERSION_V1: u32 = 1;

fn taskflow_error(error: TaskFlowError) -> CellSplitAutomationErrorV1 {
    if matches!(&error, TaskFlowError::StaleFence) {
        CellSplitAutomationErrorV1::TaskFlow("stale TaskFlow fence".to_string())
    } else {
        CellSplitAutomationErrorV1::TaskFlow(error.to_string())
    }
}

fn digest_to_sha(value: Digest32) -> Result<Sha256Digest, CellSplitAutomationErrorV1> {
    Sha256Digest::parse(value.to_string()).map_err(CellSplitAutomationErrorV1::TaskFlow)
}

fn cell_split_run_id(split_id: &StableId) -> String {
    format!("cell-split:run:{}", split_id.as_str())
}

fn lifecycle_node(state: CellSplitLifecycleStateV1) -> &'static str {
    match state {
        CellSplitLifecycleStateV1::Proposed => "proposed",
        CellSplitLifecycleStateV1::EvaluationPending => "evaluation_pending",
        CellSplitLifecycleStateV1::EvaluationAccepted => "evaluation_accepted",
        CellSplitLifecycleStateV1::CanaryRunning => "canary_running",
        CellSplitLifecycleStateV1::Retained => "retained",
        CellSplitLifecycleStateV1::Quarantined => "quarantined",
        CellSplitLifecycleStateV1::Retired => "retired",
        CellSplitLifecycleStateV1::RolledBack => "rolled_back",
    }
}

fn lifecycle_state_tag(state: CellSplitLifecycleStateV1) -> u8 {
    match state {
        CellSplitLifecycleStateV1::Proposed => 0,
        CellSplitLifecycleStateV1::EvaluationPending => 1,
        CellSplitLifecycleStateV1::EvaluationAccepted => 2,
        CellSplitLifecycleStateV1::CanaryRunning => 3,
        CellSplitLifecycleStateV1::Retained => 4,
        CellSplitLifecycleStateV1::Quarantined => 5,
        CellSplitLifecycleStateV1::Retired => 6,
        CellSplitLifecycleStateV1::RolledBack => 7,
    }
}

fn lifecycle_state_from_tag(tag: u8) -> Option<CellSplitLifecycleStateV1> {
    Some(match tag {
        0 => CellSplitLifecycleStateV1::Proposed,
        1 => CellSplitLifecycleStateV1::EvaluationPending,
        2 => CellSplitLifecycleStateV1::EvaluationAccepted,
        3 => CellSplitLifecycleStateV1::CanaryRunning,
        4 => CellSplitLifecycleStateV1::Retained,
        5 => CellSplitLifecycleStateV1::Quarantined,
        6 => CellSplitLifecycleStateV1::Retired,
        7 => CellSplitLifecycleStateV1::RolledBack,
        _ => return None,
    })
}

fn encode_lifecycle_event(
    event: &CellSplitLifecycleEventV1,
    payload: Option<&[u8]>,
) -> Result<String, CellSplitAutomationErrorV1> {
    let mut token = format!(
        "csl1:{}:{}:{}:{}:{}",
        event.sequence,
        lifecycle_state_tag(event.from),
        lifecycle_state_tag(event.to),
        event.evidence_digest,
        event.state_digest,
    );
    if token.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow token capacity",
        ));
    }
    if let Some(payload) = payload {
        let extra = payload
            .len()
            .checked_mul(2)
            .and_then(|bytes| bytes.checked_add(1))
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "TaskFlow role payload capacity",
            ))?;
        if extra > CELL_SPLIT_TASKFLOW_TOKEN_BYTES - token.len() {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow role payload capacity",
            ));
        }
        token.push(':');
        token.push_str(&hex_encode(payload));
    }
    Ok(token)
}

fn decode_lifecycle_event_with_payload(
    token: &str,
) -> Result<(CellSplitLifecycleEventV1, Vec<u8>), CellSplitAutomationErrorV1> {
    if token.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow token capacity",
        ));
    }
    let mut fields = token.split(':');
    if fields.next() != Some("csl1") {
        return Err(CellSplitAutomationErrorV1::TaskFlow(
            "TaskFlow event is not a cell-split lifecycle token".to_string(),
        ));
    }
    let sequence = fields
        .next()
        .ok_or_else(|| {
            CellSplitAutomationErrorV1::TaskFlow("lifecycle token sequence".to_string())
        })?
        .parse::<u64>()
        .map_err(|_| {
            CellSplitAutomationErrorV1::TaskFlow("lifecycle token sequence".to_string())
        })?;
    let from = lifecycle_state_from_tag(
        fields
            .next()
            .ok_or_else(|| {
                CellSplitAutomationErrorV1::TaskFlow("lifecycle token from".to_string())
            })?
            .parse::<u8>()
            .map_err(|_| {
                CellSplitAutomationErrorV1::TaskFlow("lifecycle token from".to_string())
            })?,
    )
    .ok_or_else(|| CellSplitAutomationErrorV1::TaskFlow("lifecycle token from".to_string()))?;
    let to = lifecycle_state_from_tag(
        fields
            .next()
            .ok_or_else(|| CellSplitAutomationErrorV1::TaskFlow("lifecycle token to".to_string()))?
            .parse::<u8>()
            .map_err(|_| CellSplitAutomationErrorV1::TaskFlow("lifecycle token to".to_string()))?,
    )
    .ok_or_else(|| CellSplitAutomationErrorV1::TaskFlow("lifecycle token to".to_string()))?;
    let evidence_digest = Digest32::from_str(fields.next().ok_or_else(|| {
        CellSplitAutomationErrorV1::TaskFlow("lifecycle token evidence".to_string())
    })?)
    .map_err(|_| CellSplitAutomationErrorV1::TaskFlow("lifecycle token evidence".to_string()))?;
    let state_digest = Digest32::from_str(fields.next().ok_or_else(|| {
        CellSplitAutomationErrorV1::TaskFlow("lifecycle token state".to_string())
    })?)
    .map_err(|_| CellSplitAutomationErrorV1::TaskFlow("lifecycle token state".to_string()))?;
    let payload = match fields.next() {
        None => Vec::new(),
        Some(value) if fields.next().is_none() => hex_decode(value)?,
        Some(_) => {
            return Err(CellSplitAutomationErrorV1::TaskFlow(
                "lifecycle token has trailing fields".to_string(),
            ));
        }
    };
    if payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES {
        return Err(CellSplitAutomationErrorV1::TaskFlow(
            "role qualification payload exceeds TaskFlow capacity".to_string(),
        ));
    }
    Ok((
        CellSplitLifecycleEventV1 {
            sequence,
            from,
            to,
            evidence_digest,
            state_digest,
        },
        payload,
    ))
}

fn hex_encode(bytes: &[u8]) -> String {
    let mut encoded = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        use std::fmt::Write as _;
        let _ = write!(encoded, "{byte:02x}");
    }
    encoded
}

fn hex_decode(value: &str) -> Result<Vec<u8>, CellSplitAutomationErrorV1> {
    if value.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES || !value.len().is_multiple_of(2) {
        return Err(CellSplitAutomationErrorV1::TaskFlow(
            "role qualification payload is not even-length hex".to_string(),
        ));
    }
    let mut bytes = Vec::with_capacity(value.len() / 2);
    for pair in value.as_bytes().as_chunks::<2>().0 {
        let text = std::str::from_utf8(pair).map_err(|_| {
            CellSplitAutomationErrorV1::TaskFlow(
                "role qualification payload is not UTF-8 hex".to_string(),
            )
        })?;
        let byte = u8::from_str_radix(text, 16).map_err(|_| {
            CellSplitAutomationErrorV1::TaskFlow(
                "role qualification payload is not hex".to_string(),
            )
        })?;
        bytes.push(byte);
    }
    Ok(bytes)
}

fn validate_taskflow_state_for_journal(
    run: &TaskFlowRun,
    journal: &CellSplitLifecycleJournalV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    let expected = match journal.current_state {
        CellSplitLifecycleStateV1::Retired => TaskFlowRunState::Succeeded,
        CellSplitLifecycleStateV1::Quarantined | CellSplitLifecycleStateV1::RolledBack => {
            TaskFlowRunState::Failed
        }
        _ => TaskFlowRunState::Running,
    };
    if run.current_node != lifecycle_node(journal.current_state)
        || run.state != expected
        || run.wait_token.is_some()
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow committed lifecycle state",
        ));
    }
    Ok(())
}

fn cell_split_taskflow_definition() -> Result<TaskFlowDefinition, TaskFlowError> {
    let mut nodes = vec![
        TaskFlowNodeSpec::new("proposed", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("evaluation_pending", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("evaluation_accepted", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("canary_running", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("retained", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("quarantined", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("retired", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("rolled_back", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("task_success", TaskFlowNodeKind::TerminalSuccess),
        TaskFlowNodeSpec::new("task_failure", TaskFlowNodeKind::TerminalFailure),
    ];
    // The graph captures the lifecycle transition ABI.  Self-transitions are
    // represented by a Wait without a resume node because TaskFlow forbids
    // graph self-loops while lifecycle evaluation may remain pending.
    let mut edges = vec![
        TaskFlowEdgeSpec::new("proposed", "evaluation_pending"),
        TaskFlowEdgeSpec::new("proposed", "evaluation_accepted"),
        TaskFlowEdgeSpec::new("proposed", "quarantined"),
        TaskFlowEdgeSpec::new("evaluation_pending", "evaluation_accepted"),
        TaskFlowEdgeSpec::new("evaluation_pending", "quarantined"),
        TaskFlowEdgeSpec::new("evaluation_accepted", "canary_running"),
        TaskFlowEdgeSpec::new("canary_running", "retained"),
        TaskFlowEdgeSpec::new("canary_running", "quarantined"),
        TaskFlowEdgeSpec::new("canary_running", "rolled_back"),
        TaskFlowEdgeSpec::new("retained", "retired"),
        TaskFlowEdgeSpec::new("retained", "rolled_back"),
    ];
    for state in [
        "proposed",
        "evaluation_pending",
        "evaluation_accepted",
        "canary_running",
        "retained",
        "quarantined",
        "retired",
        "rolled_back",
    ] {
        edges.push(TaskFlowEdgeSpec::new(state, "task_success"));
        edges.push(TaskFlowEdgeSpec::new(state, "task_failure"));
    }
    let policy_digest = Sha256Digest::for_bytes(b"hepta.learning.cell-split.taskflow.policy.v1");
    TaskFlowDefinition::new(
        CELL_SPLIT_TASKFLOW_ID_V1,
        CELL_SPLIT_TASKFLOW_VERSION_V1,
        "proposed",
        std::mem::take(&mut nodes),
        edges,
        Vec::new(),
        policy_digest,
    )
}

/// A deterministic phase identity derived from an already durable lifecycle
/// predecessor. It is ordinary data, not permission to contact a provider.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellSplitEffectPhaseV1 {
    Evaluation,
    Canary,
    Retirement,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitEffectRequestV1 {
    pub observation_owner_id: StableId,
    pub split_id: StableId,
    pub proposal_receipt_digest: Digest32,
    pub subject_digest: Digest32,
    pub phase: CellSplitEffectPhaseV1,
    pub phase_contract_digest: Digest32,
    pub predecessor_sequence: u64,
    pub predecessor_digest: Digest32,
}

impl CellSplitEffectRequestV1 {
    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning.cell-split.effect-request.v1".to_vec();
        push_id(&mut bytes, &self.observation_owner_id);
        push_id(&mut bytes, &self.split_id);
        for value in [
            self.proposal_receipt_digest,
            self.subject_digest,
            self.phase_contract_digest,
            self.predecessor_digest,
        ] {
            bytes.extend_from_slice(value.as_array());
        }
        bytes.push(match self.phase {
            CellSplitEffectPhaseV1::Evaluation => 0,
            CellSplitEffectPhaseV1::Canary => 1,
            CellSplitEffectPhaseV1::Retirement => 2,
        });
        bytes.extend_from_slice(&self.predecessor_sequence.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }
}

/// Reference to the external owner's retained, immutable completion record.
/// Nonzero fields bind metadata only. The registered owner must independently
/// establish authorized completion and preserve the full result for recovery.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitOwnerCompletionV1<T> {
    pub request: CellSplitEffectRequestV1,
    pub owner_id: StableId,
    pub record_id: StableId,
    pub record_digest: Digest32,
    pub value: T,
}

impl<T> CellSplitOwnerCompletionV1<T> {
    fn validate_for(
        &self,
        request: &CellSplitEffectRequestV1,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        if &self.request != request
            || self.owner_id != request.observation_owner_id
            || self.owner_id.as_str().is_empty()
            || self.record_id.as_str().is_empty()
            || self.record_digest.is_zero()
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "effect owner completion",
            ));
        }
        Ok(())
    }

    #[must_use]
    pub fn reference_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning.cell-split.owner-completion.v1".to_vec();
        bytes.extend_from_slice(self.request.content_digest().as_array());
        push_id(&mut bytes, &self.owner_id);
        push_id(&mut bytes, &self.record_id);
        bytes.extend_from_slice(self.record_digest.as_array());
        Digest32::of_bytes(&bytes)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellSplitEffectObservationV1<T> {
    NotObserved,
    Pending,
    Indeterminate,
    Completed(Box<CellSplitOwnerCompletionV1<T>>),
}

/// A typed host observation of the planned parent retirement. Constructing
/// these fields does not perform drain, deletion, final use, or authorization.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitRetirementReceiptV1 {
    pub parent_cell_id: StableId,
    pub predecessor_generation: Generation,
    pub parent_scope_digest: Digest32,
    pub drain_watermark_digest: Digest32,
    pub tombstone_digest: Digest32,
    pub deletion_lineage_digest: Digest32,
    pub rollback_digest: Digest32,
}

impl CellSplitRetirementReceiptV1 {
    fn validate_for(&self, split: &CellSplitV1) -> Result<(), CellSplitAutomationErrorV1> {
        if split.retirement.disposition != codex_hepta_types::CellParentDispositionV1::Retire
            || self.parent_cell_id != split.parent_cell_id
            || self.predecessor_generation != split.predecessor_generation
            || self.parent_scope_digest != split.parent_scope_digest
            || self.drain_watermark_digest != split.retirement.drain_watermark_digest
            || self.tombstone_digest != split.retirement.tombstone_digest
            || self.deletion_lineage_digest != split.retirement.deletion_lineage_digest
            || self.rollback_digest != split.retirement.rollback_digest
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "retirement completion plan",
            ));
        }
        Ok(())
    }
}

/// Read-only observation seam to a registered durable effect owner.
///
/// Implementations must not dispatch from these methods. The external owner
/// persists its attempt identity before contact and retains the full typed
/// result before reporting Completed. Final-use admission, fresh trust/clock
/// checks, provider status, and at-most-once recovery remain that owner's work.
/// This coordinator never turns NotObserved/Pending/Indeterminate or an I/O
/// error into permission to retry, quarantine, rollback, or declare completion.
pub trait CellSplitAutomationExecutorV1 {
    type Error: fmt::Display;

    /// Stable registration identity supplied by the host, not an authority token.
    fn observation_owner_id(&self) -> &StableId;

    fn observe_evaluation(
        &mut self,
        request: &CellSplitEffectRequestV1,
        split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitLongHorizonEvaluationReceiptV1>, Self::Error>;

    fn observe_canary(
        &mut self,
        request: &CellSplitEffectRequestV1,
        split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitCanaryReceiptV1>, Self::Error>;

    fn observe_retirement(
        &mut self,
        request: &CellSplitEffectRequestV1,
        split: &CellSplitV1,
    ) -> Result<CellSplitEffectObservationV1<CellSplitRetirementReceiptV1>, Self::Error>;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellSplitObservationStateV1 {
    NotObserved,
    Pending,
    Indeterminate,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitAutomationOutcomeV1 {
    /// Stored journal state, not independent proof of external completion.
    pub state: CellSplitLifecycleStateV1,
    pub journal_head_digest: Digest32,
    pub proposal_digest: Digest32,
    /// Observation request only; never an executable or authorized effect.
    pub awaiting_owner: Option<(CellSplitEffectRequestV1, CellSplitObservationStateV1)>,
    /// Reference to the separately retained typed retirement completion.
    pub retirement_completion_digest: Option<Digest32>,
}

fn phase_request(
    observation_owner_id: &StableId,
    split: &CellSplitV1,
    proposal: &CellSplitProposalReceiptV1,
    journal: &CellSplitLifecycleJournalV1,
    phase: CellSplitEffectPhaseV1,
) -> Result<CellSplitEffectRequestV1, CellSplitAutomationErrorV1> {
    let expected = match phase {
        CellSplitEffectPhaseV1::Evaluation => CellSplitLifecycleStateV1::EvaluationPending,
        CellSplitEffectPhaseV1::Canary => CellSplitLifecycleStateV1::CanaryRunning,
        CellSplitEffectPhaseV1::Retirement => CellSplitLifecycleStateV1::Retained,
    };
    if observation_owner_id.as_str().is_empty() || journal.current_state != expected {
        return Err(CellSplitAutomationErrorV1::Binding(
            "effect predecessor state",
        ));
    }
    let subject = split
        .evaluation_subject_digest()
        .map_err(|_| CellSplitAutomationErrorV1::Binding("effect split subject"))?;
    let phase_contract_digest = if phase == CellSplitEffectPhaseV1::Evaluation {
        subject
    } else {
        split
            .content_digest()
            .map_err(|_| CellSplitAutomationErrorV1::Binding("evaluated contract"))?
    };
    Ok(CellSplitEffectRequestV1 {
        observation_owner_id: observation_owner_id.clone(),
        split_id: split.split_id.clone(),
        proposal_receipt_digest: proposal.receipt_digest,
        subject_digest: subject,
        phase,
        phase_contract_digest,
        predecessor_sequence: journal.events.len() as u64,
        predecessor_digest: journal.head_digest,
    })
}

fn validate_observation_owner<E: CellSplitAutomationExecutorV1>(
    executor: &E,
    expected: &StableId,
) -> Result<(), CellSplitAutomationErrorV1> {
    if executor.observation_owner_id() != expected {
        return Err(CellSplitAutomationErrorV1::Binding(
            "observation owner changed",
        ));
    }
    Ok(())
}

fn observation_result<T>(
    observation: CellSplitEffectObservationV1<T>,
    request: &CellSplitEffectRequestV1,
) -> Result<
    Result<CellSplitOwnerCompletionV1<T>, CellSplitObservationStateV1>,
    CellSplitAutomationErrorV1,
> {
    match observation {
        CellSplitEffectObservationV1::Completed(completion) => {
            completion.validate_for(request)?;
            Ok(Ok(*completion))
        }
        CellSplitEffectObservationV1::NotObserved => {
            Ok(Err(CellSplitObservationStateV1::NotObserved))
        }
        CellSplitEffectObservationV1::Pending => Ok(Err(CellSplitObservationStateV1::Pending)),
        CellSplitEffectObservationV1::Indeterminate => {
            Ok(Err(CellSplitObservationStateV1::Indeterminate))
        }
    }
}

/// Advances durable orchestration using already observed owner records.
/// No callback here executes an effect. Missing/ambiguous observations are
/// returned explicitly, and the same predecessor yields the same request.
pub fn run_cell_split_automation_v1<Owner, Executor>(
    split: &CellSplitV1,
    proposal: &CellSplitProposalReceiptV1,
    owner: &mut Owner,
    executor: &mut Executor,
) -> Result<CellSplitAutomationOutcomeV1, CellSplitAutomationErrorV1>
where
    Owner: CellSplitAutomationJournalOwnerV1,
    Executor: CellSplitAutomationExecutorV1,
{
    let observation_owner_id = executor.observation_owner_id().clone();
    if observation_owner_id.as_str().is_empty() {
        return Err(CellSplitAutomationErrorV1::Binding(
            "observation owner identity",
        ));
    }
    proposal.verify_digest()?;
    split
        .validate_plan()
        .map_err(|_| CellSplitAutomationErrorV1::Binding("split plan"))?;
    if proposal.split_id != split.split_id
        || proposal.proposer_id != split.proposer_id
        || proposal.subject_digest
            != split
                .evaluation_subject_digest()
                .map_err(|_| CellSplitAutomationErrorV1::Binding("split subject"))?
    {
        return Err(CellSplitAutomationErrorV1::Binding("proposal"));
    }
    let mut journal = owner
        .load(&split.split_id)?
        .unwrap_or(CellSplitLifecycleJournalV1::proposed(split)?);
    validate_complete_cell_split_journal(&journal)?;
    if journal.split_id != split.split_id {
        return Err(CellSplitAutomationErrorV1::Binding("journal split"));
    }
    if journal.current_state == CellSplitLifecycleStateV1::Proposed {
        journal.record_proposal(proposal.proposal_digest)?;
        commit_validated_lifecycle(owner, &journal)?;
    }
    let first = journal
        .events
        .first()
        .ok_or(CellSplitAutomationErrorV1::Binding("proposal event"))?;
    if first.from != CellSplitLifecycleStateV1::Proposed
        || first.to != CellSplitLifecycleStateV1::EvaluationPending
        || first.evidence_digest != proposal.proposal_digest
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "durable proposal binding",
        ));
    }
    if matches!(
        journal.current_state,
        CellSplitLifecycleStateV1::Quarantined | CellSplitLifecycleStateV1::RolledBack
    ) {
        return Ok(outcome(&journal, proposal));
    }

    let mut evaluation = None;
    if journal.current_state == CellSplitLifecycleStateV1::EvaluationPending {
        let request = phase_request(
            &observation_owner_id,
            split,
            proposal,
            &journal,
            CellSplitEffectPhaseV1::Evaluation,
        )?;
        validate_observation_owner(executor, &observation_owner_id)?;
        let observed = executor
            .observe_evaluation(&request, split)
            .map_err(|error| CellSplitAutomationErrorV1::Executor(error.to_string()))?;
        let completion = match observation_result(observed, &request)? {
            Ok(value) => value,
            Err(state) => return Ok(awaiting_outcome(&journal, proposal, request, state)),
        };
        journal.apply_evaluation(split, &completion.value)?;
        commit_validated_lifecycle(owner, &journal)?;
        if journal.current_state != CellSplitLifecycleStateV1::EvaluationAccepted {
            return Ok(outcome(&journal, proposal));
        }
        evaluation = Some(completion.value);
    }
    let evaluation = match evaluation {
        Some(value) => value,
        None => {
            match recover_evaluation(&observation_owner_id, split, proposal, &journal, executor)? {
                Ok(value) => value,
                Err((request, state)) => {
                    return Ok(awaiting_outcome(&journal, proposal, request, state));
                }
            }
        }
    };
    let mut evaluated_split = split.clone();
    evaluation
        .bind_contract(&mut evaluated_split)
        .map_err(|_| CellSplitAutomationErrorV1::Binding("evaluated contract structure"))?;
    evaluation
        .verify_contract(&evaluated_split)
        .map_err(|_| CellSplitAutomationErrorV1::Binding("evaluated contract receipt"))?;

    if journal.current_state == CellSplitLifecycleStateV1::EvaluationAccepted {
        journal.begin_canary(evaluation.binding().evaluation_receipt_digest)?;
        commit_validated_lifecycle(owner, &journal)?;
    }
    let mut observed_canary = None;
    if journal.current_state == CellSplitLifecycleStateV1::CanaryRunning {
        validate_canary_intent(&journal, &evaluated_split)?;
        let request = phase_request(
            &observation_owner_id,
            &evaluated_split,
            proposal,
            &journal,
            CellSplitEffectPhaseV1::Canary,
        )?;
        validate_observation_owner(executor, &observation_owner_id)?;
        let observed = executor
            .observe_canary(&request, &evaluated_split)
            .map_err(|error| CellSplitAutomationErrorV1::Executor(error.to_string()))?;
        let completion = match observation_result(observed, &request)? {
            Ok(value) => value,
            Err(state) => return Ok(awaiting_outcome(&journal, proposal, request, state)),
        };
        validate_canary_structure(&completion.value, &evaluated_split)?;
        journal.finish_canary(&completion.value)?;
        commit_validated_lifecycle(owner, &journal)?;
        if journal.current_state != CellSplitLifecycleStateV1::Retained {
            return Ok(outcome(&journal, proposal));
        }
        observed_canary = Some(completion.value);
    }
    if !matches!(
        journal.current_state,
        CellSplitLifecycleStateV1::Retained | CellSplitLifecycleStateV1::Retired
    ) {
        return Err(CellSplitAutomationErrorV1::Binding(
            "coordinator lifecycle state",
        ));
    }
    if observed_canary.is_none()
        && let Err((request, state)) = recover_canary(
            &observation_owner_id,
            &evaluated_split,
            proposal,
            &journal,
            executor,
        )?
    {
        return Ok(awaiting_outcome(&journal, proposal, request, state));
    }
    if evaluated_split.retirement.disposition != codex_hepta_types::CellParentDispositionV1::Retire
    {
        if journal.current_state == CellSplitLifecycleStateV1::Retired {
            return Err(CellSplitAutomationErrorV1::Binding(
                "unexpected parent retirement",
            ));
        }
        return Ok(outcome(&journal, proposal));
    }

    // Retained is a durable retirement predecessor, not an unconditional return.
    // A recorded Retired state still needs its separate typed owner completion.
    let retirement_predecessor = if journal.current_state == CellSplitLifecycleStateV1::Retired {
        lifecycle_prefix_before(&journal, CellSplitLifecycleStateV1::Retired)?
    } else {
        journal.clone()
    };
    let request = phase_request(
        &observation_owner_id,
        &evaluated_split,
        proposal,
        &retirement_predecessor,
        CellSplitEffectPhaseV1::Retirement,
    )?;
    validate_observation_owner(executor, &observation_owner_id)?;
    let observed = executor
        .observe_retirement(&request, &evaluated_split)
        .map_err(|error| CellSplitAutomationErrorV1::Executor(error.to_string()))?;
    let completion = match observation_result(observed, &request)? {
        Ok(value) => value,
        Err(state) => {
            return Ok(awaiting_outcome(&journal, proposal, request, state));
        }
    };
    completion.value.validate_for(&evaluated_split)?;
    let completion_digest = completion.reference_digest();
    if journal.current_state == CellSplitLifecycleStateV1::Retained {
        journal.retire_with_completion_receipt(&evaluated_split, completion_digest)?;
        commit_validated_lifecycle(owner, &journal)?;
    } else {
        let recorded = journal
            .events
            .last()
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "retired lifecycle event",
            ))?;
        let mut expected = retirement_predecessor;
        expected.retire_with_completion_receipt(&evaluated_split, completion_digest)?;
        let expected_evidence = expected
            .events
            .last()
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "retirement completion evidence",
            ))?
            .evidence_digest;
        // Legacy tombstone-only entries are readable only alongside the
        // independently recovered typed completion; the hash alone is never enough.
        if recorded.evidence_digest != expected_evidence
            && recorded.evidence_digest != evaluated_split.retirement.tombstone_digest
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "retirement completion differs",
            ));
        }
    }
    let mut result = outcome(&journal, proposal);
    result.retirement_completion_digest = Some(completion_digest);
    Ok(result)
}

fn commit_validated_lifecycle<O: CellSplitAutomationJournalOwnerV1>(
    owner: &mut O,
    journal: &CellSplitLifecycleJournalV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    validate_complete_cell_split_journal(journal)?;
    owner.commit(journal)
}

fn lifecycle_prefix_before(
    journal: &CellSplitLifecycleJournalV1,
    target: CellSplitLifecycleStateV1,
) -> Result<CellSplitLifecycleJournalV1, CellSplitAutomationErrorV1> {
    let index = journal
        .events
        .iter()
        .rposition(|event| event.to == target)
        .ok_or(CellSplitAutomationErrorV1::Binding(
            "recorded lifecycle predecessor",
        ))?;
    Ok(CellSplitLifecycleJournalV1::replay(
        journal.split_id.clone(),
        journal.events[..index].to_vec(),
    )?)
}

type RecoveredObservationV1<T> = Result<T, (CellSplitEffectRequestV1, CellSplitObservationStateV1)>;

fn recover_evaluation<E: CellSplitAutomationExecutorV1>(
    observation_owner_id: &StableId,
    split: &CellSplitV1,
    proposal: &CellSplitProposalReceiptV1,
    journal: &CellSplitLifecycleJournalV1,
    executor: &mut E,
) -> Result<
    RecoveredObservationV1<CellSplitLongHorizonEvaluationReceiptV1>,
    CellSplitAutomationErrorV1,
> {
    let mut prefix =
        lifecycle_prefix_before(journal, CellSplitLifecycleStateV1::EvaluationAccepted)?;
    let index = prefix.events.len();
    let request = phase_request(
        observation_owner_id,
        split,
        proposal,
        &prefix,
        CellSplitEffectPhaseV1::Evaluation,
    )?;
    validate_observation_owner(executor, observation_owner_id)?;
    let observed = executor
        .observe_evaluation(&request, split)
        .map_err(|error| CellSplitAutomationErrorV1::Executor(error.to_string()))?;
    let completion = match observation_result(observed, &request)? {
        Ok(value) => value,
        Err(state) => return Ok(Err((request, state))),
    };
    prefix.apply_evaluation(split, &completion.value)?;
    if prefix.current_state != CellSplitLifecycleStateV1::EvaluationAccepted
        || prefix.events.last() != journal.events.get(index)
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "recorded evaluation completion differs",
        ));
    }
    Ok(Ok(completion.value))
}

fn validate_canary_structure(
    receipt: &CellSplitCanaryReceiptV1,
    split: &CellSplitV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    receipt.verify_digest()?;
    if receipt.split_id != split.split_id
        || receipt.candidate_generation != split.successor_generation
        || receipt.dispatch_receipt_digest.is_zero()
        || receipt.old_route_fence_digest.is_zero()
        || receipt.child_route_digest.is_zero()
        || receipt.failed_requests > receipt.observed_requests
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "canary structure and generation",
        ));
    }
    Ok(())
}

fn validate_canary_intent(
    journal: &CellSplitLifecycleJournalV1,
    split: &CellSplitV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    let event = journal
        .events
        .last()
        .ok_or(CellSplitAutomationErrorV1::Binding("canary intent event"))?;
    if event.from != CellSplitLifecycleStateV1::EvaluationAccepted
        || event.to != CellSplitLifecycleStateV1::CanaryRunning
        || event.evidence_digest != split.evaluation.evaluation_receipt_digest
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "canary evaluated predecessor",
        ));
    }
    Ok(())
}

fn recover_canary<E: CellSplitAutomationExecutorV1>(
    observation_owner_id: &StableId,
    split: &CellSplitV1,
    proposal: &CellSplitProposalReceiptV1,
    journal: &CellSplitLifecycleJournalV1,
    executor: &mut E,
) -> Result<RecoveredObservationV1<()>, CellSplitAutomationErrorV1> {
    let mut prefix = lifecycle_prefix_before(journal, CellSplitLifecycleStateV1::Retained)?;
    validate_canary_intent(&prefix, split)?;
    let index = prefix.events.len();
    let request = phase_request(
        observation_owner_id,
        split,
        proposal,
        &prefix,
        CellSplitEffectPhaseV1::Canary,
    )?;
    validate_observation_owner(executor, observation_owner_id)?;
    let observed = executor
        .observe_canary(&request, split)
        .map_err(|error| CellSplitAutomationErrorV1::Executor(error.to_string()))?;
    let completion = match observation_result(observed, &request)? {
        Ok(value) => value,
        Err(state) => return Ok(Err((request, state))),
    };
    validate_canary_structure(&completion.value, split)?;
    prefix.finish_canary(&completion.value)?;
    if prefix.current_state != CellSplitLifecycleStateV1::Retained
        || prefix.events.last() != journal.events.get(index)
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "recorded canary completion differs",
        ));
    }
    Ok(Ok(()))
}

fn outcome(
    journal: &CellSplitLifecycleJournalV1,
    proposal: &CellSplitProposalReceiptV1,
) -> CellSplitAutomationOutcomeV1 {
    CellSplitAutomationOutcomeV1 {
        state: journal.current_state,
        journal_head_digest: journal.head_digest,
        proposal_digest: proposal.proposal_digest,
        awaiting_owner: None,
        retirement_completion_digest: None,
    }
}

fn awaiting_outcome(
    journal: &CellSplitLifecycleJournalV1,
    proposal: &CellSplitProposalReceiptV1,
    request: CellSplitEffectRequestV1,
    state: CellSplitObservationStateV1,
) -> CellSplitAutomationOutcomeV1 {
    let mut result = outcome(journal, proposal);
    result.awaiting_owner = Some((request, state));
    result
}

fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    let value = id.as_str().as_bytes();
    bytes.extend_from_slice(&(value.len() as u32).to_be_bytes());
    bytes.extend_from_slice(value);
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellSplitAutomationErrorV1 {
    InvalidProposalSignal,
    Binding(&'static str),
    Lifecycle(CellSplitLifecycleErrorV1),
    Store(String),
    Executor(String),
    TaskFlow(String),
    Digest,
}

impl fmt::Display for CellSplitAutomationErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for CellSplitAutomationErrorV1 {}

impl From<CellSplitLifecycleErrorV1> for CellSplitAutomationErrorV1 {
    fn from(value: CellSplitLifecycleErrorV1) -> Self {
        Self::Lifecycle(value)
    }
}

#[cfg(test)]
#[path = "cell_split_role_ledger_positive_tests.rs"]
mod role_ledger_positive_tests;

#[cfg(test)]
mod tests {
    use super::*;
    use crate::CellSplitEvaluationDispositionV1;
    use codex_hepta_contracts::AgentId;
    use codex_hepta_fleet::AgentManifest;
    use codex_hepta_fleet::FleetRegistry;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_fleet::WorkspaceBinding;
    use codex_hepta_paths::HeptaFleetRoot;
    use codex_hepta_types::CellBundleBindingV1;
    use codex_hepta_types::CellBundleInheritanceV1;
    use codex_hepta_types::CellBundleModeV1;
    use codex_hepta_types::CellCachePolicyV1;
    use codex_hepta_types::CellChildPortBindingV1;
    use codex_hepta_types::CellChildV1;
    use codex_hepta_types::CellParentDispositionV1;
    use codex_hepta_types::CellParentRetirementPlanV1;
    use codex_hepta_types::CellPortCompatibilityV1;
    use codex_hepta_types::CellResourceDeltaV1;
    use codex_hepta_types::CellRouteModeV1;
    use codex_hepta_types::CellSplitEvaluationBindingV1;
    use codex_hepta_types::CellStateSplitPlanV1;
    use codex_hepta_types::CellStateTransformKindV1;
    use codex_hepta_types::CellStateTransformV1;
    use codex_hepta_types::Generation;

    fn id(value: &str) -> StableId {
        StableId::new(value).expect("test id")
    }

    fn digest(seed: u8) -> Digest32 {
        Digest32::from_array([seed; 32])
    }

    fn transform(seed: u8, kind: CellStateTransformKindV1) -> CellStateTransformV1 {
        CellStateTransformV1 {
            kind,
            source_schema_digest: digest(seed),
            target_schema_digest: digest(seed + 1),
            mapping_digest: match kind {
                CellStateTransformKindV1::Partition | CellStateTransformKindV1::Custom => {
                    digest(seed + 2)
                }
                CellStateTransformKindV1::Copy | CellStateTransformKindV1::Reset => Digest32::ZERO,
            },
        }
    }

    fn split() -> CellSplitV1 {
        let children = vec![
            CellChildV1 {
                child_cell_id: id("cell.a"),
                child_generation: Generation::new(8).expect("generation"),
                child_scope_digest: digest(10),
                lineage_digest: digest(17),
                child_definition_digest: digest(11),
                child_bundle_digest: digest(12),
                dataset_partition_digest: digest(13),
                task_objective_digest: digest(14),
                route_predicate_digest: digest(15),
                fallback_route_digest: digest(16),
                route_mode: CellRouteModeV1::Exclusive,
            },
            CellChildV1 {
                child_cell_id: id("cell.b"),
                child_generation: Generation::new(8).expect("generation"),
                child_scope_digest: digest(20),
                lineage_digest: digest(27),
                child_definition_digest: digest(21),
                child_bundle_digest: digest(22),
                dataset_partition_digest: digest(23),
                task_objective_digest: digest(24),
                route_predicate_digest: digest(25),
                fallback_route_digest: digest(26),
                route_mode: CellRouteModeV1::Exclusive,
            },
        ];
        let bundles = children
            .iter()
            .enumerate()
            .map(|(index, child)| CellBundleBindingV1 {
                child_cell_id: child.child_cell_id.clone(),
                base_digest: digest(30),
                organ_adapter_digest: digest(40),
                cell_adapter_digest: digest(50 + index as u8),
                head_digest: digest(60 + index as u8),
                compatibility_digest: digest(70 + index as u8),
            })
            .collect();
        let ports = children
            .iter()
            .enumerate()
            .map(|(index, child)| CellChildPortBindingV1 {
                child_cell_id: child.child_cell_id.clone(),
                input_port_digest: digest(80 + index as u8),
                output_port_digest: digest(90 + index as u8),
                termination_port_digest: digest(100 + index as u8),
                compatibility_digest: digest(110 + index as u8),
            })
            .collect();
        CellSplitV1 {
            split_id: id("split.automation"),
            proposer_id: id("proposer"),
            evaluator_id: id("evaluator"),
            parent_cell_id: id("cell.parent"),
            organ_id: id("organ.retrieval"),
            parent_scope_digest: digest(1),
            predecessor_generation: Generation::new(7).expect("generation"),
            successor_generation: Generation::new(8).expect("generation"),
            parent_definition_digest: digest(2),
            parent_bundle_digest: digest(3),
            children,
            inheritance: CellBundleInheritanceV1 {
                base_mode: CellBundleModeV1::SharedImmutable,
                organ_adapter_mode: CellBundleModeV1::SharedImmutable,
                cell_adapter_mode: CellBundleModeV1::CloneMutable,
                head_mode: CellBundleModeV1::CloneMutable,
                compatibility_digest: digest(4),
                children: bundles,
            },
            state: CellStateSplitPlanV1 {
                recurrent: transform(120, CellStateTransformKindV1::Partition),
                eligibility: transform(123, CellStateTransformKindV1::Partition),
                optimizer: transform(126, CellStateTransformKindV1::Reset),
                cache_policy: CellCachePolicyV1::Revalidate,
                in_flight_policy: codex_hepta_types::CellInFlightPolicyV1::Drain,
                state_evidence_digest: digest(129),
            },
            ports: CellPortCompatibilityV1 {
                parent_input_port_digest: digest(130),
                parent_output_port_digest: digest(131),
                circuit_route_digest: digest(132),
                abi_digest: digest(133),
                children: ports,
            },
            resources: CellResourceDeltaV1 {
                inference_latency_micros: 100,
                training_steps: 200,
                communication_bytes: 300,
                migration_bytes: 400,
                evaluation_steps: 500,
                resident_bytes: 600,
                checkpoint_bytes: 700,
            },
            retirement: CellParentRetirementPlanV1 {
                disposition: CellParentDispositionV1::Retire,
                drain_watermark_digest: digest(134),
                tombstone_digest: digest(135),
                deletion_lineage_digest: digest(136),
                rollback_digest: digest(137),
            },
            evaluation: CellSplitEvaluationBindingV1 {
                no_change_baseline_id: id("baseline.no-change"),
                evaluation_id: id("evaluation.automation"),
                evaluator_id: id("evaluator"),
                evaluation_receipt_digest: digest(138),
                retention_receipt_digest: digest(139),
                negative_transfer_receipt_digest: digest(140),
                cost_receipt_digest: digest(141),
            },
            rollback_predecessor_digest: digest(142),
            evidence_digest: digest(143),
        }
    }

    struct Executor {
        observation_owner_id: StableId,
        evaluate_disposition: CellSplitEvaluationDispositionV1,
        canary_failures: u64,
        retired: bool,
    }

    impl Default for Executor {
        fn default() -> Self {
            Self {
                observation_owner_id: id("fixture.owner"),
                evaluate_disposition: CellSplitEvaluationDispositionV1::InsufficientEvidence,
                canary_failures: 0,
                retired: false,
            }
        }
    }

    fn completion_fixture<T>(
        request: &CellSplitEffectRequestV1,
        value: T,
    ) -> CellSplitOwnerCompletionV1<T> {
        CellSplitOwnerCompletionV1 {
            request: request.clone(),
            owner_id: request.observation_owner_id.clone(),
            record_id: id(&format!("fixture.record.{}", request.content_digest())),
            record_digest: request.content_digest(),
            value,
        }
    }

    fn completed_fixture<T>(
        request: &CellSplitEffectRequestV1,
        value: T,
    ) -> CellSplitEffectObservationV1<T> {
        CellSplitEffectObservationV1::Completed(Box::new(completion_fixture(request, value)))
    }

    impl CellSplitAutomationExecutorV1 for Executor {
        type Error = &'static str;

        fn observation_owner_id(&self) -> &StableId {
            &self.observation_owner_id
        }

        fn observe_evaluation(
            &mut self,
            request: &CellSplitEffectRequestV1,
            split: &CellSplitV1,
        ) -> Result<
            CellSplitEffectObservationV1<CellSplitLongHorizonEvaluationReceiptV1>,
            Self::Error,
        > {
            Ok(completed_fixture(
                request,
                crate::cell_split_evaluation::test_receipt_for_lifecycle(
                    split,
                    self.evaluate_disposition,
                ),
            ))
        }

        fn observe_canary(
            &mut self,
            request: &CellSplitEffectRequestV1,
            split: &CellSplitV1,
        ) -> Result<CellSplitEffectObservationV1<CellSplitCanaryReceiptV1>, Self::Error> {
            let receipt = CellSplitCanaryReceiptV1::new(crate::CellSplitCanaryReceiptInputsV1 {
                split_id: split.split_id.clone(),
                candidate_generation: split.successor_generation,
                dispatch_receipt_digest: digest(/* seed */ 31),
                old_route_fence_digest: digest(/* seed */ 32),
                child_route_digest: digest(/* seed */ 33),
                observed_requests: 10,
                failed_requests: self.canary_failures,
                rollback_verified: true,
            })
            .expect("canary");
            Ok(completed_fixture(request, receipt))
        }

        fn observe_retirement(
            &mut self,
            request: &CellSplitEffectRequestV1,
            split: &CellSplitV1,
        ) -> Result<CellSplitEffectObservationV1<CellSplitRetirementReceiptV1>, Self::Error>
        {
            // Fixture observation only; no drain, deletion, model, or provider call.
            self.retired = true;
            Ok(completed_fixture(
                request,
                CellSplitRetirementReceiptV1 {
                    parent_cell_id: split.parent_cell_id.clone(),
                    predecessor_generation: split.predecessor_generation,
                    parent_scope_digest: split.parent_scope_digest,
                    drain_watermark_digest: split.retirement.drain_watermark_digest,
                    tombstone_digest: split.retirement.tombstone_digest,
                    deletion_lineage_digest: split.retirement.deletion_lineage_digest,
                    rollback_digest: split.retirement.rollback_digest,
                },
            ))
        }
    }

    fn proposal(split: &CellSplitV1) -> CellSplitProposalReceiptV1 {
        let signal = CellSplitProposalSignalV1::new(crate::CellSplitProposalSignalInputsV1 {
            parent_cell_id: split.parent_cell_id.clone(),
            parent_generation: split.predecessor_generation,
            parent_bundle_digest: split.parent_bundle_digest,
            trigger: CellSplitProposalTriggerV1::TaskCoverageOpportunity,
            trigger_evidence_digest: digest(41),
            policy_digest: digest(42),
            observation_sequence: 1,
            observed_at_micros: 10,
        })
        .expect("signal");
        CellSplitProposalSourceV1
            .emit(split, &signal)
            .expect("proposal")
    }

    struct TaskFlowFixture {
        _temp: tempfile::TempDir,
        layout: codex_hepta_paths::HeptaAgentLayout,
    }

    impl TaskFlowFixture {
        fn new() -> Self {
            let temp = tempfile::tempdir().expect("temp root");
            let root = temp.path().canonicalize().expect("canonical temp root");
            let fleet_root = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
            let registry = FleetRegistry::initialize(fleet_root.clone()).expect("fleet registry");
            let workspace = root.join("workspace");
            std::fs::create_dir(&workspace).expect("workspace");
            let workspace = workspace.canonicalize().expect("canonical workspace");
            let agent_id =
                AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent id");
            let manifest = AgentManifest::new(
                agent_id,
                WorkspaceBinding::new(workspace, &fleet_root).expect("binding"),
                ResourceBudget::local_default(),
            )
            .expect("manifest");
            Self {
                _temp: temp,
                layout: registry.register(manifest).expect("register").layout,
            }
        }
    }

    fn taskflow_fence(generation: u64) -> TaskFlowFence {
        TaskFlowFence::new(
            AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent id"),
            "cell-split-owner",
            1,
            generation,
            format!("cell-split-fence-{generation}"),
        )
        .expect("fence")
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn taskflow_owner_reopens_idempotently_and_rejects_stale_generation() {
        let fixture = TaskFlowFixture::new();
        let store = AutomationStore::open(&fixture.layout).await.expect("store");
        let split = split();
        let mut journal = CellSplitLifecycleJournalV1::proposed(&split).expect("journal");
        journal
            .record_proposal(digest(150))
            .expect("proposal event");

        let owner = CellSplitTaskFlowJournalOwnerV1::new(store.clone(), taskflow_fence(1), 1)
            .expect("owner");
        owner.commit_async(&journal, 10).await.expect("commit");
        assert_eq!(
            owner.load_async(&split.split_id).await.expect("load"),
            Some(journal.clone())
        );
        owner
            .commit_async(&journal, 10)
            .await
            .expect("idempotent replay");

        let stale =
            CellSplitTaskFlowJournalOwnerV1::new(store, taskflow_fence(1), 1).expect("stale owner");
        let mut next = journal.clone();
        next.quarantine(digest(151)).expect("next event");
        assert!(matches!(
            stale.commit_async(&next, 20).await,
            Err(CellSplitAutomationErrorV1::TaskFlow(_))
        ));
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn taskflow_owner_replays_complete_retire_chain_in_one_fenced_commit() {
        let fixture = TaskFlowFixture::new();
        let store = AutomationStore::open(&fixture.layout).await.expect("store");
        let split = split();
        let owner = CellSplitTaskFlowJournalOwnerV1::new(store.clone(), taskflow_fence(1), 1)
            .expect("owner");
        let mut journal = CellSplitLifecycleJournalV1::proposed(&split).expect("journal");
        journal.record_proposal(digest(150)).expect("proposal");
        let evaluation = crate::cell_split_evaluation::test_receipt_for_lifecycle(
            &split,
            CellSplitEvaluationDispositionV1::EligibleForCanary,
        );
        journal
            .apply_evaluation(&split, &evaluation)
            .expect("evaluation");
        journal
            .begin_canary(evaluation.binding().evaluation_receipt_digest)
            .expect("canary start");
        let canary = CellSplitCanaryReceiptV1::new(crate::CellSplitCanaryReceiptInputsV1 {
            split_id: split.split_id.clone(),
            candidate_generation: split.successor_generation,
            dispatch_receipt_digest: digest(151),
            old_route_fence_digest: digest(152),
            child_route_digest: digest(153),
            observed_requests: 10,
            failed_requests: 0,
            rollback_verified: true,
        })
        .expect("canary receipt");
        journal.finish_canary(&canary).expect("canary finish");
        journal.retire(&split).expect("retire");

        // A single commit must advance each predecessor state in order. This
        // is the crash boundary used by a producer that batches its journal
        // before the first TaskFlow command is acknowledged.
        owner
            .commit_async(&journal, 10)
            .await
            .expect("commit chain");
        assert_eq!(
            owner.load_async(&split.split_id).await.expect("load"),
            Some(journal.clone())
        );

        // A fresh owner can replay the terminal state without re-entering any
        // provider callback. A higher generation models lease takeover after
        // process restart; the external host still has to supply the lease.
        let reopened = CellSplitTaskFlowJournalOwnerV1::new(store, taskflow_fence(2), 1)
            .expect("reopened owner");
        assert_eq!(
            reopened.load_async(&split.split_id).await.expect("replay"),
            Some(journal)
        );
    }

    #[test]
    fn proposal_source_is_deterministic_and_binds_parent_observation() {
        let split = split();
        let first = proposal(&split);
        let second = proposal(&split);
        assert_eq!(first, second);

        let bad_signal = CellSplitProposalSignalV1::new(crate::CellSplitProposalSignalInputsV1 {
            parent_cell_id: id("other-parent"),
            parent_generation: split.predecessor_generation,
            parent_bundle_digest: split.parent_bundle_digest,
            trigger: CellSplitProposalTriggerV1::ResourcePressure,
            trigger_evidence_digest: digest(41),
            policy_digest: digest(42),
            observation_sequence: 1,
            observed_at_micros: 10,
        })
        .expect("signal");
        assert_eq!(
            CellSplitProposalSourceV1.emit(&split, &bad_signal),
            Err(CellSplitAutomationErrorV1::Binding("parent observation"))
        );
    }

    #[test]
    fn automation_runs_proposal_evaluation_canary_retain_and_retire() {
        let split = split();
        let receipt = proposal(&split);
        let mut owner = CellSplitInMemoryJournalOwnerV1::default();
        let mut executor = Executor {
            evaluate_disposition: CellSplitEvaluationDispositionV1::EligibleForCanary,
            ..Executor::default()
        };
        let outcome = run_cell_split_automation_v1(&split, &receipt, &mut owner, &mut executor)
            .expect("automation");
        assert_eq!(outcome.state, CellSplitLifecycleStateV1::Retired);
        assert!(executor.retired);
        let journal = owner.load(&split.split_id).expect("load").expect("journal");
        assert_eq!(journal.events.len(), 5);
        assert_eq!(journal.current_state, CellSplitLifecycleStateV1::Retired);

        let replayed = run_cell_split_automation_v1(&split, &receipt, &mut owner, &mut executor)
            .expect("terminal replay");
        assert_eq!(replayed.state, CellSplitLifecycleStateV1::Retired);
    }

    #[test]
    fn automation_quarantines_failed_canary_and_never_retires() {
        let split = split();
        let receipt = proposal(&split);
        let mut owner = CellSplitInMemoryJournalOwnerV1::default();
        let mut executor = Executor {
            evaluate_disposition: CellSplitEvaluationDispositionV1::EligibleForCanary,
            canary_failures: 10,
            ..Executor::default()
        };
        let outcome = run_cell_split_automation_v1(&split, &receipt, &mut owner, &mut executor)
            .expect("automation");
        assert_eq!(outcome.state, CellSplitLifecycleStateV1::Quarantined);
        assert!(!executor.retired);
    }

    #[test]
    fn learning_ledger_replays_complete_retire_chain_after_restart() {
        let directory = tempfile::tempdir().expect("temporary directory");
        let ledger_path = directory.path().join("ledger");
        let witness_path = directory.path().join("witness");
        let split = split();
        let binding = digest(170);
        let mut owner = CellSplitLearningLedgerJournalOwnerV1::create(
            std::fs::File::create(&ledger_path).expect("ledger"),
            std::fs::File::create(&witness_path).expect("witness"),
            binding,
            32,
        )
        .expect("owner");
        let proposal = proposal(&split);
        let mut executor = Executor {
            evaluate_disposition: CellSplitEvaluationDispositionV1::EligibleForCanary,
            ..Executor::default()
        };
        let outcome = run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut executor)
            .expect("durable automation");
        assert_eq!(outcome.state, CellSplitLifecycleStateV1::Retired);
        let committed = owner.load(&split.split_id).expect("load").expect("journal");
        assert_eq!(committed.events.len(), 5);
        drop(owner);

        let reopened = CellSplitLearningLedgerJournalOwnerV1::recover(
            std::fs::OpenOptions::new()
                .read(true)
                .write(true)
                .open(&ledger_path)
                .expect("reopen ledger"),
            std::fs::OpenOptions::new()
                .read(true)
                .write(true)
                .open(&witness_path)
                .expect("reopen witness"),
            binding,
            32,
        )
        .expect("reopen owner");
        assert_eq!(
            reopened.load(&split.split_id).expect("replay"),
            Some(committed)
        );
    }

    #[test]
    fn learning_ledger_replays_retained_to_rollback_chain() {
        let directory = tempfile::tempdir().expect("temporary directory");
        let ledger_path = directory.path().join("ledger");
        let witness_path = directory.path().join("witness");
        let split = split();
        let binding = digest(171);
        let mut owner = CellSplitLearningLedgerJournalOwnerV1::create(
            std::fs::File::create(&ledger_path).expect("ledger"),
            std::fs::File::create(&witness_path).expect("witness"),
            binding,
            32,
        )
        .expect("owner");
        let proposal = proposal(&split);
        let mut journal = CellSplitLifecycleJournalV1::proposed(&split).expect("journal");
        journal
            .record_proposal(proposal.proposal_digest)
            .expect("proposal");
        let evaluation = crate::cell_split_evaluation::test_receipt_for_lifecycle(
            &split,
            CellSplitEvaluationDispositionV1::EligibleForCanary,
        );
        journal
            .apply_evaluation(&split, &evaluation)
            .expect("evaluation");
        journal
            .begin_canary(evaluation.binding().evaluation_receipt_digest)
            .expect("canary start");
        let canary = CellSplitCanaryReceiptV1::new(crate::CellSplitCanaryReceiptInputsV1 {
            split_id: split.split_id.clone(),
            candidate_generation: split.successor_generation,
            dispatch_receipt_digest: digest(172),
            old_route_fence_digest: digest(173),
            child_route_digest: digest(174),
            observed_requests: 10,
            failed_requests: 0,
            rollback_verified: true,
        })
        .expect("canary");
        journal.finish_canary(&canary).expect("retained");
        journal.rollback(&split, digest(175)).expect("rollback");
        owner.commit(&journal).expect("durable rollback");
        drop(owner);

        let reopened = CellSplitLearningLedgerJournalOwnerV1::recover(
            std::fs::OpenOptions::new()
                .read(true)
                .write(true)
                .open(&ledger_path)
                .expect("reopen ledger"),
            std::fs::OpenOptions::new()
                .read(true)
                .write(true)
                .open(&witness_path)
                .expect("reopen witness"),
            binding,
            32,
        )
        .expect("reopen owner");
        let replayed = reopened
            .load(&split.split_id)
            .expect("replay")
            .expect("journal");
        assert_eq!(
            replayed.current_state,
            CellSplitLifecycleStateV1::RolledBack
        );
        assert_eq!(replayed.events.len(), 5);
    }

    // These fixtures observe pre-existing records only. They do not establish
    // signed product evaluation, provider completion, or a production owner.
    struct RecordedCompletionFixture {
        evaluation: CellSplitOwnerCompletionV1<CellSplitLongHorizonEvaluationReceiptV1>,
        canary: CellSplitOwnerCompletionV1<CellSplitCanaryReceiptV1>,
        retirement: CellSplitOwnerCompletionV1<CellSplitRetirementReceiptV1>,
        observations: [usize; 3],
    }

    impl CellSplitAutomationExecutorV1 for RecordedCompletionFixture {
        type Error = &'static str;

        fn observation_owner_id(&self) -> &StableId {
            &self.evaluation.owner_id
        }

        fn observe_evaluation(
            &mut self,
            request: &CellSplitEffectRequestV1,
            _split: &CellSplitV1,
        ) -> Result<
            CellSplitEffectObservationV1<CellSplitLongHorizonEvaluationReceiptV1>,
            Self::Error,
        > {
            assert_eq!(request, &self.evaluation.request);
            self.observations[0] += 1;
            Ok(CellSplitEffectObservationV1::Completed(Box::new(
                self.evaluation.clone(),
            )))
        }

        fn observe_canary(
            &mut self,
            request: &CellSplitEffectRequestV1,
            _split: &CellSplitV1,
        ) -> Result<CellSplitEffectObservationV1<CellSplitCanaryReceiptV1>, Self::Error> {
            assert_eq!(request, &self.canary.request);
            self.observations[1] += 1;
            Ok(CellSplitEffectObservationV1::Completed(Box::new(
                self.canary.clone(),
            )))
        }

        fn observe_retirement(
            &mut self,
            request: &CellSplitEffectRequestV1,
            _split: &CellSplitV1,
        ) -> Result<CellSplitEffectObservationV1<CellSplitRetirementReceiptV1>, Self::Error>
        {
            assert_eq!(request, &self.retirement.request);
            self.observations[2] += 1;
            Ok(CellSplitEffectObservationV1::Completed(Box::new(
                self.retirement.clone(),
            )))
        }
    }

    fn retained_observation_fixture(
        split: &CellSplitV1,
        proposal: &CellSplitProposalReceiptV1,
    ) -> (CellSplitLifecycleJournalV1, RecordedCompletionFixture) {
        let observation_owner_id = id("fixture.owner");
        let mut journal = CellSplitLifecycleJournalV1::proposed(split).expect("journal");
        journal
            .record_proposal(proposal.proposal_digest)
            .expect("proposal");
        let evaluation_request = phase_request(
            &observation_owner_id,
            split,
            proposal,
            &journal,
            CellSplitEffectPhaseV1::Evaluation,
        )
        .expect("evaluation request");
        let evaluation = crate::cell_split_evaluation::test_receipt_for_lifecycle(
            split,
            CellSplitEvaluationDispositionV1::EligibleForCanary,
        );
        journal
            .apply_evaluation(split, &evaluation)
            .expect("evaluation");
        let mut evaluated_split = split.clone();
        evaluation
            .bind_contract(&mut evaluated_split)
            .expect("fixture binding");
        journal
            .begin_canary(evaluation.binding().evaluation_receipt_digest)
            .expect("canary intent");
        let canary_request = phase_request(
            &observation_owner_id,
            &evaluated_split,
            proposal,
            &journal,
            CellSplitEffectPhaseV1::Canary,
        )
        .expect("canary request");
        let canary = CellSplitCanaryReceiptV1::new(crate::CellSplitCanaryReceiptInputsV1 {
            split_id: split.split_id.clone(),
            candidate_generation: split.successor_generation,
            dispatch_receipt_digest: digest(/* seed */ 181),
            old_route_fence_digest: digest(/* seed */ 182),
            child_route_digest: digest(/* seed */ 183),
            observed_requests: 10,
            failed_requests: 0,
            rollback_verified: true,
        })
        .expect("normal canary record");
        journal.finish_canary(&canary).expect("retained");
        let retirement_request = phase_request(
            &observation_owner_id,
            &evaluated_split,
            proposal,
            &journal,
            CellSplitEffectPhaseV1::Retirement,
        )
        .expect("retirement request");
        let retirement = CellSplitRetirementReceiptV1 {
            parent_cell_id: split.parent_cell_id.clone(),
            predecessor_generation: split.predecessor_generation,
            parent_scope_digest: split.parent_scope_digest,
            drain_watermark_digest: split.retirement.drain_watermark_digest,
            tombstone_digest: split.retirement.tombstone_digest,
            deletion_lineage_digest: split.retirement.deletion_lineage_digest,
            rollback_digest: split.retirement.rollback_digest,
        };
        (
            journal,
            RecordedCompletionFixture {
                evaluation: completion_fixture(&evaluation_request, evaluation),
                canary: completion_fixture(&canary_request, canary),
                retirement: completion_fixture(&retirement_request, retirement),
                observations: [0; 3],
            },
        )
    }

    #[test]
    fn retained_observations_resume_retirement_and_reopen_idempotently() {
        let split = split();
        let proposal = proposal(&split);
        let (retained, mut observations) = retained_observation_fixture(&split, &proposal);
        let original_prefix = retained.events.clone();
        let expected_completion = observations.retirement.reference_digest();
        let mut owner = CellSplitInMemoryJournalOwnerV1::default();
        owner
            .commit(&retained)
            .expect("already durable retained phase");

        let completed =
            run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations)
                .expect("observe and complete retirement");
        assert_eq!(completed.state, CellSplitLifecycleStateV1::Retired);
        assert_eq!(completed.awaiting_owner, None);
        assert_eq!(
            completed.retirement_completion_digest,
            Some(expected_completion)
        );
        let durable = owner.load(&split.split_id).expect("load").expect("journal");
        assert_eq!(&durable.events[..original_prefix.len()], &original_prefix);
        assert_eq!(durable.events.len(), original_prefix.len() + 1);

        let reopened =
            run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations)
                .expect("recover the same typed records");
        assert_eq!(reopened, completed);
        assert_eq!(owner.load(&split.split_id).expect("reopen"), Some(durable));
        assert_eq!(observations.observations, [2; 3]);
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn recorded_terminal_resume_is_completed_under_the_existing_fence() {
        let fixture = TaskFlowFixture::new();
        let store = AutomationStore::open(&fixture.layout).await.expect("store");
        let split = split();
        let proposal = proposal(&split);
        let (mut journal, observations) = retained_observation_fixture(&split, &proposal);
        let owner = CellSplitTaskFlowJournalOwnerV1::new(
            store.clone(),
            taskflow_fence(/* generation */ 1),
            CellSplitTaskFlowJournalOwnerV1::DEFAULT_LEASE_DURATION_MS,
        )
        .expect("owner");
        owner
            .commit_async(&journal, /* now_ms */ 10)
            .await
            .expect("retained phase");
        journal
            .retire_with_completion_receipt(&split, observations.retirement.reference_digest())
            .expect("retirement record");
        let event = journal.events.last().expect("retirement event");
        let token = encode_lifecycle_event(event, None).expect("bounded token");
        let current = owner
            .snapshot(&split.split_id)
            .await
            .expect("snapshot")
            .expect("run");
        let wait_id = format!("{}:event:{}:wait", current.run.run_id, event.sequence);
        let waiting = owner
            .apply_bound_command(
                current,
                wait_id,
                TaskFlowTransition::Wait {
                    token,
                    resume_node: Some(lifecycle_node(event.to).to_string()),
                },
                /* now_ms */ 10,
                /* role_ledger */ None,
            )
            .await
            .expect("ordinary wait");
        let resumed = owner
            .ensure_run_ready(waiting, /* now_ms */ 10, /* role_ledger */ None)
            .await
            .expect("ordinary resume");
        assert_eq!(resumed.run.state, TaskFlowRunState::Running);
        assert_eq!(resumed.journal, journal);

        owner
            .commit_async(&journal, /* now_ms */ 10)
            .await
            .expect("complete recorded intent");
        let terminal = owner
            .snapshot(&split.split_id)
            .await
            .expect("snapshot")
            .expect("run");
        assert_eq!(terminal.run.state, TaskFlowRunState::Succeeded);
        assert_eq!(terminal.journal, journal);
        let event_count = terminal.event_count;
        owner
            .commit_async(&journal, /* now_ms */ 10)
            .await
            .expect("terminal replay");
        let reopened = owner
            .snapshot(&split.split_id)
            .await
            .expect("snapshot")
            .expect("run");
        assert_eq!(reopened.event_count, event_count);
        assert_eq!(reopened.run, terminal.run);
    }

    #[derive(Clone, Copy)]
    enum OriginalOwnerObservation {
        Recorded,
        NotObserved,
        Failure(&'static str),
        Forbidden,
    }

    struct OriginalRecoveryFixture {
        recorded: RecordedCompletionFixture,
        canary: OriginalOwnerObservation,
        retirement: OriginalOwnerObservation,
    }

    impl CellSplitAutomationExecutorV1 for OriginalRecoveryFixture {
        type Error = &'static str;

        fn observation_owner_id(&self) -> &StableId {
            self.recorded.observation_owner_id()
        }

        fn observe_evaluation(
            &mut self,
            request: &CellSplitEffectRequestV1,
            split: &CellSplitV1,
        ) -> Result<
            CellSplitEffectObservationV1<CellSplitLongHorizonEvaluationReceiptV1>,
            Self::Error,
        > {
            self.recorded.observe_evaluation(request, split)
        }

        fn observe_canary(
            &mut self,
            request: &CellSplitEffectRequestV1,
            split: &CellSplitV1,
        ) -> Result<CellSplitEffectObservationV1<CellSplitCanaryReceiptV1>, Self::Error> {
            match self.canary {
                OriginalOwnerObservation::Recorded => self.recorded.observe_canary(request, split),
                OriginalOwnerObservation::NotObserved => {
                    Ok(CellSplitEffectObservationV1::NotObserved)
                }
                OriginalOwnerObservation::Failure(message) => Err(message),
                OriginalOwnerObservation::Forbidden => panic!("canary must not be observed"),
            }
        }

        fn observe_retirement(
            &mut self,
            request: &CellSplitEffectRequestV1,
            split: &CellSplitV1,
        ) -> Result<CellSplitEffectObservationV1<CellSplitRetirementReceiptV1>, Self::Error> {
            match self.retirement {
                OriginalOwnerObservation::Recorded => self.recorded.observe_retirement(request, split),
                OriginalOwnerObservation::NotObserved => {
                    Ok(CellSplitEffectObservationV1::NotObserved)
                }
                OriginalOwnerObservation::Failure(message) => Err(message),
                OriginalOwnerObservation::Forbidden => {
                    panic!("must not retire without canary receipt")
                }
            }
        }
    }

    #[test]
    fn automation_rejects_wrong_retirement_tombstone_receipt() {
        let split = split();
        let receipt = proposal(&split);
        let (_, mut observations) = retained_observation_fixture(&split, &receipt);
        observations.retirement.value.tombstone_digest = digest(34);
        let mut owner = CellSplitInMemoryJournalOwnerV1::default();
        assert!(matches!(
            run_cell_split_automation_v1(&split, &receipt, &mut owner, &mut observations),
            Err(CellSplitAutomationErrorV1::Binding("retirement completion plan"))
        ));
        let journal = owner.load(&split.split_id).expect("load").expect("journal");
        assert_eq!(journal.current_state, CellSplitLifecycleStateV1::Retained);
    }

    #[test]
    fn retirement_failure_cannot_mint_a_rollback_receipt() {
        let split = split();
        let receipt = proposal(&split);
        let (_, recorded) = retained_observation_fixture(&split, &receipt);
        let mut observations = OriginalRecoveryFixture {
            recorded,
            canary: OriginalOwnerObservation::Recorded,
            retirement: OriginalOwnerObservation::Failure("provider outcome unknown"),
        };
        let mut owner = CellSplitInMemoryJournalOwnerV1::default();
        assert!(matches!(
            run_cell_split_automation_v1(&split, &receipt, &mut owner, &mut observations),
            Err(CellSplitAutomationErrorV1::Executor(message))
                if message.contains("provider outcome unknown")
        ));
        let journal = owner.load(&split.split_id).expect("load").expect("journal");
        assert_eq!(journal.current_state, CellSplitLifecycleStateV1::Retained);
        assert_eq!(journal.events.len(), 4);
    }

    #[test]
    fn reopened_retirement_reconciles_only_a_real_matching_tombstone() {
        let split = split();
        let proposal = proposal(&split);
        let (retained, recorded) = retained_observation_fixture(&split, &proposal);
        let mut owner = CellSplitInMemoryJournalOwnerV1::default();
        owner.commit(&retained).expect("durable retained frontier");
        let mut observations = OriginalRecoveryFixture {
            recorded,
            canary: OriginalOwnerObservation::Recorded,
            retirement: OriginalOwnerObservation::NotObserved,
        };
        let unchanged =
            run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations)
                .expect("unobserved retirement");
        assert_eq!(unchanged.state, CellSplitLifecycleStateV1::Retained);
        assert!(matches!(
            unchanged.awaiting_owner,
            Some((_, CellSplitObservationStateV1::NotObserved))
        ));
        assert_eq!(owner.load(&split.split_id).expect("unchanged"), Some(retained));
        observations.retirement = OriginalOwnerObservation::Recorded;
        observations.recorded.retirement.value.tombstone_digest = digest(34);
        assert!(matches!(
            run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations),
            Err(CellSplitAutomationErrorV1::Binding("retirement completion plan"))
        ));
        observations.recorded.retirement.value.tombstone_digest =
            split.retirement.tombstone_digest;
        let recovered =
            run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations)
                .expect("matching recorded retirement");
        assert_eq!(recovered.state, CellSplitLifecycleStateV1::Retired);
        assert_eq!(
            owner.load(&split.split_id).expect("load").expect("journal").events.len(),
            5
        );
    }

    #[test]
    fn pending_canary_reconciles_from_original_owner_without_replaying_any_effect() {
        let split = split();
        let proposal = proposal(&split);
        let (retained, recorded) = retained_observation_fixture(&split, &proposal);
        let pending = CellSplitLifecycleJournalV1::replay(
            split.split_id.clone(),
            retained.events[..3].to_vec(),
        )
        .expect("original pending canary frontier");
        let mut owner = CellSplitInMemoryJournalOwnerV1::default();
        owner.commit(&pending).expect("durable pending frontier");
        let mut observations = OriginalRecoveryFixture {
            recorded,
            canary: OriginalOwnerObservation::NotObserved,
            retirement: OriginalOwnerObservation::Forbidden,
        };
        let unchanged =
            run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations)
                .expect("unobserved canary remains pending");
        assert_eq!(unchanged.state, CellSplitLifecycleStateV1::CanaryRunning);
        assert!(matches!(
            unchanged.awaiting_owner,
            Some((_, CellSplitObservationStateV1::NotObserved))
        ));
        assert_eq!(
            owner.load(&split.split_id).expect("load").expect("journal").current_state,
            CellSplitLifecycleStateV1::CanaryRunning
        );
        observations.canary = OriginalOwnerObservation::Recorded;
        observations.retirement = OriginalOwnerObservation::Recorded;
        assert_eq!(
            run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations)
                .expect("recover retained owner records")
                .state,
            CellSplitLifecycleStateV1::Retired
        );
    }

    #[test]
    fn accepted_evaluation_restarts_from_durable_receipt_without_reevaluation() {
        let split = split();
        let proposal = proposal(&split);
        let (retained, mut observations) = retained_observation_fixture(&split, &proposal);
        let accepted = CellSplitLifecycleJournalV1::replay(
            split.split_id.clone(),
            retained.events[..2].to_vec(),
        )
        .expect("original accepted evaluation frontier");
        let mut owner = CellSplitInMemoryJournalOwnerV1::default();
        owner.commit(&accepted).expect("durable evaluation");
        assert_eq!(
            run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations)
                .expect("recover retained owner records")
                .state,
            CellSplitLifecycleStateV1::Retired
        );
        assert_eq!(observations.observations, [1; 3]);
    }

    #[test]
    fn ambiguous_canary_keeps_pending_frontier_instead_of_fabricating_quarantine() {
        let split = split();
        let proposal = proposal(&split);
        let (_, recorded) = retained_observation_fixture(&split, &proposal);
        let mut observations = OriginalRecoveryFixture {
            recorded,
            canary: OriginalOwnerObservation::Failure("ACK lost"),
            retirement: OriginalOwnerObservation::Forbidden,
        };
        let mut owner = CellSplitInMemoryJournalOwnerV1::default();
        assert!(matches!(
            run_cell_split_automation_v1(&split, &proposal, &mut owner, &mut observations),
            Err(CellSplitAutomationErrorV1::Executor(message))
                if message.contains("ACK lost")
        ));
        assert_eq!(
            owner.load(&split.split_id).expect("load").expect("journal").current_state,
            CellSplitLifecycleStateV1::CanaryRunning
        );
    }
}
