//! Opt-in numerical gate over the existing signed parameter-proposal source.
//! It creates no owner facts, signatures, evaluations, proposals or model writes.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_intelligence::ParameterPlasticityProductErrorV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::plasticity_admission_signing_payload_v1;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::verify_signed_role_separation;
use codex_hepta_plasticity::ParameterGeneratorErrorV3;
use codex_hepta_plasticity::ParameterGeneratorProfileV3;
use codex_hepta_plasticity::generate_parameter_candidates_v3;
use codex_hepta_plasticity::generator_coverage_signing_payload_v1;
use codex_hepta_plasticity::parameter_generator_signing_payload_v3;
use codex_hepta_plasticity::verify_generated_parameter_candidates_v3;
use codex_hepta_types::Digest32;

use crate::AgentdPlasticityAdmissionInputV1;
use crate::AgentdPlasticityHostErrorV1;
use crate::PlasticityOwnerEvidencePolicyV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::resolve_agentd_plasticity_admission_v1;

#[path = "native_generator_transport.rs"]
mod transport;
pub use transport::NativeGeneratorConfigV1;
pub use transport::NativeGeneratorTimeUnitV1;
pub use transport::PrivateNativeGeneratorV1;

#[derive(Debug)]
pub enum NativeGeneratorErrorV1 {
    Configuration(&'static str),
    Io(std::io::ErrorKind),
    Generator(ParameterGeneratorErrorV3),
    Admission(AgentdPlasticityHostErrorV1),
    Evidence(ParameterPlasticityProductErrorV1),
    Observation(&'static str),
    Unresolved,
    BudgetExceeded,
    WorkerUnavailable,
}

impl fmt::Display for NativeGeneratorErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for NativeGeneratorErrorV1 {}
impl From<std::io::Error> for NativeGeneratorErrorV1 {
    fn from(value: std::io::Error) -> Self {
        Self::Io(value.kind())
    }
}

pub(super) struct NativeGeneratorPlanV1 {
    binding: Digest32,
    calls: Vec<[i64; 6]>,
    expected: Vec<i64>,
}

impl NativeGeneratorPlanV1 {
    fn from_profile(
        profile: &ParameterGeneratorProfileV3,
        binding: Digest32,
    ) -> Result<Self, NativeGeneratorErrorV1> {
        // The unchanged production function rejects all invalid profiles,
        // including empty-signal policy/context substitutions, before dispatch.
        generate_parameter_candidates_v3(profile.clone())
            .map_err(NativeGeneratorErrorV1::Generator)?;
        if profile
            .signals
            .len()
            .saturating_mul(profile.update_scales.len())
            > 64
        {
            return Err(NativeGeneratorErrorV1::Configuration("native call limit"));
        }
        let mut signals = profile.signals.iter().collect::<Vec<_>>();
        signals.sort_by(|a, b| {
            a.layer_id
                .cmp(&b.layer_id)
                .then_with(|| a.parameter_id.cmp(&b.parameter_id))
        });
        let mut scales = profile.update_scales.clone();
        scales.sort();
        let mut calls = Vec::new();
        let mut expected = Vec::new();
        for scale in scales {
            for signal in &signals {
                let value = signal
                    .eligibility
                    .checked_mul(signal.modulator)
                    .and_then(|v| v.checked_mul(signal.learning_rate))
                    .and_then(|v| v.checked_mul(scale))
                    .and_then(|v| v.clamp(signal.lower_bound, signal.upper_bound))
                    .map_err(|_| {
                        NativeGeneratorErrorV1::Generator(ParameterGeneratorErrorV3::Arithmetic)
                    })?;
                calls.push([
                    signal.eligibility.raw(),
                    signal.modulator.raw(),
                    signal.learning_rate.raw(),
                    scale.raw(),
                    signal.lower_bound.raw(),
                    signal.upper_bound.raw(),
                ]);
                expected.push(value.raw());
            }
        }
        Ok(Self {
            binding,
            calls,
            expected,
        })
    }
}

/// Called only by the existing long-lived owner, with its current stores and
/// trust verifier. Caller-authored labels cannot substitute for a missing owner.
#[allow(clippy::too_many_arguments)]
pub(super) fn prepare_native_generator_v1(
    request: &ParameterPlasticityProductRequestV1,
    artifacts: &ArtifactRegistry,
    ledger: &DurableLedger,
    owners: &dyn PlasticityOwnerEvidenceResolverV1,
    policy: &PlasticityOwnerEvidencePolicyV1,
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
) -> Result<NativeGeneratorPlanV1, NativeGeneratorErrorV1> {
    use NativeGeneratorErrorV1 as E;
    use ParameterPlasticityProductErrorV1 as P;
    verify_generated_parameter_candidates_v3(request.generator_profile.clone(), &request.generated)
        .map_err(E::Generator)?;
    let input = AgentdPlasticityAdmissionInputV1 {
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
    };
    let resolved = resolve_agentd_plasticity_admission_v1(
        &input,
        &request.coverage,
        artifacts,
        ledger,
        owners,
        policy,
        now,
    )
    .map_err(E::Admission)?;
    if resolved != request.admission {
        return Err(E::Admission(AgentdPlasticityHostErrorV1::AdmissionDrift));
    }
    let generator = verifier
        .verify(
            LearningEvidenceRoleV1::Generator,
            &request.generator_attestation,
            &parameter_generator_signing_payload_v3(&request.generated),
            now,
        )
        .map_err(|e| E::Evidence(P::GeneratorEvidence(e)))?;
    let payload = plasticity_admission_signing_payload_v1(&resolved);
    let observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &request.admission_attestation,
            &payload,
            now,
        )
        .map_err(|e| E::Evidence(P::AdmissionEvidence(e)))?;
    let coverage = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &request.coverage_attestation,
            &generator_coverage_signing_payload_v1(&request.coverage),
            now,
        )
        .map_err(|e| E::Evidence(P::CoverageEvidence(e)))?;
    verify_signed_role_separation(&generator, &observer, now)
        .map_err(|e| E::Evidence(P::AdmissionEvidence(e)))?;
    verify_signed_role_separation(&generator, &coverage, now)
        .map_err(|e| E::Evidence(P::CoverageEvidence(e)))?;
    if coverage.principal() != observer.principal()
        || [
            &request.generator_attestation,
            &request.admission_attestation,
            &request.coverage_attestation,
        ]
        .iter()
        .any(|e| e.objective_digest != resolved.objective_digest)
    {
        return Err(E::Evidence(P::Binding("native source trust context")));
    }
    let binding = Digest32::of_parts(&[b"hepta.agentd.native-generator.v1\0", &payload]);
    NativeGeneratorPlanV1::from_profile(&request.generator_profile, binding)
}

#[cfg(test)]
#[path = "native_generator_tests.rs"]
mod tests;
