//! Borrowed Objective inputs from the actual signed publication path.
//!
//! The Objective runtime originates this view after authentication,
//! durable publication/readback and the existing current-trust check. It does
//! not grant use authority or certify any other owner's current inputs. The
//! admission context belongs to this authenticated submission attempt; later
//! use still requires the original live RunStart and canonical owner fences.
//! Its bounded provider worker may retain an immutable owned copy; that copy
//! cannot renew the submission deadline or establish current use authority.

use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveCompileReceipt;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;

/// Exact owner-selected Objective material for the canonical provider call.
/// The private borrowed fields have no wire, deserialization or public factory.
pub struct AgentdPublishedObjectiveInputV1<'a> {
    pub(super) record: &'a RunStartRecordV1,
    pub(super) source: &'a ObjectiveSourceEnvelopeV1,
    pub(super) profile: &'a ObjectiveAdmissionProfileV1,
    pub(super) context: &'a ObjectiveAdmissionContextV1,
    pub(super) publication: &'a RunStartAppendReceipt,
    pub(super) compiled: &'a ObjectiveCompileReceipt,
}

impl AgentdPublishedObjectiveInputV1<'_> {
    pub(crate) fn to_owned_work(&self) -> super::AgentdPublishedObjectiveWorkV1 {
        AgentdPublishedObjectiveWorkV1 {
            record: self.record.clone(),
            source: self.source.clone(),
            profile: self.profile.clone(),
            context: self.context.clone(),
            publication: self.publication.clone(),
            compiled: self.compiled.clone(),
        }
    }

    pub fn record(&self) -> &RunStartRecordV1 {
        self.record
    }

    pub fn source(&self) -> &ObjectiveSourceEnvelopeV1 {
        self.source
    }

    pub fn profile(&self) -> &ObjectiveAdmissionProfileV1 {
        self.profile
    }

    pub fn context(&self) -> &ObjectiveAdmissionContextV1 {
        self.context
    }

    pub fn publication(&self) -> &RunStartAppendReceipt {
        self.publication
    }

    /// The actual compiler result retained by the signed publication owner.
    /// Action classes include the compiler's intrinsic abstain and each original
    /// confirmation policy. This is an advisory legality input, not execution
    /// permission, candidate support, task utility or a current model profile.
    pub fn compiled_objective(&self) -> &ObjectiveCompileReceipt {
        self.compiled
    }
}

/// Immutable copies created only from the actual owner's published view.
/// Private fields retain the original Objective construction boundary.
pub(crate) struct AgentdPublishedObjectiveWorkV1 {
    record: RunStartRecordV1,
    source: ObjectiveSourceEnvelopeV1,
    profile: ObjectiveAdmissionProfileV1,
    context: ObjectiveAdmissionContextV1,
    publication: RunStartAppendReceipt,
    compiled: ObjectiveCompileReceipt,
}

impl AgentdPublishedObjectiveWorkV1 {
    pub(crate) fn view(&self) -> AgentdPublishedObjectiveInputV1<'_> {
        AgentdPublishedObjectiveInputV1 {
            record: &self.record,
            source: &self.source,
            profile: &self.profile,
            context: &self.context,
            publication: &self.publication,
            compiled: &self.compiled,
        }
    }
}
