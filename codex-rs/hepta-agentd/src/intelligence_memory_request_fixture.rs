//! Test-only composition of real signed ObjectiveStart inputs and seven owners.
//! The fixture is not a production model/encoder CURRENT implementation.

use std::collections::BTreeMap;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_objective::decode_admission_profile_json_v1;
use codex_hepta_objective::decode_source_envelope_json_v1;
use pretty_assertions::assert_eq;

use super::*;

struct InvocationFixture(Mutex<BTreeMap<String, crate::AgentdIntelligenceInvocationV1>>);

impl crate::AgentdIntelligenceInvocationProviderV1 for InvocationFixture {
    fn build(
        &self,
        published: &crate::AgentdPublishedRunStartV1<'_>,
    ) -> Result<crate::AgentdIntelligenceInvocationV1, crate::AgentdError> {
        let identity = published.identity();
        let record = published.record();
        let invocation = self
            .0
            .lock()
            .map_err(|_| crate::AgentdError::Invalid("fixture owner poisoned".to_string()))?
            .remove(record.snapshot.run_id.as_str())
            .ok_or_else(|| {
                crate::AgentdError::Invalid("fixture invocation unavailable".to_string())
            })?;
        invocation.validate(identity, record)?;
        Ok(invocation)
    }
}

pub(crate) fn memory_request_invocation_fixture(
    identity: &crate::AgentdIdentity,
    profile_bytes: &[u8],
    requests: &[crate::AuthBusObjectiveIngress],
) -> (
    tempfile::TempDir,
    Arc<AgentdIntelligenceProductRunnerV1>,
    Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>,
) {
    let directory = tempfile::tempdir().expect("authority directory");
    let authority_path = directory.path().join("authority.json");
    let now = wall_clock_ms().expect("clock");
    let mut owner_bindings = owner_bindings();
    let evaluator = owner_bindings
        .iter_mut()
        .find(|row| row.owner_id.as_str() == "learning.eval")
        .expect("actual evaluation owner");
    evaluator.key_digest = super::super::evaluation_tests::fixture_evaluator_key_digest();
    evaluator.key_epoch = 1;
    let mut invocations = BTreeMap::new();
    let mut original_trust = None;
    let mut original_trust_digest = None;
    for ingress in requests {
        let mut value = fixture_with_owners(owner_bindings.clone());
        let inputs = &mut value.inputs;
        inputs.objective_profile =
            decode_admission_profile_json_v1(profile_bytes).expect("profile");
        inputs.objective_envelope =
            decode_source_envelope_json_v1(ingress.body.source_envelope_json.as_bytes())
                .expect("the same signed objective source");
        inputs.objective_context = ObjectiveAdmissionContextV1 {
            revision: revision(ingress.body.objective_revision),
            now_unix_micros: now.checked_mul(1000).expect("clock range"),
            selected_profile_digest: inputs.objective_profile.digest().expect("profile digest"),
            source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
                source_identity: id(&ingress.issuer_id),
                source_digest: inputs
                    .objective_envelope
                    .structured_intent
                    .provenance
                    .source_digest,
            },
        };
        let objective = admit_and_compile_objective_v1(
            &inputs.objective_envelope,
            &inputs.objective_profile,
            &inputs.objective_context,
        )
        .expect("actual fixture Objective owner")
        .compile_result
        .expect("compiled objective");
        let objective_digest = objective.objective.semantic_digest;
        value.request.run_id = id(&ingress.body.run_id);
        value.request.snapshot =
            CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
                objective_digest,
                authority_epoch: ingress.body.authority_epoch,
                body_generation: generation(
                    identity
                        .spawn_generation
                        .checked_add(1)
                        .expect("Running generation"),
                ),
                configuration_digest: value.request.snapshot.configuration_digest(),
                revocation_frontier_digest: value.request.snapshot.revocation_frontier_digest(),
                owner_bindings: owner_bindings.clone(),
            })
            .expect("real canonical snapshot");
        value.request.legal_candidates.state_digest = objective_digest;
        inputs.utility_contributions.objective_digest = objective_digest;
        for contribution in &mut inputs.utility_contributions.contributions {
            contribution.objective_digest = objective_digest;
        }
        let utility = evaluate_candidates_with_policy(
            inputs.utility_contributions.clone(),
            inputs.utility_profile.clone(),
            inputs.utility_scalarization.clone(),
            inputs.utility_policy.clone(),
        )
        .expect("actual NDU owner");
        inputs.neural_tick.objective_digest = objective_digest;
        inputs.neural_tick.ndu_digest = utility.evaluation_digest_v2;
        let (_, neural) = sparse_tick(&inputs.neural_config, &inputs.neural_tick, None)
            .expect("actual Neuron owner");
        inputs.prompt_request.objective_digest = objective_digest;
        inputs.intuition_request.objective_digest = objective_digest;
        inputs.intuition_request.decision_id = value.request.run_id.clone();
        inputs.intuition_request.state_digest = neural.checkpoint_after;
        inputs.context_request.objective_digest = objective_digest;
        inputs.context_request.run_snapshot_digest = value.request.snapshot.digest();
        inputs.context_request.compilation_id = id(&format!("context:{}", ingress.body.run_id));
        inputs.context_request.items[0].content_digest =
            digest(&format!("input:{}", ingress.body.run_id));
        inputs.evaluation_request.objective_digest = objective_digest;
        let context = compile(inputs.context_request.clone()).expect("actual ContextCompiler");
        let legal = codex_hepta_intelligence::build_legal_candidates(
            value.request.legal_candidates.clone(),
        )
        .expect("actual candidate set");
        let binding = AgentdEvaluationBindingV1 {
            run_id: value.request.run_id.clone(),
            objective_digest,
            snapshot_digest: value.request.snapshot.digest(),
            context_receipt_digest: context.context_digest,
            candidate_set_digest: legal.candidate_set_digest,
            selected_candidate_id: inputs.evaluation_request.candidate_id.clone(),
        };
        let (trust, signed) = super::super::evaluation_tests::evidence_fixture(&binding, now);
        let trust_digest = trust.verifier().trust_digest();
        if let Some(expected) = original_trust_digest {
            assert_eq!(trust_digest, expected);
        } else {
            original_trust_digest = Some(trust_digest);
            original_trust = Some(trust);
            write_authority_file(
                &authority_path,
                &owner_bindings,
                value.request.snapshot.revocation_frontier_digest(),
            );
        }
        inputs.signed_evaluation = Some(signed);
        assert!(
            invocations
                .insert(
                    ingress.body.run_id.clone(),
                    crate::AgentdIntelligenceInvocationV1 {
                        request: value.request,
                        inputs: value.inputs,
                        intuition_product: None,
                    }
                )
                .is_none()
        );
    }
    let runner = crate::intelligence_authority_test_support::fixture_runner(
        authority_path,
        authority_verifier(),
    )
    .expect("actual seven-owner runner")
    .with_evaluation_trust(original_trust.expect("at least one signed request"))
    .expect("original activated evaluation trust");
    (
        directory,
        Arc::new(runner),
        Arc::new(InvocationFixture(Mutex::new(invocations))),
    )
}
