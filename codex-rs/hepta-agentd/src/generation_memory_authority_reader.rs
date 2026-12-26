//! Stable admission identity before the original Memory read.
//! Only a live signed publication supplies the principal. Binding reads existing
//! issued records once; it cannot issue, renew, revoke or change the namespace.
//! This capability does not admit model/profile/value policy or replace the
//! physical Memory, final-use and delivery checks. No cross-owner fence is held.

use std::sync::OnceLock;

use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextAdmissionSnapshotV2;
use codex_hepta_context_compiler::ContextAdmissionVerifierV2;
use codex_hepta_context_compiler::VerifiedAdmissionSnapshotV2;
use codex_hepta_contracts::authority_lease::AuthorityLeaseScopeV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseVerifier;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdInitialMemorySourceV1;
use crate::AgentdOwnedMemoryCandidatesV1;

use super::AgentdAuthorityAdmissionSessionV1;
use super::invalid;
use super::reader_identity;

/// One attempt's pre-read identity and one actual material binding. A new
/// attempt needs its own reader; this is not a reusable ambient/latest owner.
pub struct AgentdAuthorityAdmissionReaderV1 {
    source: AgentdInitialMemorySourceV1,
    verifier: AuthorityLeaseVerifier,
    principal: StableId,
    authority_epoch: u64,
    scope_digest: Digest32,
    authority_domain_digest: Digest32,
    digest: Digest32,
    bound: OnceLock<AgentdAuthorityAdmissionSessionV1>,
}

impl AgentdAuthorityAdmissionReaderV1 {
    /// The caller retains the original policy's scope/domain. Reading a complete
    /// namespace here grants no use permission and produces no empty snapshot.
    pub fn for_source(
        verifier: AuthorityLeaseVerifier,
        authority_epoch: u64,
        source: &AgentdInitialMemorySourceV1,
        scope_digest: Digest32,
        authority_domain_digest: Digest32,
    ) -> Result<Self, AgentdError> {
        if authority_epoch == 0 || scope_digest.is_zero() || authority_domain_digest.is_zero() {
            return Err(invalid("invalid original admission namespace"));
        }
        let principal = source.current_admission_principal()?;
        let scope = AuthorityLeaseScopeV1 {
            operation_class: "context-admission-v2".into(),
            destination_id: authority_domain_digest.to_string(),
            scope_sha256: *scope_digest.as_array(),
        };
        let cut = verifier.read_scope_snapshot(&scope).map_err(invalid)?;
        if cut.frontier.authority_epoch != authority_epoch
            || source.current_admission_principal()? != principal
        {
            return Err(invalid(
                "original authority epoch or publication principal changed",
            ));
        }
        let digest = reader_identity(
            &cut.owner_id,
            &principal,
            scope_digest,
            authority_domain_digest,
            authority_epoch,
        );
        Ok(Self {
            source: source.clone(),
            verifier,
            principal,
            authority_epoch,
            scope_digest,
            authority_domain_digest,
            digest,
            bound: OnceLock::new(),
        })
    }

    /// Call after explicit issuance, using the exact sealed read. This changes
    /// only this read capability's private once slot; the authority owner is read.
    pub fn bind_memory(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        records: Vec<ContextAdmissionRecordV2>,
        initial_id: StableId,
        successor_id: StableId,
    ) -> Result<(), AgentdError> {
        if self.bound.get().is_some() {
            return Err(invalid(
                "the admission reader already has its one material binding",
            ));
        }
        if self.source.require_admission_memory(memory)? != self.principal
            || records.is_empty()
            || records.len() != memory.observation().candidates.len()
            || records.iter().any(|record| {
                record.scope_digest != self.scope_digest
                    || record.authority_domain_digest != self.authority_domain_digest
            })
        {
            return Err(invalid(
                "the original source, principal or admission namespace differs",
            ));
        }
        let session = AgentdAuthorityAdmissionSessionV1::open_for_memory(
            self.verifier.clone(),
            self.authority_epoch,
            memory,
            records,
            initial_id,
            successor_id,
        )?;
        if session.verifier_digest() != self.digest
            || self.source.require_admission_memory(memory)? != self.principal
        {
            return Err(invalid(
                "the pre-read admission identity changed during binding",
            ));
        }
        self.bound
            .set(session)
            .map_err(|_| invalid("another caller already bound this admission reader"))
    }

    pub fn initial_snapshot(&self) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
        let raw = self.current_session()?.initial_snapshot()?;
        self.require_source()?;
        Ok(raw)
    }

    pub fn current_successor(
        &self,
        predecessor: &VerifiedAdmissionSnapshotV2,
    ) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
        let raw = self.current_session()?.current_successor(predecessor)?;
        self.require_source()?;
        Ok(raw)
    }

    fn require_source(&self) -> Result<(), AgentdError> {
        if self.source.current_admission_principal()? != self.principal {
            return Err(invalid("the original live admission principal changed"));
        }
        Ok(())
    }

    fn current_session(&self) -> Result<&AgentdAuthorityAdmissionSessionV1, AgentdError> {
        self.require_source()?;
        self.bound
            .get()
            .ok_or_else(|| invalid("the admission reader has no material binding"))
    }
}

impl ContextAdmissionVerifierV2 for AgentdAuthorityAdmissionReaderV1 {
    fn verifier_digest(&self) -> Digest32 {
        self.digest
    }

    fn verify_record(&self, record: &ContextAdmissionRecordV2) -> bool {
        self.current_session()
            .is_ok_and(|session| session.verify_record(record))
            && self.require_source().is_ok()
    }

    fn verify_snapshot(&self, snapshot: &ContextAdmissionSnapshotV2) -> bool {
        self.current_session()
            .is_ok_and(|session| session.verify_snapshot(snapshot))
            && self.require_source().is_ok()
    }
}
