//! One attached Cognitive generation with separate read and Federation access.
//!
//! Both views retain the same actual store Arc, including its recovery-generation
//! open guard. This is an API boundary over the existing SQLx owner; it opens no
//! connection and grants no new authority. Agentd still checks lifecycle,
//! registry, owner/scope access and the post-mutation generation fence.

use std::sync::Arc;

use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::FederationCapability;
use codex_hepta_memory::FederationCapabilityId;
use codex_hepta_memory::FederationCapabilityStatus;
use codex_hepta_memory::FederationGrantRequest;
use codex_hepta_memory::FederationRevocation;

/// Installed and withdrawn as one value under Agentd's existing owner mutex.
#[derive(Clone)]
pub(super) struct AttachedCognitive {
    pub(super) read_store: Arc<CognitiveStore>,
    pub(super) federation: FederationControl,
}

impl From<Arc<CognitiveStore>> for AttachedCognitive {
    fn from(store: Arc<CognitiveStore>) -> Self {
        Self {
            federation: FederationControl {
                owner: Arc::clone(&store),
            },
            read_store: store,
        }
    }
}

/// Complete Federation operations over the already-attached store generation.
///
/// No raw store, pool, transaction, close or reopen method is exposed. Each
/// mutation awaits the original complete operation, retaining its deferred
/// BEGIN, validation order, CAS, commit result and cancellation behavior.
/// Revoke-by-id retains its original pre-transaction status read. There is no
/// detached task, queue, retry, fallback writer or new production lease check.
#[derive(Clone)]
pub(super) struct FederationControl {
    owner: Arc<CognitiveStore>,
}

impl FederationControl {
    pub(super) async fn grant(
        &self,
        owner_access: &CognitiveAccess,
        request: &FederationGrantRequest,
    ) -> Result<FederationCapability, CognitiveStoreError> {
        self.owner
            .grant_federated_recall(owner_access, request)
            .await
    }

    pub(super) async fn revoke_by_id(
        &self,
        owner_access: &CognitiveAccess,
        capability_id: &FederationCapabilityId,
        revoked_at_unix_seconds: i64,
    ) -> Result<FederationRevocation, CognitiveStoreError> {
        self.owner
            .revoke_federated_recall_by_id(owner_access, capability_id, revoked_at_unix_seconds)
            .await
    }

    pub(super) async fn status(
        &self,
        capability_id: &FederationCapabilityId,
    ) -> Result<Option<FederationCapabilityStatus>, CognitiveStoreError> {
        self.owner.federation_capability_status(capability_id).await
    }

    pub(super) async fn list(
        &self,
        limit: usize,
    ) -> Result<Vec<FederationCapabilityStatus>, CognitiveStoreError> {
        self.owner.list_federation_capabilities(limit).await
    }
}
