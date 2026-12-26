//! Borrowed publication facts from the ordinary authenticated ObjectiveStart owner.
//! This view carries no model-use or publication authority and is not a cold
//! recovery format. Its constructor is restricted to the enclosing submit owner.

use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::authbus_trust::invalid;

/// The exact immutable record and append receipt retained by one live host.
/// External providers can inspect these facts but cannot construct this view.
pub struct AgentdPublishedRunStartV1<'a> {
    identity: &'a AgentdIdentity,
    record: &'a RunStartRecordV1,
    publication: &'a RunStartAppendReceipt,
}

impl<'a> AgentdPublishedRunStartV1<'a> {
    /// Called only after the ordinary owner has published/read back the record
    /// and revalidated its current AuthBus identity. The append receipt is the
    /// original journal result, including the observed replay disposition.
    pub(super) fn from_authenticated_publication(
        identity: &'a AgentdIdentity,
        authenticated_subject: &StableId,
        requested_run_id: &StableId,
        generation: u64,
        record: &'a RunStartRecordV1,
        publication: &'a RunStartAppendReceipt,
    ) -> Result<Self, AgentdError> {
        if authenticated_subject.as_str() != identity.agent_id.as_str()
            || identity.spawn_generation.checked_add(1) != Some(generation)
            || record.snapshot.generation != generation
            || &record.snapshot.run_id != requested_run_id
            || record.authentication.scope_digest != super::objective_scope(identity)
            || record.snapshot.fence_digest != super::objective_fence(identity, generation)
            || publication.sequence == 0
        {
            return Err(invalid(
                "published RunStart does not match the authenticated host identity",
            ));
        }
        Ok(Self {
            identity,
            record,
            publication,
        })
    }

    #[must_use]
    pub fn identity(&self) -> &AgentdIdentity {
        self.identity
    }

    #[must_use]
    pub fn record(&self) -> &RunStartRecordV1 {
        self.record
    }

    #[must_use]
    pub fn publication(&self) -> &RunStartAppendReceipt {
        self.publication
    }
}

#[cfg(test)]
#[path = "objective_published_run_start_tests.rs"]
mod tests;
