//! Sealed Memory bytes paired with the original label owner. These reads do
//! not classify again, issue leases, refresh Memory or authorize a delivery.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::Weak;

use codex_hepta_context_compiler::ContextRoleV2;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdMemoryContextAdmissionV1;
use crate::ObjectiveMemoryCandidatesV1;

use super::super::AgentdOwnedMemoryCandidatesV1;
use super::super::context::owned_copy;
use super::AgentdMemoryClassificationOwnerV1;
use super::AgentdMemoryClassificationRecordV1;
use super::AgentdMemoryClassificationV1;
use super::current_record;
use super::invalid;

/// The original complete observation and selected labels, never a portable
/// grant. Original physical Memory/current-cut and final-use checks remain
/// required; independent owners are not made atomic by these read callbacks.
pub struct AgentdMemoryClassificationObservationV1 {
    memory: AgentdOwnedMemoryCandidatesV1,
    owner: Weak<AgentdMemoryClassificationOwnerV1>,
    records: Vec<AgentdMemoryClassificationRecordV1>,
    leases: Vec<AuthorityLease>,
    observed_unix_ms: u64,
    minimum_revision: u64,
    deadline_unix_ms: u64,
}

impl AgentdOwnedMemoryCandidatesV1 {
    pub fn observe_classifications(
        &self,
        owner: &Arc<AgentdMemoryClassificationOwnerV1>,
    ) -> Result<AgentdMemoryClassificationObservationV1, AgentdError> {
        let principal = self.source.require_admission_memory(self)?;
        if owner.principal != principal || self.response.candidates.is_empty() {
            return Err(invalid(
                "classification principal differs or Memory selection is empty",
            ));
        }
        let memory_time = u64::try_from(self.response.observed_at_unix_seconds)
            .ok()
            .and_then(|value| value.checked_mul(1_000))
            .ok_or_else(|| invalid("the original Memory observation time is invalid"))?;
        let pinned: BTreeMap<_, _> = owner
            .records
            .iter()
            .zip(&owner.leases)
            .map(|(record, lease)| (record.binding.memory_id.as_str(), (record, lease)))
            .collect();
        let mut selected = BTreeSet::new();
        let mut records = Vec::with_capacity(self.response.candidates.len());
        let mut leases = Vec::with_capacity(self.response.candidates.len());
        let mut deadline = self.source.admission_deadline_for_memory(self)?;
        // The original Memory owner chooses population and order. Pinned labels
        // are facts for exact rows; their storage order is not selection authority.
        for item in &self.response.candidates {
            let (record, lease) = pinned
                .get(item.memory_id.as_str())
                .copied()
                .ok_or_else(|| invalid("the selected Memory row has no original pinned label"))?;
            let content = Digest32::of_bytes(item.content.as_bytes());
            if !selected.insert(item.memory_id.as_str())
                || record.binding.classification != AgentdMemoryClassificationV1::ContextEligible
                || record.binding.memory_id.as_str() != item.memory_id.as_str()
                || record.binding.memory_revision != item.revision
                || record.binding.content_digest != content
                || content.to_string() != item.content_sha256
                || record.binding.principal != principal
            {
                return Err(invalid(
                    "label is missing, secret, unknown or differs from exact Memory bytes",
                ));
            }
            deadline = deadline.min(record.expires_unix_ms);
            records.push(record.clone());
            leases.push(lease.clone());
        }
        let cut = owner.current_selected(&records, &leases)?;
        if cut.observed_unix_ms < memory_time {
            return Err(invalid(
                "classification clock precedes the original Memory read",
            ));
        }
        if cut.observed_unix_ms >= deadline {
            return Err(invalid(
                "the original Memory or classification deadline elapsed",
            ));
        }
        self.source.require_admission_memory(self)?;
        Ok(AgentdMemoryClassificationObservationV1 {
            memory: owned_copy(self),
            owner: Arc::downgrade(owner),
            records,
            leases,
            observed_unix_ms: cut.observed_unix_ms,
            minimum_revision: cut.frontier.store_revision,
            deadline_unix_ms: deadline,
        })
    }
}

impl AgentdMemoryClassificationObservationV1 {
    pub fn records(&self) -> &[AgentdMemoryClassificationRecordV1] {
        &self.records
    }

    pub fn original_observation(&self) -> &ObjectiveMemoryCandidatesV1 {
        self.memory.observation()
    }

    pub fn observed_unix_ms(&self) -> u64 {
        self.observed_unix_ms
    }

    pub fn deadline_unix_ms(&self) -> u64 {
        self.deadline_unix_ms
    }

    pub fn require_current(&self) -> Result<(), AgentdError> {
        self.current_time().map(|_| ())
    }

    fn current_time(&self) -> Result<u64, AgentdError> {
        self.memory.source.require_admission_memory(&self.memory)?;
        let owner = self
            .owner
            .upgrade()
            .ok_or_else(|| invalid("the original classification owner retired"))?;
        let cut = owner.current_selected(&self.records, &self.leases)?;
        if cut.frontier.store_revision < self.minimum_revision
            || cut.observed_unix_ms < self.observed_unix_ms
            || cut.observed_unix_ms >= self.deadline_unix_ms
        {
            return Err(invalid(
                "the original label observation or deadline changed",
            ));
        }
        for (record, lease) in self.records.iter().zip(&self.leases) {
            if current_record(&cut, record)? != lease {
                return Err(invalid("a selected classification lease changed"));
            }
        }
        self.memory.source.require_admission_memory(&self.memory)?;
        Ok(cut.observed_unix_ms)
    }

    /// Validate the original unissued/issued plan without creating a new one.
    /// Expected value is separately proved by its calibrated value observation.
    pub fn require_current_admissions(
        &self,
        admissions: &[AgentdMemoryContextAdmissionV1],
    ) -> Result<(), AgentdError> {
        let now = self.current_time()?;
        if admissions.len() != self.records.len() {
            return Err(invalid("Context changed the classified Memory population"));
        }
        let source: Digest32 = self
            .memory
            .response
            .candidate_receipt_digest
            .parse()
            .map_err(invalid)?;
        for (classification, policy) in self.records.iter().zip(admissions) {
            let row = &policy.admission;
            row.validate_shape().map_err(invalid)?;
            if row.contains_secret
                || row.role != ContextRoleV2::UntrustedEvidence
                || row.item_id != classification.binding.memory_id
                || row.content_digest != classification.binding.content_digest
                || row.source_digest != source
                || row.scope_digest != classification.binding.scope_digest
                || row.authority_domain_digest != classification.binding.authority_domain_digest
                || row.issued_unix_ms < self.observed_unix_ms
                || row.issued_unix_ms > now
                || row.expires_unix_ms > self.deadline_unix_ms
            {
                return Err(invalid(
                    "Context differs from the original eligible labels or lifetime",
                ));
            }
        }
        self.require_current()
    }
}
