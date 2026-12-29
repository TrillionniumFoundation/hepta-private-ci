//! Revalidate daemon admission after potentially blocking owner resolution.
//!
//! The original owner queries and authenticated receipt digests are unchanged.
//! Their validity windows are intersected while the real resolver runs, then
//! checked using one fresh host sample before product authentication or writes.
//! This does not hold independent source locks through proposal persistence.

use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::propose_authenticated_parameter_plasticity_v1;
use tokio_util::sync::CancellationToken;

use super::AdmissionOwnerEvidence;
use super::PlasticityLearningOwnerV1;
use super::PlasticityRuntimeCallErrorV1;
use super::PlasticityRuntimeClockV1;
use super::PlasticityRuntimeOwnerV1;
use crate::AgentdPlasticityAdmissionInputV1;
use crate::AgentdPlasticityHostErrorV1;
use crate::AgentdState;
use crate::PlasticityOwnerEvidenceErrorV1;
use crate::resolve_agentd_plasticity_admission_v1;

impl PlasticityRuntimeOwnerV1 {
    pub(super) fn propose_parameter_after_resolution(
        &mut self,
        mut request: ParameterPlasticityProductRequestV1,
        state: &AgentdState,
        clock: &mut PlasticityRuntimeClockV1,
        initial_time: u64,
        cancellation: &CancellationToken,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let PlasticityLearningOwnerV1::Dedicated(owner) = &self.learning else {
            return Err(PlasticityRuntimeCallErrorV1::Unavailable);
        };
        let observed = AdmissionOwnerEvidence::new(self.owner_evidence_resolver.as_ref());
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
            &owner.ledger,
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
        if !ready || cancellation.is_cancelled() {
            return Err(PlasticityRuntimeCallErrorV1::Unavailable);
        }
        let current_time = clock.sample()?;
        // Rechecking the original windows alone would miss a backwards clock step.
        if current_time < initial_time {
            return Err(PlasticityRuntimeCallErrorV1::Parameter(
                AgentdPlasticityHostErrorV1::OwnerEvidence(PlasticityOwnerEvidenceErrorV1::Stale),
            ));
        }
        observed.require_current(current_time).map_err(|error| {
            PlasticityRuntimeCallErrorV1::Parameter(
                AgentdPlasticityHostErrorV1::OwnerEvidence(error),
            )
        })?;
        request.admission = resolved;
        propose_authenticated_parameter_plasticity_v1(
            request,
            &owner.verifier,
            &mut self.parameter_writer,
            &mut self.parameter_anchor_store,
            current_time,
        )
        .map_err(|error| PlasticityRuntimeCallErrorV1::Parameter(error.into()))
    }
}
