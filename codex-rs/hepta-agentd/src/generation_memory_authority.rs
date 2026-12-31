//! Per-record Context admission through the existing single authority writer.
//! A read session owns no writer. Its full namespace includes every principal.
//! Every observation ends when the authority lock returns; it is not a delivery
//! fence. A host must separately retain its model, Memory and final-use checks.

use std::collections::BTreeSet;
use std::sync::Mutex;

use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextAdmissionSnapshotV2;
use codex_hepta_context_compiler::ContextAdmissionVerifierV2;
use codex_hepta_context_compiler::ContextRoleV2;
use codex_hepta_context_compiler::MAX_CONTEXT_CANDIDATES_V2;
use codex_hepta_context_compiler::VerifiedAdmissionSnapshotV2;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_contracts::authority_lease::AuthorityLeaseReadV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_contracts::authority_lease::AuthorityLeaseScopeSnapshotV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseScopeV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseVerifier;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdOwnedMemoryCandidatesV1;

#[path = "generation_memory_authority_materials.rs"]
mod materials;
pub use materials::AgentdAuthorityGenerationMaterialsV1;
pub use materials::AgentdAuthorityMemoryPolicyV1;
pub use materials::AgentdUnissuedMemoryMaterialsV1;

#[path = "generation_memory_authority_reader.rs"]
mod reader;
pub use reader::AgentdAuthorityAdmissionReaderV1;

fn namespace(record: &ContextAdmissionRecordV2) -> AuthorityLeaseScopeV1 {
    AuthorityLeaseScopeV1 {
        operation_class: "context-admission-v2".into(),
        destination_id: record.authority_domain_digest.to_string(),
        scope_sha256: *record.scope_digest.as_array(),
    }
}

/// Explicit issuer phase only. The caller must already own the original admin
/// capability and the classification/value policy; this function infers neither.
/// It creates one exact record, never renews or replaces an existing admission.
/// Do not call it inside a read-only material or currentness callback.
pub fn issue_context_admission_record_v1(
    owner: &AuthorityLeaseRegistry,
    principal_id: String,
    authority_epoch: u64,
    record: &ContextAdmissionRecordV2,
) -> Result<AuthorityLeaseReadV1, AgentdError> {
    record.validate_shape().map_err(invalid)?;
    let scope = namespace(record);
    let cut = owner
        .verifier()
        .read_scope_snapshot(&scope)
        .map_err(invalid)?;
    if record.contains_secret
        || cut.frontier.authority_epoch != authority_epoch
        || record.issued_unix_ms > cut.observed_unix_ms
        || cut.observed_unix_ms >= record.expires_unix_ms
    {
        return Err(invalid("record is not live in the explicit issuer epoch"));
    }
    owner
        .put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: record.admission_id.to_string(),
                authority_epoch,
                revision: 1,
                binding: AuthorityLeaseBinding {
                    principal_id,
                    operation_class: scope.operation_class,
                    destination_id: scope.destination_id,
                    scope_sha256: scope.scope_sha256,
                    payload_sha256: *record.record_digest.as_array(),
                },
                issued_at_unix_ms: record.issued_unix_ms,
                expires_at_unix_ms: record.expires_unix_ms,
            },
            0,
        )
        .map_err(invalid)
}

/// One explicit, already-issued material set and two fixed observation slots.
/// Scope/domain remain the original record values, never a batch-derived scope.
/// Revocations cover the entire namespace, not merely these selected records.
/// The original authority epoch is pinned. Rollover invalidates this session;
/// it cannot establish a successor by dropping the previous epoch's tombstones.
/// Reopening a domain after rollover needs a separate host lifecycle policy.
pub struct AgentdAuthorityAdmissionSessionV1 {
    verifier: AuthorityLeaseVerifier,
    principal: StableId,
    scope: AuthorityLeaseScopeV1,
    records: Vec<ContextAdmissionRecordV2>,
    leases: Vec<AuthorityLease>,
    digest: Digest32,
    initial_frontier: AuthorityLeaseFrontier,
    initial: ContextAdmissionSnapshotV2,
    successor_id: StableId,
    successor: Mutex<Option<(AuthorityLeaseFrontier, ContextAdmissionSnapshotV2)>>,
}

impl AgentdAuthorityAdmissionSessionV1 {
    /// The sealed Memory observation supplies the actual original host principal.
    /// This does not replace the original live publication and final-use checks.
    pub fn open_for_memory(
        verifier: AuthorityLeaseVerifier,
        authority_epoch: u64,
        memory: &AgentdOwnedMemoryCandidatesV1,
        records: Vec<ContextAdmissionRecordV2>,
        initial_id: StableId,
        successor_id: StableId,
    ) -> Result<Self, AgentdError> {
        let observed = memory.observation();
        let principal = StableId::new(observed.input.owner_agent_id.clone()).map_err(invalid)?;
        let source: Digest32 = observed.candidate_receipt_digest.parse().map_err(invalid)?;
        if records.len() != observed.candidates.len() {
            return Err(invalid(
                "admissions differ from the exact original Memory population",
            ));
        }
        for (record, item) in records.iter().zip(&observed.candidates) {
            let content = Digest32::of_bytes(item.content.as_bytes());
            if record.item_id.as_str() != item.memory_id.as_str()
                || record.role != ContextRoleV2::UntrustedEvidence
                || content.to_string() != item.content_sha256
                || record.content_digest != content
                || record.source_digest != source
                || record.expires_unix_ms > observed.input.deadline_unix_ms
            {
                return Err(invalid(
                    "admission differs from the sealed original Memory read",
                ));
            }
        }
        Self::open(
            verifier,
            principal,
            authority_epoch,
            records,
            initial_id,
            successor_id,
        )
    }

    fn open(
        verifier: AuthorityLeaseVerifier,
        principal: StableId,
        authority_epoch: u64,
        records: Vec<ContextAdmissionRecordV2>,
        initial_id: StableId,
        successor_id: StableId,
    ) -> Result<Self, AgentdError> {
        if records.is_empty()
            || records.len() > MAX_CONTEXT_CANDIDATES_V2
            || initial_id == successor_id
        {
            return Err(invalid(
                "invalid original material population or snapshot IDs",
            ));
        }
        let scope = namespace(&records[0]);
        let cut = verifier.read_scope_snapshot(&scope).map_err(invalid)?;
        if cut.frontier.authority_epoch != authority_epoch {
            return Err(invalid("original authority epoch changed"));
        }
        let mut ids = BTreeSet::new();
        let mut leases = Vec::with_capacity(records.len());
        for record in &records {
            record.validate_shape().map_err(invalid)?;
            if namespace(record) != scope || !ids.insert(record.admission_id.clone()) {
                return Err(invalid("material namespace or admission ID differs"));
            }
            leases.push(current_record(&cut, record, principal.as_str())?.clone());
        }
        let initial = snapshot(&cut, &records[0], initial_id, None)?;
        let digest = reader_identity(
            &cut.owner_id,
            &principal,
            records[0].scope_digest,
            records[0].authority_domain_digest,
            authority_epoch,
        );
        Ok(Self {
            verifier,
            principal,
            scope,
            records,
            leases,
            digest,
            initial_frontier: cut.frontier,
            initial,
            successor_id,
            successor: Mutex::new(None),
        })
    }

    pub fn initial_snapshot(&self) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
        if !self.verify_snapshot(&self.initial) {
            return Err(invalid("initial admission cut is no longer current"));
        }
        Ok(self.initial.clone())
    }

    /// The physical body asks twice using the same compilation predecessor.
    /// Repeated reads return the exact first successor bytes, after a fresh
    /// real-clock and whole-owner cut check. No lifetime call counter is used.
    pub fn current_successor(
        &self,
        predecessor: &VerifiedAdmissionSnapshotV2,
    ) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
        if predecessor.verifier_digest() != self.digest
            || predecessor.snapshot_digest() != self.initial.snapshot_digest
            || predecessor.scope_digest() != self.initial.scope_digest
            || predecessor.authority_domain_digest() != self.initial.authority_domain_digest
            || predecessor.observed_unix_ms() != self.initial.observed_unix_ms
            || predecessor.revocation_epoch() != self.initial.revocation_epoch
        {
            return Err(invalid(
                "successor does not name this original compilation cut",
            ));
        }
        let mut slot = self.successor.lock().map_err(invalid)?;
        let current = self.current()?;
        if let Some((frontier, raw)) = slot.as_ref() {
            if current.frontier != *frontier || current.observed_unix_ms < raw.observed_unix_ms {
                return Err(invalid(
                    "authority changed after the first body observation",
                ));
            }
            return Ok(raw.clone());
        }
        let raw = snapshot(
            &current,
            &self.records[0],
            self.successor_id.clone(),
            Some(self.initial.snapshot_digest),
        )?;
        *slot = Some((current.frontier, raw.clone()));
        Ok(raw)
    }

    fn current(&self) -> Result<AuthorityLeaseScopeSnapshotV1, AgentdError> {
        let cut = self
            .verifier
            .read_scope_snapshot(&self.scope)
            .map_err(invalid)?;
        if cut.frontier.authority_epoch != self.initial_frontier.authority_epoch
            || cut.frontier.store_revision < self.initial_frontier.store_revision
            || cut.observed_unix_ms < self.initial.observed_unix_ms
        {
            return Err(invalid("original authority epoch or trusted time changed"));
        }
        for (record, expected) in self.records.iter().zip(&self.leases) {
            if current_record(&cut, record, self.principal.as_str())? != expected {
                return Err(invalid("the exact admitted lease was replaced"));
            }
        }
        Ok(cut)
    }
}

impl ContextAdmissionVerifierV2 for AgentdAuthorityAdmissionSessionV1 {
    fn verifier_digest(&self) -> Digest32 {
        self.digest
    }

    fn verify_record(&self, record: &ContextAdmissionRecordV2) -> bool {
        let Ok(slot) = self.successor.lock() else {
            return false;
        };
        let (expected, observed) = slot.as_ref().map_or(
            (self.initial_frontier, self.initial.observed_unix_ms),
            |(frontier, raw)| (*frontier, raw.observed_unix_ms),
        );
        self.records.contains(record)
            && self
                .current()
                .is_ok_and(|cut| cut.frontier == expected && cut.observed_unix_ms >= observed)
    }

    fn verify_snapshot(&self, raw: &ContextAdmissionSnapshotV2) -> bool {
        let Ok(slot) = self.successor.lock() else {
            return false;
        };
        let expected = if raw == &self.initial {
            self.initial_frontier
        } else if let Some((frontier, snapshot)) = slot.as_ref() {
            if raw != snapshot {
                return false;
            }
            *frontier
        } else {
            return false;
        };
        self.current().is_ok_and(|cut| {
            cut.frontier == expected && cut.observed_unix_ms >= raw.observed_unix_ms
        })
    }
}

fn snapshot(
    cut: &AuthorityLeaseScopeSnapshotV1,
    record: &ContextAdmissionRecordV2,
    id: StableId,
    predecessor: Option<Digest32>,
) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
    let revoked = cut
        .revocations
        .iter()
        .map(|row| StableId::new(row.revocation.lease_id.clone()).map_err(invalid))
        .collect::<Result<Vec<_>, _>>()?;
    // A revoke advances store_revision inside one authority epoch. Context
    // requires a new revocation epoch whenever its cumulative set changes.
    ContextAdmissionSnapshotV2::new(
        id,
        record.scope_digest,
        record.authority_domain_digest,
        cut.observed_unix_ms,
        cut.frontier.store_revision,
        revoked,
        true,
        predecessor,
    )
    .map_err(invalid)
}

fn current_record<'a>(
    cut: &'a AuthorityLeaseScopeSnapshotV1,
    record: &ContextAdmissionRecordV2,
    principal: &str,
) -> Result<&'a AuthorityLease, AgentdError> {
    let lease = cut
        .leases
        .iter()
        .find(|row| row.lease.lease_id == record.admission_id.as_str())
        .map(|row| &row.lease)
        .ok_or_else(|| invalid("admission lease missing"))?;
    if lease.binding.principal_id != principal
        || record.contains_secret
        || lease.binding.payload_sha256 != *record.record_digest.as_array()
        || lease.issued_at_unix_ms != record.issued_unix_ms
        || lease.expires_at_unix_ms != record.expires_unix_ms
        || record.issued_unix_ms > cut.observed_unix_ms
        || cut.observed_unix_ms >= record.expires_unix_ms
        || cut
            .revocations
            .iter()
            .any(|row| row.revocation.lease_id == lease.lease_id)
    {
        return Err(invalid(
            "exact record is unissued, revoked, expired or replaced",
        ));
    }
    Ok(lease)
}

fn reader_identity(
    owner_id: &str,
    principal: &StableId,
    scope_digest: Digest32,
    authority_domain_digest: Digest32,
    authority_epoch: u64,
) -> Digest32 {
    let mut identity = b"hepta.agentd.context-authority-reader.v1\0".to_vec();
    identity.extend_from_slice(&(owner_id.len() as u64).to_le_bytes());
    identity.extend_from_slice(owner_id.as_bytes());
    identity.extend_from_slice(&(principal.as_str().len() as u64).to_le_bytes());
    identity.extend_from_slice(principal.as_str().as_bytes());
    identity.extend_from_slice(scope_digest.as_array());
    identity.extend_from_slice(authority_domain_digest.as_array());
    identity.extend_from_slice(&authority_epoch.to_le_bytes());
    Digest32::of_bytes(&identity)
}

fn invalid(detail: impl std::fmt::Display) -> AgentdError {
    AgentdError::Protocol(format!("Context authority admission: {detail}"))
}

#[cfg(test)]
#[path = "generation_memory_authority_tests.rs"]
mod tests;
