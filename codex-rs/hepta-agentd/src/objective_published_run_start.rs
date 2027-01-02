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

    /// Borrow the same record and original receipt from the canonical
    /// Objective owner's private publication view. That view originates after
    /// its original authenticated submit and current-trust checks.
    pub(super) fn from_canonical_publication(
        identity: &'a AgentdIdentity,
        objective: &'a crate::AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<Self, AgentdError> {
        let record = objective.record();
        let publication = objective.publication();
        let generation = record.snapshot.generation;
        if identity.spawn_generation.checked_add(1) != Some(generation)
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

    /// Copy only the authenticated owner's retained facts into supervised work.
    /// The private owned form cannot be constructed by an external provider.
    pub(crate) fn owned_for_worker(&self) -> OwnedPublishedRunStart {
        OwnedPublishedRunStart {
            identity: (*self.identity).clone(),
            record: (*self.record).clone(),
            publication: (*self.publication).clone(),
        }
    }

    #[cfg(test)]
    pub(crate) fn from_fixture_publication(
        identity: &'a AgentdIdentity,
        record: &'a RunStartRecordV1,
        publication: &'a RunStartAppendReceipt,
    ) -> Result<Self, AgentdError> {
        // Test owners supply an actual journal receipt. Apply the same binding
        // checks; this fixture entry makes no AuthBus or serving authority claim.
        let subject = StableId::new(identity.agent_id.as_str())
            .map_err(|error| invalid(&format!("fixture publication subject: {error}")))?;
        Self::from_authenticated_publication(
            identity,
            &subject,
            &record.snapshot.run_id,
            record.snapshot.generation,
            record,
            publication,
        )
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

/// Exact immutable facts retained until the original supervised worker exits.
/// No serializer, public constructor, owner handle or publication authority.
pub(crate) struct OwnedPublishedRunStart {
    identity: AgentdIdentity,
    record: RunStartRecordV1,
    publication: RunStartAppendReceipt,
}

impl OwnedPublishedRunStart {
    pub(crate) fn record(&self) -> &RunStartRecordV1 {
        &self.record
    }

    pub(crate) fn as_view(&self) -> AgentdPublishedRunStartV1<'_> {
        AgentdPublishedRunStartV1 {
            identity: &self.identity,
            record: &self.record,
            publication: &self.publication,
        }
    }
}

#[cfg(test)]
#[path = "objective_published_run_start_tests.rs"]
mod tests;
