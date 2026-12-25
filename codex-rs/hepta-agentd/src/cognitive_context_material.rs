//! Host-only provenance for one actual cognitive read and its original lease.
//! The value borrows the serving host and store. It cannot be reconstructed
//! from a wire DTO, renewed, serialized, or used as an execution grant.

use std::sync::Arc;
use std::time::Instant;

use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
use codex_hepta_contracts::AgentId;
use codex_hepta_types::Digest32;

use super::CognitiveContextError;
use super::ContextPlanLeaseV1;
use super::ContextPlanningHostV1;
use super::conflict;
use super::plan_lease_key;
use super::request_binding_digest;
use super::revalidate_with_retrieval_context;
use crate::CognitiveContextRevalidation;
use crate::CognitiveContextSnapshot;
use crate::CurrentMemoryRetrievalContext;
use crate::PinnedCognitiveRanker;

/// An observation with the exact private lease allocation from registration.
/// Historical getters do not promise current validity; call revalidate before
/// a new product use. No field grants model, delivery, or mutation authority.
pub(crate) struct CognitiveContextMaterialV1<'host> {
    host: &'host ContextPlanningHostV1,
    store: &'host CognitiveStore,
    owner: AgentId,
    body_generation: u64,
    response: CognitiveContextSnapshot,
    lease: Arc<ContextPlanLeaseV1>,
}

impl<'host> CognitiveContextMaterialV1<'host> {
    pub(super) fn from_registered_read(
        host: &'host ContextPlanningHostV1,
        store: &'host CognitiveStore,
        owner: &AgentId,
        body_generation: u64,
        response: CognitiveContextSnapshot,
        lease: Arc<ContextPlanLeaseV1>,
    ) -> Self {
        Self {
            host,
            store,
            owner: owner.clone(),
            body_generation,
            response,
            lease,
        }
    }

    pub(crate) fn snapshot(&self) -> &CognitiveContextSnapshot {
        &self.response
    }

    pub(crate) fn request_binding_digest(&self) -> Digest32 {
        self.lease.request_binding_digest
    }

    pub(crate) fn authenticated_receipt_digest(&self) -> Digest32 {
        self.lease.authenticated_receipt_digest
    }

    pub(crate) fn expires_at(&self) -> Instant {
        self.lease.expires_at
    }

    // Keep the old DTO API unchanged. Projecting historical data neither
    // preserves this opaque value nor supplies a final-use authorization.
    pub(super) fn into_snapshot(self) -> CognitiveContextSnapshot {
        self.response
    }

    /// Verify the same request and live sources without selecting context again,
    /// registering another lease, or extending the original expiration.
    #[allow(clippy::too_many_arguments)]
    pub(crate) async fn revalidate(
        &self,
        owner: &AgentId,
        body_generation: u64,
        query: &str,
        limit: u16,
        request_id: Option<u64>,
        ranker: Option<&Arc<PinnedCognitiveRanker>>,
        current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    ) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
        let expected = request_binding_digest(
            owner,
            body_generation,
            query,
            limit,
            request_id,
            &self.response.snapshot_digest,
            &self.response.read_digest,
            self.lease.retrieval_context_digest,
            self.lease.ranker_policy_digest,
        );
        if owner != &self.owner
            || body_generation != self.body_generation
            || expected != self.lease.request_binding_digest
        {
            return Err(conflict("cognitive context material request changed"));
        }
        self.require_original_lease()?;
        let current = revalidate_with_retrieval_context(
            self.host,
            self.store,
            owner,
            &self.response.snapshot_digest,
            &self.response.read_digest,
            self.response.omitted_records,
            &self.response.items,
            self.response.plan.as_ref(),
            ranker,
            body_generation,
            current_retrieval,
        )
        .await?;
        // The real owner revalidation awaits external currentness and storage.
        // A replacement or expiration during those awaits must still reject.
        self.require_original_lease()?;
        Ok(current)
    }

    fn require_original_lease(&self) -> Result<(), CognitiveContextError> {
        let plan = self
            .response
            .plan
            .as_ref()
            .ok_or_else(|| conflict("cognitive context material lost its plan"))?;
        let key = plan_lease_key(
            &self.owner,
            self.body_generation,
            &self.response.snapshot_digest,
            &self.response.read_digest,
            self.response.omitted_records,
            &self.response.items,
            plan,
        );
        let leases = self
            .host
            .leases
            .lock()
            .map_err(|_| conflict("context plan lease registry lock poisoned"))?;
        let current = leases
            .get(&key)
            .ok_or_else(|| conflict("cognitive context material lease is unknown"))?;
        let now = Instant::now();
        if self.lease.expires_at <= now || current.expires_at <= now {
            return Err(conflict("cognitive context material lease expired"));
        }
        if !Arc::ptr_eq(current, &self.lease) {
            return Err(conflict("cognitive context material lease was replaced"));
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "cognitive_context_material_tests.rs"]
mod tests;
