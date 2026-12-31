//! Concrete bounded retention for the same host that supplies owner inputs.

use std::collections::BTreeMap;
use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;

use super::AgentdCanonicalReadyHandoffV1;
use super::AgentdOriginalDecisionHandoffV1;

struct RetainedRun {
    original: Arc<AgentdOriginalDecisionHandoffV1>,
    ready: Option<Arc<AgentdCanonicalReadyHandoffV1>>,
    claim: Option<Arc<AgentdCanonicalHandoffClaimV1>>,
}

/// An immutable consumer identity assigned once by the retaining owner. It is
/// not a dispatch capability. Retrying returns the same identity and retains
/// the original material; a different consumer cannot take over an unknown run.
#[derive(Clone, Eq, PartialEq)]
pub struct AgentdCanonicalHandoffClaimV1 {
    request_id: StableId,
    ready: Arc<AgentdCanonicalReadyHandoffV1>,
}

impl fmt::Debug for AgentdCanonicalHandoffClaimV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("AgentdCanonicalHandoffClaimV1")
            .field("request_id", &self.request_id)
            .field("run_id", &self.ready.original().run_id())
            .finish_non_exhaustive()
    }
}

impl AgentdCanonicalHandoffClaimV1 {
    pub fn request_id(&self) -> &StableId {
        &self.request_id
    }

    pub fn ready(&self) -> &AgentdCanonicalReadyHandoffV1 {
        &self.ready
    }
}

/// An explicit process-local host capability, independent of public receipts.
/// It never evicts an unresolved intent, refreshes authority, or treats a retry
/// as permission to replace the first signed Decision. Restart durability is
/// deliberately not claimed by this owner.
pub struct AgentdCanonicalHandoffOwnerV1 {
    owner: AgentId,
    spawn_generation: u64,
    maximum_runs: usize,
    rows: Mutex<BTreeMap<StableId, RetainedRun>>,
}

impl AgentdCanonicalHandoffOwnerV1 {
    pub fn new(
        owner: AgentId,
        spawn_generation: u64,
        maximum_runs: usize,
    ) -> Result<Self, AgentdError> {
        if spawn_generation == 0 || !(1..=128).contains(&maximum_runs) {
            return Err(invalid("identity_or_capacity"));
        }
        Ok(Self {
            owner,
            spawn_generation,
            maximum_runs,
            rows: Mutex::new(BTreeMap::new()),
        })
    }

    /// Retained original evidence, including requests whose commit/admission
    /// returned an error. Presence is not proof of either success or failure.
    pub fn original(
        &self,
        run_id: &StableId,
    ) -> Result<Option<Arc<AgentdOriginalDecisionHandoffV1>>, AgentdError> {
        let rows = self.rows.lock().map_err(|_| invalid("owner_poisoned"))?;
        Ok(rows.get(run_id).map(|row| Arc::clone(&row.original)))
    }

    /// Only the actual canonical admission publishes a ready value. Reading it
    /// does not bypass current generation, cancellation, revocation or FinalUse.
    pub fn ready(
        &self,
        run_id: &StableId,
    ) -> Result<Option<Arc<AgentdCanonicalReadyHandoffV1>>, AgentdError> {
        let rows = self.rows.lock().map_err(|_| invalid("owner_poisoned"))?;
        Ok(rows.get(run_id).and_then(|row| row.ready.clone()))
    }

    /// Assign one durable-worker request identity without removing the row.
    /// The caller's durable driver remains responsible for reserve/dispatch/
    /// settlement. Dropping a future or losing a reply never releases this claim.
    pub fn claim(
        &self,
        run_id: &StableId,
        request_id: StableId,
    ) -> Result<Arc<AgentdCanonicalHandoffClaimV1>, AgentdError> {
        let mut rows = self.rows.lock().map_err(|_| invalid("owner_poisoned"))?;
        let row = rows
            .get_mut(run_id)
            .ok_or_else(|| invalid("original_intent_missing"))?;
        if let Some(claim) = &row.claim {
            return if claim.request_id == request_id {
                Ok(Arc::clone(claim))
            } else {
                Err(invalid("consumer_identity_conflict"))
            };
        }
        let ready = row
            .ready
            .as_ref()
            .ok_or_else(|| invalid("canonical_admission_unresolved"))?;
        let claim = Arc::new(AgentdCanonicalHandoffClaimV1 {
            request_id,
            ready: Arc::clone(ready),
        });
        row.claim = Some(Arc::clone(&claim));
        Ok(claim)
    }

    fn require_identity(&self, identity: &AgentdIdentity) -> Result<(), AgentdError> {
        if self.owner != identity.agent_id || self.spawn_generation != identity.spawn_generation {
            return Err(invalid("owner_identity"));
        }
        Ok(())
    }

    fn retain(&self, original: Arc<AgentdOriginalDecisionHandoffV1>) -> Result<(), AgentdError> {
        if original.owner() != &self.owner || original.spawn_generation() != self.spawn_generation {
            return Err(invalid("owner_identity"));
        }
        let mut rows = self.rows.lock().map_err(|_| invalid("owner_poisoned"))?;
        if let Some(row) = rows.get(original.run_id()) {
            return if row.original == original {
                Ok(())
            } else {
                Err(invalid("changed_original_intent"))
            };
        }
        if rows.len() >= self.maximum_runs {
            return Err(invalid("capacity_refused_before_commit"));
        }
        rows.insert(
            original.run_id().clone(),
            RetainedRun {
                original,
                ready: None,
                claim: None,
            },
        );
        Ok(())
    }

    fn publish(&self, ready: Arc<AgentdCanonicalReadyHandoffV1>) -> Result<(), AgentdError> {
        let mut rows = self.rows.lock().map_err(|_| invalid("owner_poisoned"))?;
        let row = rows
            .get_mut(ready.original().run_id())
            .ok_or_else(|| invalid("original_intent_missing"))?;
        if row.original.as_ref() != ready.original() {
            return Err(invalid("changed_original_intent"));
        }
        if let Some(previous) = &row.ready {
            return if previous == &ready {
                Ok(())
            } else {
                Err(invalid("changed_canonical_admission"))
            };
        }
        row.ready = Some(ready);
        Ok(())
    }
}

/// Compose an existing real seven-owner invocation provider with bounded
/// retention. This delegates all input production; it supplies no scorer,
/// credential, signature, receipt or successful replacement provider.
pub struct AgentdRetainingIntelligenceComposerV1 {
    provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    handoffs: Arc<AgentdCanonicalHandoffOwnerV1>,
}

impl AgentdRetainingIntelligenceComposerV1 {
    pub fn new(
        provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        handoffs: Arc<AgentdCanonicalHandoffOwnerV1>,
    ) -> Self {
        Self { provider, handoffs }
    }
}

impl AgentdIntelligenceInvocationProviderV1 for AgentdRetainingIntelligenceComposerV1 {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.handoffs.require_identity(identity)?;
        self.provider.build(identity, record)
    }

    fn retain_original_decision(
        &self,
        original: Arc<AgentdOriginalDecisionHandoffV1>,
    ) -> Result<(), AgentdError> {
        self.handoffs.retain(original)
    }

    fn publish_canonical_handoff(
        &self,
        ready: Arc<AgentdCanonicalReadyHandoffV1>,
    ) -> Result<(), AgentdError> {
        self.handoffs.publish(ready)
    }
}

fn invalid(reason: &'static str) -> AgentdError {
    AgentdError::Invalid(format!("agentd.intelligence.handoff.{reason}"))
}
