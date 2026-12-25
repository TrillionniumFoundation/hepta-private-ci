// Explicit host-owned assembly for the canonical invocation; no runtime installation.
use std::sync::Arc;

use codex_hepta_context_compiler::CompilationRequest;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence_eval::EvaluationRequest;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_ndu::ContributionSet;
use codex_hepta_ndu::EvaluationPolicyV1;
use codex_hepta_ndu::ScalarizationProfile;
use codex_hepta_ndu::UtilityProfile;
use codex_hepta_neuron::SparseCheckpoint;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::SparseTick;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;
use codex_hepta_prompt_optimizer::OptimizationRequest;
use codex_hepta_types::Digest32;

use super::AgentdIntelligenceInvocationProviderV1;
use super::AgentdIntelligenceInvocationV1;
use super::AgentdIntuitionProductInvocationV1;
use super::validate_request_identity;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceOwnerInputsV1;
use crate::AgentdSignedEvaluationV1;

type RequestOwnerV1 = dyn Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<CanonicalIntelligenceRunRequestV1, AgentdError>
    + Send
    + Sync;
type ObjectiveOwnerV1 = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
    ) -> Result<
        (
            ObjectiveSourceEnvelopeV1,
            ObjectiveAdmissionProfileV1,
            ObjectiveAdmissionContextV1,
        ),
        AgentdError,
    > + Send
    + Sync;
type UtilityOwnerV1 = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
    ) -> Result<
        (
            ContributionSet,
            UtilityProfile,
            Option<ScalarizationProfile>,
            EvaluationPolicyV1,
        ),
        AgentdError,
    > + Send
    + Sync;
type NeuronOwnerV1 = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
    ) -> Result<(SparseConfig, SparseTick, Option<SparseCheckpoint>), AgentdError>
    + Send
    + Sync;
type PromptOwnerV1 = dyn Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<OptimizationRequest, AgentdError>
    + Send
    + Sync;
type IntuitionOwnerV1 = dyn Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<BoundIntuitionOwnerInputs, AgentdError>
    + Send
    + Sync;
type ContextOwnerV1 = dyn Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<CompilationRequest, AgentdError>
    + Send
    + Sync;
type EvaluationOwnerV1 = dyn Fn(
        &AgentdIdentity,
        &RunStartRecordV1,
    ) -> Result<(EvaluationRequest, Option<AgentdSignedEvaluationV1>), AgentdError>
    + Send
    + Sync;

type BoundIntuitionOwnerInputs = (
    CalibratedDecisionRequestV1,
    Option<AgentdIntuitionProductInvocationV1>,
);

impl AgentdIntelligenceInvocationV1 {
    /// Construct the normal product provider from seven independently owned
    /// input readers plus the immutable canonical request owner.
    ///
    /// The closures are installed by the trusted host at daemon composition
    /// time. Request bytes cannot replace them, and every ObjectiveStart causes
    /// all owners to be read again against the same durable RunStart record.
    /// The intuition owner supplies product evidence when required by the
    /// serving profile. This builder does not grant authority or install itself.
    #[allow(clippy::too_many_arguments)]
    pub fn authoritative_provider<R, O, U, N, P, I, C, E>(
        request_owner: R,
        objective_owner: O,
        utility_owner: U,
        neuron_owner: N,
        prompt_owner: P,
        intuition_owner: I,
        context_owner: C,
        evaluation_owner: E,
    ) -> Arc<dyn AgentdIntelligenceInvocationProviderV1>
    where
        R: Fn(
                &AgentdIdentity,
                &RunStartRecordV1,
            ) -> Result<CanonicalIntelligenceRunRequestV1, AgentdError>
            + Send
            + Sync
            + 'static,
        O: Fn(
                &AgentdIdentity,
                &RunStartRecordV1,
            ) -> Result<
                (
                    ObjectiveSourceEnvelopeV1,
                    ObjectiveAdmissionProfileV1,
                    ObjectiveAdmissionContextV1,
                ),
                AgentdError,
            > + Send
            + Sync
            + 'static,
        U: Fn(
                &AgentdIdentity,
                &RunStartRecordV1,
            ) -> Result<
                (
                    ContributionSet,
                    UtilityProfile,
                    Option<ScalarizationProfile>,
                    EvaluationPolicyV1,
                ),
                AgentdError,
            > + Send
            + Sync
            + 'static,
        N: Fn(
                &AgentdIdentity,
                &RunStartRecordV1,
            )
                -> Result<(SparseConfig, SparseTick, Option<SparseCheckpoint>), AgentdError>
            + Send
            + Sync
            + 'static,
        P: Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<OptimizationRequest, AgentdError>
            + Send
            + Sync
            + 'static,
        I: Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<BoundIntuitionOwnerInputs, AgentdError>
            + Send
            + Sync
            + 'static,
        C: Fn(&AgentdIdentity, &RunStartRecordV1) -> Result<CompilationRequest, AgentdError>
            + Send
            + Sync
            + 'static,
        E: Fn(
                &AgentdIdentity,
                &RunStartRecordV1,
            )
                -> Result<(EvaluationRequest, Option<AgentdSignedEvaluationV1>), AgentdError>
            + Send
            + Sync
            + 'static,
    {
        Arc::new(AuthoritativeInvocationProviderV1 {
            request_owner: Box::new(request_owner),
            objective_owner: Box::new(objective_owner),
            utility_owner: Box::new(utility_owner),
            neuron_owner: Box::new(neuron_owner),
            prompt_owner: Box::new(prompt_owner),
            intuition_owner: Box::new(intuition_owner),
            context_owner: Box::new(context_owner),
            evaluation_owner: Box::new(evaluation_owner),
        })
    }

    /// Bind the original run's selected configuration and admission horizon.
    /// This digest is an identity, not authentication or selection authority.
    pub fn configuration_digest(record: &RunStartRecordV1) -> Digest32 {
        let snapshot = &record.snapshot;
        let run = snapshot.run_id.as_str().as_bytes();
        Digest32::of_parts(&[
            b"hepta.agentd.run-start-configuration.v1\0",
            &(run.len() as u64).to_be_bytes(),
            run,
            snapshot.objective_digest.as_array(),
            snapshot.hard_constraint_digest.as_array(),
            snapshot.preference_state_digest.as_array(),
            snapshot.model_tuple_digest.as_array(),
            snapshot.prompt_registry_digest.as_array(),
            snapshot.artifact_set_digest.as_array(),
            record.runtime_body_digest.as_array(),
            record.objective_function_v1_digest.as_array(),
            record.admission.profile_digest.as_array(),
            record.admission.admitted_source_digest.as_array(),
            record.authentication.signed_body_digest.as_array(),
            snapshot.fence_digest.as_array(),
            &snapshot.authority_epoch.to_be_bytes(),
            &snapshot.generation.to_be_bytes(),
            &record.admission.deadline_unix_micros.to_be_bytes(),
            &record.authentication.expires_at_ms.to_be_bytes(),
        ])
    }
}

struct AuthoritativeInvocationProviderV1 {
    request_owner: Box<RequestOwnerV1>,
    objective_owner: Box<ObjectiveOwnerV1>,
    utility_owner: Box<UtilityOwnerV1>,
    neuron_owner: Box<NeuronOwnerV1>,
    prompt_owner: Box<PromptOwnerV1>,
    intuition_owner: Box<IntuitionOwnerV1>,
    context_owner: Box<ContextOwnerV1>,
    evaluation_owner: Box<EvaluationOwnerV1>,
}

impl AgentdIntelligenceInvocationProviderV1 for AuthoritativeInvocationProviderV1 {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let request = (self.request_owner)(identity, record)?;
        validate_request_identity(&request, identity, record)?;
        if request.snapshot.configuration_digest()
            != AgentdIntelligenceInvocationV1::configuration_digest(record)
        {
            return Err(AgentdError::Invalid(
                "canonical intelligence configuration does not match the durable RunStart"
                    .to_string(),
            ));
        }
        let (objective_envelope, objective_profile, objective_context) =
            (self.objective_owner)(identity, record)?;
        let (utility_contributions, utility_profile, utility_scalarization, utility_policy) =
            (self.utility_owner)(identity, record)?;
        let (neural_config, neural_tick, neural_previous) = (self.neuron_owner)(identity, record)?;
        let prompt_request = (self.prompt_owner)(identity, record)?;
        let (intuition_request, intuition_product) = (self.intuition_owner)(identity, record)?;
        let context_request = (self.context_owner)(identity, record)?;
        let (evaluation_request, signed_evaluation) = (self.evaluation_owner)(identity, record)?;
        let invocation = AgentdIntelligenceInvocationV1 {
            request,
            intuition_product,
            inputs: AgentdIntelligenceOwnerInputsV1 {
                objective_envelope,
                objective_profile,
                objective_context,
                utility_contributions,
                utility_profile,
                utility_scalarization,
                utility_policy,
                neural_config,
                neural_tick,
                neural_previous,
                prompt_request,
                intuition_request,
                context_request,
                evaluation_request,
                signed_evaluation,
            },
        };
        let inputs = &invocation.inputs;
        if inputs.neural_tick.body_digest != record.runtime_body_digest
            || inputs.prompt_request.registry_snapshot_digest
                != record.snapshot.prompt_registry_digest
            || inputs.objective_envelope.intent_digest != record.admission.intent_digest
            || inputs.objective_context.selected_profile_digest != record.admission.profile_digest
            || inputs.objective_profile.digest().ok() != Some(record.admission.profile_digest)
            || !matches!(
                &inputs.objective_context.source_authentication,
                ObjectiveSourceAuthenticationV1::AuthorizedAdapter { source_identity, source_digest }
                    if source_identity == &record.authentication.issuer_id
                        && source_digest == &record.admission.supplied_source_digest
            )
        {
            return Err(AgentdError::Invalid(
                "canonical intelligence owner inputs do not match the durable RunStart".to_string(),
            ));
        }
        invocation.validate(identity, record)?;
        Ok(invocation)
    }
}

#[cfg(test)]
mod tests {
    use codex_hepta_contracts::AgentId;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
    use codex_hepta_paths::HeptaFleetRoot;

    use super::*;

    #[test]
    fn unavailable_request_owner_does_not_contact_other_owners() {
        let temp = tempfile::tempdir().expect("temporary host fixture");
        let root = temp.path().canonicalize().expect("fixture absolute path");
        let fleet_root = root.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_root.clone()).expect("fixture fleet");
        let agent_id =
            AgentId::parse("00000000-0000-4000-8000-000000000032").expect("fixture Agent");
        let layout = fleet.layout().agent(&agent_id);
        let identity = AgentdIdentity {
            agent_id,
            spawn_generation: 2,
            home_root: layout.home_root().to_owned(),
            run_root: layout.run_root().to_owned(),
            fleet_root,
            workspace: root.join("work"),
            control_socket: root.join("control.sock"),
            app_server_socket: root.join("app.sock"),
            resources: ResourceBudget::local_default(),
            layout,
        };
        let record = crate::objective_runtime::test_run_start_record(
            "run.owner.unavailable",
            1,
            RunStartObjectiveDispositionV1::Compiled,
        );
        let provider = AgentdIntelligenceInvocationV1::authoritative_provider(
            |_, _| {
                Err(AgentdError::Invalid(
                    "request owner unavailable".to_string(),
                ))
            },
            unexpected_owner,
            unexpected_owner,
            unexpected_owner,
            unexpected_owner,
            unexpected_owner,
            unexpected_owner,
            unexpected_owner,
        );
        assert!(matches!(
            provider.build(&identity, &record),
            Err(AgentdError::Invalid(reason)) if reason == "request owner unavailable"
        ));
    }

    fn unexpected_owner<T>(_: &AgentdIdentity, _: &RunStartRecordV1) -> Result<T, AgentdError> {
        panic!("an unavailable request owner must stop assembly");
    }
}
