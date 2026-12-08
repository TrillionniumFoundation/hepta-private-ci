//! Real kernel-registry admission for this host's narrow Memory owner.
//! The derived token is an integrity fence over an actually verified grant.
//! It is not a new issuer, third-party signature, or independent usefulness.

use super::*;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseVerifier;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_memory::ProductionAuthorityVerifier;
use sha2::Digest;
#[path="cognitive_readout_model_dispatch.rs"]
mod readout_model_dispatch;

#[path="cognitive_retention_authority.rs"]
mod retention;
pub(super) use retention::{RegistryRetentionAuthorityV1,RegistryRetainedUseAuthorityV1};

const OPERATIONS: &[&str] = &[
    "initialize-absent-cognitive-root",
    "recover-exact-current-cut",
    "append-private-source",
    "create-private-memory",
    "grant-exact-self-replay",
    "revoke-exact-self-replay",
    "consume-exact-self-replay",
];

/// The administrator freezes these meanings in its actual kernel lease.
/// Custody is an explicit host deployment assertion, not inferred from a hash.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct HostMemoryRecoveryScopeV1 {
    pub principal_id: String,
    pub registry_owner_id: String,
    pub owner_epoch: u64,
    pub cut_owner_id: String,
    pub independent_custody_digest: Sha256Digest,
    pub consumer_workspace_sha256: Sha256Digest,
    pub replay_parameter_scope: String,
}

/// Descriptive binding only. The real administrator must independently issue
/// this exact operation/scope before RegistryMemoryAuthorityV1 can admit it.
pub fn host_memory_recovery_binding_v1(
    layout: &HeptaAgentLayout,
    scope: &HostMemoryRecoveryScopeV1,
) -> Result<AuthorityLeaseBinding> {
    let identifier = |s: &str| {
        !s.is_empty()
            && s.len() <= 128
            && s.bytes()
                .all(|b| b.is_ascii_alphanumeric() || b"_-.:/".contains(&b))
    };
    if !identifier(&scope.principal_id)
        || !identifier(&scope.registry_owner_id)
        || !identifier(&scope.cut_owner_id)
        || scope.owner_epoch == 0
        || scope.replay_parameter_scope.trim().is_empty()
        || scope.replay_parameter_scope.len() > 128
        || scope.replay_parameter_scope.as_bytes().contains(&0)
        || scope
            .independent_custody_digest
            .as_str()
            .bytes()
            .all(|b| b == b'0')
    {
        return Err(E::Invalid("Memory authority scope"));
    }
    let root = checked_root(layout)?;
    let scope_bytes = serde_json::to_vec(&(
        "hepta.host.memory-recovery.scope.v1",
        layout.agent_id(),
        root.to_str().ok_or(E::Invalid("non-UTF8 Memory root"))?,
        scope,
    ))?;
    let payload = serde_json::to_vec(&(
        "hepta.host.memory-recovery.operations.v1",
        OPERATIONS,
        "a mutation is admitted at its durable Pending CAS; later revocation denies later admissions",
        "no effect dispatch, Outcome, reserved-dataset, adoption, or FinalUse",
    ))?;
    Ok(AuthorityLeaseBinding {
        principal_id: scope.principal_id.clone(),
        operation_class: "hepta.memory.current-cut-owner.v1".into(),
        destination_id: "hepta.memory.private-source-owner.v1".into(),
        scope_sha256: sha2::Sha256::digest(scope_bytes).into(),
        payload_sha256: sha2::Sha256::digest(payload).into(),
    })
}

/// This verifier retains a real least-authority registry handle. Public lease
/// fields, deserialized ProductionAuthorityLease values and fixed fixture
/// tokens cannot recreate it. A cold host must reverify the actual registry.
pub struct RegistryMemoryAuthorityV1 {
    registry: AuthorityLeaseVerifier,
    clock: Arc<dyn AuthorityClock>,
    scope: HostMemoryRecoveryScopeV1,
    binding: AuthorityLeaseBinding,
    actual_lease: AuthorityLease,
    material: ProductionAuthorityLease,
    root: PathBuf,
}

impl RegistryMemoryAuthorityV1 {
    pub fn from_registry(
        layout: &HeptaAgentLayout,
        scope: HostMemoryRecoveryScopeV1,
        registry: AuthorityLeaseVerifier,
        clock: Arc<dyn AuthorityClock>,
        lease_id: &str,
        revision: u64,
    ) -> Result<Self> {
        if registry.owner_id() != scope.registry_owner_id {
            return Err(E::Invalid("wrong kernel authority owner"));
        }
        let binding = host_memory_recovery_binding_v1(layout, &scope)?;
        let token = registry
            .verify_use(lease_id, revision, &binding)
            .map_err(|e| E::Authority(e.to_string()))?;
        let actual_lease = token.lease().clone();
        let verified_bytes = serde_json::to_vec(&(
            "hepta.host.memory-recovery.verified-kernel-grant.v1",
            registry.owner_id(),
            &actual_lease,
        ))?;
        let grant_digest = Sha256Digest::for_bytes(&verified_bytes);
        let token_bytes = format!("verified-kernel-memory-grant-v1:{}", grant_digest.as_str());
        let material = registry
            .with_verified_use(token, &binding, || {
                ProductionAuthorityToken::from_verified_bytes(token_bytes.into_bytes()).and_then(
                    |token| {
                        ProductionAuthorityLease::from_verified_parts(
                            layout.agent_id().clone(),
                            grant_digest,
                            actual_lease.authority_epoch,
                            scope.owner_epoch,
                            // Conservative seconds conversion, never extend the real lease.
                            actual_lease.expires_at_unix_ms / 1000,
                            token,
                        )
                    },
                )
            })
            .map_err(|e| E::Authority(e.to_string()))?
            .map_err(|e| E::Authority(e.to_string()))?;
        let result = Self {
            registry,
            clock,
            scope,
            binding,
            actual_lease,
            material,
            root: checked_root(layout)?,
        };
        result.check_current()?;
        Ok(result)
    }

    pub(super) fn production_authority(&self) -> &ProductionAuthorityLease {
        &self.material
    }

    pub fn scope(&self) -> &HostMemoryRecoveryScopeV1 {
        &self.scope
    }

    pub(crate) fn require_layout(&self, layout: &HeptaAgentLayout) -> Result<()> {
        if self.material.agent_id != *layout.agent_id()
            || self.root != checked_root(layout)?
            || self.binding != host_memory_recovery_binding_v1(layout, &self.scope)?
        {
            return Err(E::Invalid("changed Memory root, owner or scope"));
        }
        Ok(())
    }

    pub(crate) fn binding_digest(&self) -> Result<Sha256Digest> {
        hash(&("hepta.host.memory-recovery.binding.v1", &self.binding))
    }

    fn current_token(
        &self,
    ) -> Result<codex_hepta_contracts::authority_lease::LeaseVerifiedUseToken> {
        self.current_token_and_time().map(|(token, _)| token)
    }

    fn current_token_and_time(
        &self,
    ) -> Result<(
        codex_hepta_contracts::authority_lease::LeaseVerifiedUseToken,
        u64,
    )> {
        let token = self
            .registry
            .verify_use(
                &self.actual_lease.lease_id,
                self.actual_lease.revision,
                &self.binding,
            )
            .map_err(|e| E::Authority(e.to_string()))?;
        let expires = self
            .material
            .lease_expires_at_unix_seconds
            .checked_mul(1000)
            .ok_or(E::Invalid("Memory authority expiry overflow"))?;
        if token.lease() != &self.actual_lease {
            return Err(E::Authority("changed or expired Memory owner grant".into()));
        }
        let now = self.clock.now_unix_ms()?;
        if now >= expires {
            return Err(E::Authority("changed or expired Memory owner grant".into()));
        }
        Ok((token, now))
    }

    pub(crate) fn check_current(&self) -> Result<()> {
        let token = self.current_token()?;
        self.registry
            .with_verified_use(token, &self.binding, || ())
            .map_err(|e| E::Authority(e.to_string()))
    }

    pub(crate) fn current_unix_milliseconds(&self) -> Result<u64> {
        // The real registry creates an opaque token before the protected clock
        // is read. Consume that same token at the final registry boundary after
        // the read, which rechecks the exact lease, revision, epoch, revocation,
        // binding and expiry. No business use or I/O occurs between this final
        // check and returning the clock observation. It is not a cached grant.
        let (token, now) = self.current_token_and_time()?;
        self.registry
            .with_verified_use(token, &self.binding, || now)
            .map_err(|e| E::Authority(e.to_string()))
    }

    /// Time-only tightening inside an already live source scope. This neither
    /// reads revocation state nor replaces current_token/with_verified_use.
    pub(super) fn recheck_immutable_time(&self, now: u64) -> Result<()> {
        let conservative_end = self.material.lease_expires_at_unix_seconds
            .checked_mul(1000).ok_or(E::Invalid("Memory authority expiry overflow"))?;
        if now < self.actual_lease.issued_at_unix_ms
            || now >= self.actual_lease.expires_at_unix_ms || now >= conservative_end {
            return Err(E::Authority("original Memory owner time window ended".into()));
        }
        Ok(())
    }
    /// Sample this actual owner's protected clock after all current I/O. It
    /// grants no use and is only exposed through the still-live opaque entry.
    pub(super) fn fresh_immutable_time(&self) -> Result<u64> {
        let now=self.clock.now_unix_ms()?;
        self.recheck_immutable_time(now)?;Ok(now)
    }

    /// The only callback here publishes an already-selected, bounded local
    /// Pending frontier. No await, model call, or SQLite mutation is put under
    /// the kernel's revocation mutex. The durable intent is the linearization
    /// point; an in-flight admitted operation is never silently retried.
    pub(crate) fn admit_pending<T>(&self, publish: impl FnOnce() -> Result<T>) -> Result<T> {
        let token = self.current_token()?;
        self.registry
            .with_dispatch_boundary(token, &self.binding, publish)
            .map_err(|e| E::Authority(e.to_string()))?
    }
}

impl ProductionAuthorityVerifier for RegistryMemoryAuthorityV1 {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> std::result::Result<(), String> {
        if authority != &self.material || expected_agent != &self.material.agent_id {
            return Err("Memory recovery material differs from the actual verified grant".into());
        }
        self.check_current().map_err(|e| e.to_string())
    }
}
