//! Revalidate daemon admission after potentially blocking owner resolution.
//!
//! The original owner queries and authenticated receipt digests are unchanged.
//! Their validity windows are intersected while the real resolver runs, then
//! checked using one fresh host sample before product authentication or writes.
//! This does not hold independent source locks through proposal persistence.

use std::cell::Cell;

use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::propose_authenticated_parameter_plasticity_v1;

use super::PlasticityRuntimeCallErrorV1;
use super::PlasticityRuntimeClockV1;
use super::PlasticityRuntimeOwnerV1;
use crate::AgentdPlasticityAdmissionInputV1;
use crate::AgentdPlasticityHostErrorV1;
use crate::AgentdState;
use crate::PlasticityOwnerEvidenceErrorV1;
use crate::PlasticityOwnerEvidenceQueryV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::VerifiedPlasticityOwnerEvidenceV1;
use crate::resolve_agentd_plasticity_admission_v1;

struct ObservedOwnerWindows<'a> {
    resolver: &'a dyn PlasticityOwnerEvidenceResolverV1,
    intersection: Cell<Option<(u64, u64)>>,
}

impl PlasticityOwnerEvidenceResolverV1 for ObservedOwnerWindows<'_> {
    fn resolve(
        &self,
        query: &PlasticityOwnerEvidenceQueryV1,
    ) -> Result<VerifiedPlasticityOwnerEvidenceV1, PlasticityOwnerEvidenceErrorV1> {
        let receipt = self.resolver.resolve(query)?;
        let interval = match self.intersection.get() {
            Some((observed_at, expires_at)) => (
                observed_at.max(receipt.observed_at),
                expires_at.min(receipt.expires_at),
            ),
            None => (receipt.observed_at, receipt.expires_at),
        };
        self.intersection.set(Some(interval));
        Ok(receipt)
    }
}

impl PlasticityRuntimeOwnerV1 {
    pub(super) fn propose_parameter_after_resolution(
        &mut self,
        mut request: ParameterPlasticityProductRequestV1,
        state: &AgentdState,
        clock: &mut PlasticityRuntimeClockV1,
        initial_time: u64,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let observed = ObservedOwnerWindows {
            resolver: self.owner_evidence_resolver.as_ref(),
            intersection: Cell::new(None),
        };
        let resolved = resolve_agentd_plasticity_admission_v1(
            &AgentdPlasticityAdmissionInputV1 {
                baseline_id: request.admission.baseline_id.clone(),
                objective_digest: request.admission.objective_digest,
                generator_profile: request.generator_profile.clone(),
                generated: request.generated.clone(),
                baseline_generation: request.admission.baseline_generation,
                candidate_generation: request.admission.candidate_generation,
                dataset_digest: request.admission.dataset_digest,
                update_rule_digest: request.admission.update_rule_digest,
                modulator_digest: request.admission.modulator_digest,
                modulator_broadcast_digest: request.admission.modulator_broadcast_digest,
                eligibility_digest: request.admission.eligibility_digest,
            },
            &request.coverage,
            &self.artifacts,
            &self.ledger,
            &observed,
            &self.owner_evidence_policy,
            initial_time,
        )
        .map_err(PlasticityRuntimeCallErrorV1::Parameter)?;
        if resolved != request.admission {
            return Err(PlasticityRuntimeCallErrorV1::Parameter(
                AgentdPlasticityHostErrorV1::AdmissionDrift,
            ));
        }

        let ready = state.plasticity_admission_ready().map_err(|error| {
            tracing::warn!(error = %error, "plasticity post-resolution readiness unavailable");
            PlasticityRuntimeCallErrorV1::Unavailable
        })?;
        if !ready {
            return Err(PlasticityRuntimeCallErrorV1::Unavailable);
        }
        let current_time = clock.sample()?;
        let Some((observed_at, expires_at)) = observed.intersection.get() else {
            return Err(PlasticityRuntimeCallErrorV1::Parameter(
                AgentdPlasticityHostErrorV1::OwnerEvidence(
                    PlasticityOwnerEvidenceErrorV1::InvalidReceipt,
                ),
            ));
        };
        // A backward host-clock step cannot revive a request that waited for
        // owner locks. Neither the request nor any receipt time is rewritten.
        if current_time < initial_time || current_time < observed_at || current_time > expires_at {
            return Err(PlasticityRuntimeCallErrorV1::Parameter(
                AgentdPlasticityHostErrorV1::OwnerEvidence(PlasticityOwnerEvidenceErrorV1::Stale),
            ));
        }
        request.admission = resolved;
        propose_authenticated_parameter_plasticity_v1(
            request,
            &self.verifier,
            &mut self.parameter_writer,
            &mut self.parameter_anchor_store,
            current_time,
        )
        .map_err(|error| PlasticityRuntimeCallErrorV1::Parameter(error.into()))
    }
}
