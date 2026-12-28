//! Explicit dispatch and retained-observation CellSplit entrypoints.
//!
//! `run_cell_split_automation_v1` consumes retained typed owner completions.
//! `run_cell_split_dispatch_automation_v1` preserves the separate execution
//! path and its pending/unknown-result reconciliation contract. Neither path
//! falls back to the other. The original csl1/csl2 witnessed-ledger TaskFlow
//! owner and the explicitly named WaitWithEvidence owner are separate storage
//! profiles; consumers must select the profile that owns their stored records.
//!
//! This module closes the source-level gap between a proposal and the existing
//! signed evaluator.  A trigger is converted into a replayable proposal
//! receipt, then the driver advances the lifecycle through evaluation, canary,
//! retention/quarantine and optional parent retirement.  The journal owner is
//! a trait with durable TaskFlow and learning-ledger adapters. The in-memory
//! owner is a deterministic source qualification fixture; deployments supply
//! their admitted owners and the protocol linking both durable chains.

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;
use std::str::FromStr;

use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::TaskFlowCommand;
use codex_hepta_automation::TaskFlowDefinition;
use codex_hepta_automation::TaskFlowEdgeSpec;
use codex_hepta_automation::TaskFlowError;
use codex_hepta_automation::TaskFlowEvent;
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

impl CellSplitProposalSignalV1 {
    pub fn new(
        parent_cell_id: StableId,
        parent_generation: Generation,
        parent_bundle_digest: Digest32,
        trigger: CellSplitProposalTriggerV1,
        trigger_evidence_digest: Digest32,
        policy_digest: Digest32,
        observation_sequence: u64,
        observed_at_micros: u64,
    ) -> Result<Self, CellSplitAutomationErrorV1> {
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
        if let Some(previous) = self.journals.get(&journal.split_id) {
            if previous.events.len() > journal.events.len()
                || previous.events != journal.events[..previous.events.len()]
            {
                return Err(CellSplitAutomationErrorV1::Store(
                    "journal append regressed or rewrote history".to_string(),
                ));
            }
        }
        self.journals
            .insert(journal.split_id.clone(), journal.clone());
        Ok(())
    }
}

/// Adapter implemented by real owners.  The evaluator must return the opaque
/// signed receipt; the driver never accepts a disposition or digest supplied by
/// the caller as a substitute for `CellSplitLongHorizonEvaluationReceiptV1`.
pub trait CellSplitDispatchAutomationExecutorV1 {
    type Error: fmt::Display;

    fn evaluate(
        &mut self,
        split: &CellSplitV1,
    ) -> Result<CellSplitLongHorizonEvaluationReceiptV1, Self::Error>;

    fn canary(&mut self, split: &CellSplitV1) -> Result<CellSplitCanaryReceiptV1, Self::Error>;

    /// Read only the authoritative canary owner after an unknown ACK or a
    /// process restart. None must leave CanaryRunning unresolved: never
    /// redispatch a potentially committed external route/effect.
    fn observe_canary(
        &mut self,
        _split: &CellSplitV1,
        _evaluation_receipt_digest: Digest32,
    ) -> Result<Option<CellSplitCanaryReceiptV1>, Self::Error> {
        Ok(None)
    }

    fn retire(&mut self, split: &CellSplitV1) -> Result<Digest32, Self::Error>;

    /// Read-only reconciliation with the authoritative durable tombstone
    /// owner. This must not dispatch, retry or infer a successful effect.
    /// None means the last known Retained state cannot advance safely.
    fn observe_retirement(
        &mut self,
        _split: &CellSplitV1,
    ) -> Result<Option<Digest32>, Self::Error> {
        Ok(None)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellSplitDispatchAutomationOutcomeV1 {
    pub state: CellSplitLifecycleStateV1,
    pub journal_head_digest: Digest32,
    pub proposal_digest: Digest32,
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

#[path = "cell_split_automation_codec.rs"]
mod codec;
#[path = "cell_split_automation_driver.rs"]
mod driver;
#[path = "cell_split_automation_ledger.rs"]
mod ledger;
#[path = "cell_split_automation_taskflow.rs"]
mod taskflow;
#[path = "cell_split_automation_taskflow_read.rs"]
mod taskflow_read;

use codec::*;
pub use driver::run_cell_split_dispatch_automation_v1;
pub use ledger::CellSplitLearningLedgerJournalOwnerV1;
pub use taskflow::CellSplitTaskFlowEvidenceJournalOwnerV1;
use taskflow_read::TaskFlowLifecycleSnapshot;

#[cfg(test)]
#[path = "cell_split_automation_tests.rs"]
mod tests;

#[path = "cell_split_retained.rs"]
mod retained;
pub use retained::CellSplitAutomationExecutorV1;
pub use retained::CellSplitAutomationOutcomeV1;
pub use retained::CellSplitEffectObservationV1;
pub use retained::CellSplitEffectPhaseV1;
pub use retained::CellSplitEffectRequestV1;
pub use retained::CellSplitObservationStateV1;
pub use retained::CellSplitOwnerCompletionV1;
pub use retained::CellSplitRetirementReceiptV1;
pub use retained::CellSplitTaskFlowJournalOwnerV1;
pub use retained::run_cell_split_automation_v1;
