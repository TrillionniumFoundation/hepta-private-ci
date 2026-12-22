//! Borrowed Objective inputs from the actual signed publication path.
//!
//! Only the Objective runtime can assemble this view, after authentication,
//! durable publication/readback and the existing current-trust check. It does
//! not grant use authority or certify any other owner's current inputs. The
//! admission context belongs to this authenticated submission attempt; later
//! use still requires the original live RunStart and canonical owner fences.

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
