//! Explicit content labels from the original authority writer. A private ACL,
//! a verified Memory row or an empty scanner result is not a content label.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::Weak;

use codex_hepta_context_compiler::MAX_CONTEXT_CANDIDATES_V2;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseReadV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_contracts::authority_lease::AuthorityLeaseScopeSnapshotV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseScopeV1;
use codex_hepta_contracts::authority_lease::MAX_AUTHORITY_LEASE_LIFETIME_MS;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;

/// An explicit policy decision, never inferred from Memory visibility or rank.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AgentdMemoryClassificationV1 {
    Unknown,
    ContextEligible,
    ContainsSecret,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdMemoryClassificationBindingV1 {
    pub memory_id: StableId,
    pub memory_revision: u64,
    pub content_digest: Digest32,
    pub principal: StableId,
    pub scope_digest: Digest32,
    pub authority_domain_digest: Digest32,
    pub policy_digest: Digest32,
    pub evidence_digest: Digest32,
    pub classification: AgentdMemoryClassificationV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdMemoryClassificationRecordV1 {
    pub classification_id: StableId,
    pub binding: AgentdMemoryClassificationBindingV1,
    pub issued_unix_ms: u64,
    pub expires_unix_ms: u64,
    pub record_digest: Digest32,
}

impl AgentdMemoryClassificationRecordV1 {
    pub fn new(
        classification_id: StableId,
        binding: AgentdMemoryClassificationBindingV1,
        issued_unix_ms: u64,
        expires_unix_ms: u64,
    ) -> Result<Self, AgentdError> {
        let mut record = Self {
            classification_id,
            binding,
            issued_unix_ms,
            expires_unix_ms,
            record_digest: Digest32::ZERO,
        };
        record.record_digest = record.compute_digest();
        record.validate_shape()?;
        Ok(record)
    }

    /// Full, length-delimited identity. The digest itself grants no authority.
    pub fn compute_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.agentd.memory-content-classification.v1\0".to_vec();
        for value in [
            self.classification_id.as_str(),
            self.binding.memory_id.as_str(),
            self.binding.principal.as_str(),
        ] {
            bytes.extend_from_slice(&(value.len() as u64).to_le_bytes());
            bytes.extend_from_slice(value.as_bytes());
        }
        bytes.extend_from_slice(&self.binding.memory_revision.to_le_bytes());
        for digest in [
            self.binding.content_digest,
            self.binding.scope_digest,
            self.binding.authority_domain_digest,
            self.binding.policy_digest,
            self.binding.evidence_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.push(match self.binding.classification {
            AgentdMemoryClassificationV1::Unknown => 0,
            AgentdMemoryClassificationV1::ContextEligible => 1,
            AgentdMemoryClassificationV1::ContainsSecret => 2,
        });
        bytes.extend_from_slice(&self.issued_unix_ms.to_le_bytes());
        bytes.extend_from_slice(&self.expires_unix_ms.to_le_bytes());
        Digest32::of_bytes(&bytes)
    }

    pub fn validate_shape(&self) -> Result<(), AgentdError> {
        if self.binding.memory_revision == 0
            || [
                self.binding.content_digest,
                self.binding.scope_digest,
                self.binding.authority_domain_digest,
                self.binding.policy_digest,
                self.binding.evidence_digest,
                self.record_digest,
            ]
            .iter()
            .any(|digest| digest.is_zero())
            || self.issued_unix_ms == 0
            || self.expires_unix_ms <= self.issued_unix_ms
            || self.expires_unix_ms - self.issued_unix_ms > MAX_AUTHORITY_LEASE_LIFETIME_MS
            || self.record_digest != self.compute_digest()
        {
            return Err(invalid(
                "classification shape, lifetime or complete digest differs",
            ));
        }
        self.lease(1).validate().map_err(invalid)
    }

    fn scope(&self) -> AuthorityLeaseScopeV1 {
        classification_scope(
            self.binding.scope_digest,
            self.binding.authority_domain_digest,
        )
    }

    fn lease(&self, authority_epoch: u64) -> AuthorityLease {
        let scope = self.scope();
        AuthorityLease {
            schema_version: 1,
            lease_id: self.classification_id.to_string(),
            authority_epoch,
            revision: 1,
            binding: AuthorityLeaseBinding {
                principal_id: self.binding.principal.to_string(),
                operation_class: scope.operation_class,
                destination_id: scope.destination_id,
                scope_sha256: scope.scope_sha256,
                payload_sha256: *self.record_digest.as_array(),
            },
            issued_at_unix_ms: self.issued_unix_ms,
            expires_at_unix_ms: self.expires_unix_ms,
        }
    }
}

/// Explicit label-issuer phase. Unknown/secret labels can be durably recorded;
/// they can never enter the Context-eligible observation below. CAS0 preserves
/// the original writer's exact-repeat semantics and cannot renew or replace.
pub fn issue_memory_classification_record_v1(
    owner: &AuthorityLeaseRegistry,
    authority_epoch: u64,
    record: &AgentdMemoryClassificationRecordV1,
) -> Result<AuthorityLeaseReadV1, AgentdError> {
    record.validate_shape()?;
    let cut = owner
        .verifier()
        .read_scope_snapshot(&record.scope())
        .map_err(invalid)?;
    if cut.frontier.authority_epoch != authority_epoch
        || record.issued_unix_ms > cut.observed_unix_ms
        || cut.observed_unix_ms >= record.expires_unix_ms
    {
        return Err(invalid(
            "classification is outside the original issuer epoch or time",
        ));
    }
    owner
        .put_lease(record.lease(authority_epoch), 0)
        .map_err(invalid)
}

fn classification_scope(scope: Digest32, domain: Digest32) -> AuthorityLeaseScopeV1 {
    AuthorityLeaseScopeV1 {
        operation_class: "memory-content-classification-v1".into(),
        destination_id: domain.to_string(),
        scope_sha256: *scope.as_array(),
    }
}

fn current_record<'a>(
    cut: &'a AuthorityLeaseScopeSnapshotV1,
    record: &AgentdMemoryClassificationRecordV1,
) -> Result<&'a AuthorityLease, AgentdError> {
    let expected = record.lease(cut.frontier.authority_epoch);
    let actual = cut
        .leases
        .iter()
        .find(|row| row.lease.lease_id == expected.lease_id)
        .map(|row| &row.lease)
        .ok_or_else(|| invalid("classification lease is absent"))?;
    if actual != &expected
        || record.issued_unix_ms > cut.observed_unix_ms
        || cut.observed_unix_ms >= record.expires_unix_ms
        || cut
            .revocations
            .iter()
            .any(|row| row.revocation.lease_id == expected.lease_id)
    {
        return Err(invalid(
            "classification was replaced, revoked, expired or not yet issued",
        ));
    }
    Ok(actual)
}

fn invalid(detail: impl std::fmt::Display) -> AgentdError {
    AgentdError::Protocol(format!("Memory content classification: {detail}"))
}

/// A pinned read owner for one explicit label set. Neither this owner nor its
/// observations keep the original registry/writer alive. A cold replacement
/// must be explicitly pinned anew and cannot adopt an old observation.
pub struct AgentdMemoryClassificationOwnerV1 {
    registry: Weak<AuthorityLeaseRegistry>,
    principal: StableId,
    authority_epoch: u64,
    scope: AuthorityLeaseScopeV1,
    policy: Digest32,
    records: Vec<AgentdMemoryClassificationRecordV1>,
    leases: Vec<AuthorityLease>,
    owner_id: String,
    minimum_revision: u64,
    observed_unix_ms: u64,
}

impl AgentdMemoryClassificationOwnerV1 {
    pub fn pin(
        registry: &Arc<AuthorityLeaseRegistry>,
        principal: StableId,
        authority_epoch: u64,
        scope_digest: Digest32,
        authority_domain_digest: Digest32,
        policy_digest: Digest32,
        records: Vec<AgentdMemoryClassificationRecordV1>,
    ) -> Result<Arc<Self>, AgentdError> {
        if records.is_empty()
            || records.len() > MAX_CONTEXT_CANDIDATES_V2
            || authority_epoch == 0
            || policy_digest.is_zero()
        {
            return Err(invalid("empty, oversized or unpinned classification set"));
        }
        let scope = classification_scope(scope_digest, authority_domain_digest);
        let cut = registry
            .verifier()
            .read_scope_snapshot(&scope)
            .map_err(invalid)?;
        if cut.frontier.authority_epoch != authority_epoch {
            return Err(invalid("the original classification epoch differs"));
        }
        let mut ids = BTreeSet::new();
        let mut memories = BTreeSet::new();
        let mut leases = Vec::with_capacity(records.len());
        for record in &records {
            record.validate_shape()?;
            if record.scope() != scope
                || record.binding.principal != principal
                || record.binding.policy_digest != policy_digest
                || !ids.insert(record.classification_id.clone())
                || !memories.insert(record.binding.memory_id.clone())
            {
                return Err(invalid(
                    "classification scope, principal, policy or uniqueness differs",
                ));
            }
            leases.push(current_record(&cut, record)?.clone());
        }
        Ok(Arc::new(Self {
            registry: Arc::downgrade(registry),
            principal,
            authority_epoch,
            scope,
            policy: policy_digest,
            records,
            leases,
            owner_id: cut.owner_id,
            minimum_revision: cut.frontier.store_revision,
            observed_unix_ms: cut.observed_unix_ms,
        }))
    }

    #[cfg(test)]
    fn current(&self) -> Result<AuthorityLeaseScopeSnapshotV1, AgentdError> {
        self.current_selected(&self.records, &self.leases)
    }

    fn current_selected(
        &self,
        records: &[AgentdMemoryClassificationRecordV1],
        leases: &[AuthorityLease],
    ) -> Result<AuthorityLeaseScopeSnapshotV1, AgentdError> {
        if records.is_empty() || records.len() != leases.len() {
            return Err(invalid("empty or incomplete selected classifications"));
        }
        let registry = self
            .registry
            .upgrade()
            .ok_or_else(|| invalid("the original classification writer retired"))?;
        let cut = registry
            .verifier()
            .read_scope_snapshot(&self.scope)
            .map_err(invalid)?;
        if cut.owner_id != self.owner_id
            || cut.frontier.authority_epoch != self.authority_epoch
            || cut.frontier.store_revision < self.minimum_revision
            || cut.observed_unix_ms < self.observed_unix_ms
        {
            return Err(invalid(
                "classification owner, epoch, minimum revision or clock regressed",
            ));
        }
        let pinned: BTreeMap<_, _> = self
            .records
            .iter()
            .zip(&self.leases)
            .map(|(record, lease)| (record.binding.memory_id.as_str(), (record, lease)))
            .collect();
        let mut selected = BTreeSet::new();
        for (record, lease) in records.iter().zip(leases) {
            if !selected.insert(record.binding.memory_id.as_str())
                || pinned.get(record.binding.memory_id.as_str()) != Some(&(record, lease))
                || record.binding.principal != self.principal
                || record.binding.policy_digest != self.policy
                || current_record(&cut, record)? != lease
            {
                return Err(invalid("an original classification lease changed"));
            }
        }
        // Global revision may advance when the separate Context issuer writes.
        // The complete selected records and their original leases must not.
        Ok(cut)
    }
}

#[path = "objective_memory_classification_observation.rs"]
mod observation;
pub use observation::AgentdMemoryClassificationObservationV1;

#[cfg(test)]
#[path = "objective_memory_classification_tests.rs"]
mod tests;
