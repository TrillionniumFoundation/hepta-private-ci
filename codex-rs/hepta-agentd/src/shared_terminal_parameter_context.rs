//! Bounded, process-local retention of the original signed admission inputs.
//! A retained entry is not authority. Every use requires the original anchor,
//! freshly read CURRENT, current owner receipts, live signatures and host time.

use std::collections::VecDeque;

use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::RegistrySnapshotReceipt;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::SharedTerminalRuntimeErrorV1;
use super::validate_request_bounds;

#[path = "shared_terminal_parameter_budget.rs"]
mod budget;
use budget::ContextCharge;

#[path = "shared_terminal_parameter_context_read.rs"]
mod read;

const MAX_CONTEXTS: usize = 32;
const MAX_CONTEXT_BYTES: usize = 2 * 1024 * 1024;
const MAX_CONTEXT_ELEMENTS: usize = 16_384;
// Reserve the backing slot allocation in addition to each conservative entry
// charge. This deliberately overcounts live inline fields rather than hiding
// the preallocated empty slots from the total retained-byte cap.
const CACHE_INLINE_BYTES: usize = MAX_CONTEXTS * std::mem::size_of::<RetainedParameterContextV1>()
    + std::mem::size_of::<ParameterContextCacheV1>();

pub(super) struct RetainedParameterContextV1 {
    request: ParameterPlasticityProductRequestV1,
    baseline: ArtifactManifest,
    current: RegistrySnapshotReceipt,
    current_witness: Digest32,
    artifact_trust: Digest32,
    admitted_at: u64,
    proposal_digest: Digest32,
    charge: ContextCharge,
}

pub(super) struct ParameterContextCacheV1 {
    entries: VecDeque<RetainedParameterContextV1>,
    charge: ContextCharge,
}

impl ParameterContextCacheV1 {
    pub(super) fn new() -> Self {
        Self {
            entries: VecDeque::with_capacity(MAX_CONTEXTS),
            charge: ContextCharge {
                bytes: CACHE_INLINE_BYTES,
                elements: 0,
            },
        }
    }

    pub(super) fn get(
        &self,
        proposal_id: &StableId,
        proposal_digest: Digest32,
    ) -> Option<&RetainedParameterContextV1> {
        self.entries.iter().find(|entry| {
            entry.request.proposal_id == *proposal_id && entry.proposal_digest == proposal_digest
        })
    }

    /// Prepare one bounded clone without inserting or evicting anything. The
    /// original proposal may still proceed if it exceeds this optional cache.
    pub(super) fn prepare(
        &self,
        request: &ParameterPlasticityProductRequestV1,
        baseline: &ArtifactManifest,
        current: &VerifiedCurrentRegistryViewV1,
        now: u64,
    ) -> Result<Option<RetainedParameterContextV1>, SharedTerminalRuntimeErrorV1> {
        validate_request_bounds(request)?;
        self.prepare_exact(
            request,
            baseline,
            current.receipt(),
            current.witness_digest(),
            current.trust_digest(),
            now,
        )
    }

    fn prepare_exact(
        &self,
        request: &ParameterPlasticityProductRequestV1,
        baseline: &ArtifactManifest,
        current: RegistrySnapshotReceipt,
        current_witness: Digest32,
        artifact_trust: Digest32,
        now: u64,
    ) -> Result<Option<RetainedParameterContextV1>, SharedTerminalRuntimeErrorV1> {
        if self.entries.iter().any(|entry| {
            entry.request.proposal_id == request.proposal_id
                && (entry.request != *request
                    || entry.baseline != *baseline
                    || entry.current != current
                    || entry.current_witness != current_witness
                    || entry.artifact_trust != artifact_trust)
        }) {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "parameter proposal identity has a different retained context",
            ));
        }
        let Some(charge) = ContextCharge::request(request) else {
            return Ok(None);
        };
        if charge.bytes.saturating_add(CACHE_INLINE_BYTES) > MAX_CONTEXT_BYTES
            || charge.elements > MAX_CONTEXT_ELEMENTS
        {
            return Ok(None);
        }
        Ok(Some(RetainedParameterContextV1 {
            request: request.clone(),
            baseline: baseline.clone(),
            current,
            current_witness,
            artifact_trust,
            admitted_at: now,
            proposal_digest: Digest32::ZERO,
            charge,
        }))
    }

    /// Called only after the original append AND independent anchor succeeded.
    /// Failure or over-budget preparation leaves every existing entry intact.
    pub(super) fn retain_after_commit(
        &mut self,
        prepared: Option<RetainedParameterContextV1>,
        proposal_digest: Digest32,
    ) {
        let Some(mut entry) = prepared else {
            return;
        };
        if proposal_digest.is_zero() {
            return;
        }
        entry.proposal_digest = proposal_digest;
        if let Some(index) = self
            .entries
            .iter()
            .position(|prior| prior.request.proposal_id == entry.request.proposal_id)
            && let Some(prior) = self.entries.remove(index)
        {
            self.charge.bytes -= prior.charge.bytes;
            self.charge.elements -= prior.charge.elements;
        }
        while self.entries.len() >= MAX_CONTEXTS
            || self.charge.bytes + entry.charge.bytes > MAX_CONTEXT_BYTES
            || self.charge.elements + entry.charge.elements > MAX_CONTEXT_ELEMENTS
        {
            let Some(prior) = self.entries.pop_front() else {
                break;
            };
            self.charge.bytes -= prior.charge.bytes;
            self.charge.elements -= prior.charge.elements;
        }
        self.charge.bytes += entry.charge.bytes;
        self.charge.elements += entry.charge.elements;
        self.entries.push_back(entry);
    }
}

#[cfg(test)]
#[path = "shared_terminal_parameter_context_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "shared_terminal_parameter_native_tests.rs"]
mod native_tests;
