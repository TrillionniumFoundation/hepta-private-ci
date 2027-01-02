//! Real NDU owner and MemoryCell composition; all policies are explicit fixtures.

#[path = "intelligence_ndu_value_tests.rs"]
mod candidate_value_tests;

use super::*;

use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_ndu::NduAuthenticatedOwnerV1;
use codex_hepta_ndu::NduOwnerContextV1;
use codex_hepta_ndu::NduOwnerError;
use codex_hepta_ndu::NduProductionPolicyV1;
use pretty_assertions::assert_eq;

fn ndu_owner(
    value: &Fixture,
) -> (
    NduAuthenticatedOwnerV1,
    tempfile::TempDir,
    tempfile::TempDir,
) {
    let store = tempfile::tempdir().expect("NDU store");
    let authority = tempfile::tempdir().expect("NDU authority");
    for directory in [&store, &authority] {
        std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))
            .expect("private fixture owner directory");
    }
    let key = SigningKey::from_bytes(&[83; 32]);
    let final_use = FinalUseAuthority::open_state_dir(
        authority.path(),
        "ndu-fixture".to_string(),
        key.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .expect("original final-use owner");
    let binding = value
        .request
        .snapshot
        .binding("utility.ndu")
        .expect("frozen owner");
    let owner = NduAuthenticatedOwnerV1::open(
        store.path(),
        final_use,
        NduOwnerContextV1 {
            principal_id: id("agent.product"),
            owner_id: binding.owner_id.clone(),
            host_generation: binding.generation.get(),
            principal_scope_digest: digest("principal-scope"),
            fence_digest: digest("fixture.ndu.fence"),
            revocation_frontier_digest: value.request.snapshot.revocation_frontier_digest(),
        },
        NduProductionPolicyV1 {
            utility_profile: value.inputs.utility_profile.clone(),
            evaluation_policy: value.inputs.utility_policy.clone(),
            scalarization: value.inputs.utility_scalarization.clone(),
        },
    )
    .expect("actual original NDU owner");
    (owner, store, authority)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_memory_uses_live_ndu_owner_policy_and_actual_model_receipts() {
    let (value, trust) = signed::signed_fixture();
    let (ndu, _store, _authority) = ndu_owner(&value);
    let expected = ndu
        .evaluate(value.inputs.utility_contributions.clone())
        .expect("original NDU");
    let current = AgentdCurrentNduEvaluationV1::evaluate(
        &ndu,
        &value.request,
        value.inputs.utility_contributions.clone(),
        deadline(&value.request),
    )
    .expect("real current owner evaluation");
    assert_eq!(current.receipt().expect("live actual receipt"), &expected);
    let (mut files, mut neuron) =
        ModelFixture::create(&value.request, CalibrationFixture::InDomain);
    let input = files.input(
        &value.request,
        expected.evaluation_digest_v2,
        /*sequence*/ 1,
        Digest32::ZERO,
    );
    let output = neuron
        .tick_for_canonical(&value.request, input)
        .expect("actual model tick");
    let before = files.snapshot();
    let temp = tempfile::tempdir().expect("current authority directory");
    let authority = temp.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        crate::intelligence_authority_test_support::fixture_runner(authority, authority_verifier())
            .expect("runner")
            .with_evaluation_trust(trust)
            .expect("explicit fixture evaluator trust");
    let mut inputs = memory_inputs(
        value.inputs,
        neuron.canonical_source(),
        output.tick.checkpoint_after,
    );
    inputs.utility = AgentdMemoryUtilityInputsV1::CurrentOwner(current);
    let coordinator = product_test_coordinator();
    let result = runner
        .prepare_memory_for_composition(coordinator.composition(), value.request, inputs)
        .await
        .expect("actual NDU and Neuron owner composition");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = result else {
        panic!("complete fixture must prepare");
    };
    assert_eq!(
        prepared.envelope.utility_receipt_digest,
        expected.evaluation_digest_v2
    );
    assert_eq!(
        prepared.envelope.neural_receipt_digest,
        output.tick.checkpoint_after
    );
    assert_eq!(prepared.envelope.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        files.snapshot(),
        before,
        "readback performs no second model tick"
    );
    files.close_probes();
    drop(neuron);
    drop(ndu);
}

#[test]
fn current_ndu_evaluation_binds_run_candidates_owner_generation_and_deadline() {
    let (value, _) = signed::signed_fixture();
    let (ndu, _store, _authority) = ndu_owner(&value);
    let expires = deadline(&value.request);
    let make = || {
        AgentdCurrentNduEvaluationV1::evaluate(
            &ndu,
            &value.request,
            value.inputs.utility_contributions.clone(),
            expires,
        )
        .expect("real owner evaluation")
    };
    let legal =
        codex_hepta_intelligence::build_legal_candidates(value.request.legal_candidates.clone())
            .expect("original legal set");
    let input = CanonicalPortInputV1 {
        run_id: value.request.run_id.clone(),
        snapshot_digest: value.request.snapshot.digest(),
        objective_digest: value.request.snapshot.objective_digest(),
        candidate_set_digest: legal.candidate_set_digest,
        predecessor_digest: value.request.snapshot.objective_digest(),
        budget_micros: value.request.budget.utility_micros,
        stage: CanonicalStageV1::UtilityEvaluated,
    };
    let mut changed = input.clone();
    changed.run_id = id("other.run");
    assert!(matches!(
        make().observe(&changed, expires),
        Err(AgentdNduOwnerErrorV1::RunBinding)
    ));
    let mut changed = input.clone();
    changed.snapshot_digest = digest("other.snapshot");
    assert!(matches!(
        make().observe(&changed, expires),
        Err(AgentdNduOwnerErrorV1::RunBinding)
    ));
    let mut changed = input.clone();
    changed.candidate_set_digest = digest("other.candidate.set");
    assert!(matches!(
        make().observe(&changed, expires),
        Err(AgentdNduOwnerErrorV1::RunBinding)
    ));
    let mut changed = input.clone();
    changed.budget_micros = 0;
    assert!(matches!(
        make().observe(&changed, expires),
        Err(AgentdNduOwnerErrorV1::Budget)
    ));
    assert!(matches!(
        make().observe(&input, /*deadline_ms*/ 1),
        Err(AgentdNduOwnerErrorV1::Deadline)
    ));
    let mut missing = value.inputs.utility_contributions.clone();
    missing.contributions.pop();
    assert!(matches!(
        AgentdCurrentNduEvaluationV1::evaluate(&ndu, &value.request, missing, expires),
        Err(AgentdNduOwnerErrorV1::CandidateSet)
    ));
    let mut changed_owners = value.owners.clone();
    let binding = changed_owners
        .iter_mut()
        .find(|owner| owner.owner_id == id("utility.ndu"))
        .expect("NDU binding");
    binding.generation = generation(binding.generation.get() + 1);
    let other = fixture_with_owners(changed_owners);
    assert!(matches!(
        AgentdCurrentNduEvaluationV1::evaluate(
            &ndu,
            &other.request,
            other.inputs.utility_contributions.clone(),
            expires,
        ),
        Err(AgentdNduOwnerErrorV1::RunBinding)
    ));
    let current = make();
    drop(ndu);
    assert!(matches!(
        current.receipt(),
        Err(AgentdNduOwnerErrorV1::Owner(NduOwnerError::InvalidContext(
            "evaluation owner retired"
        )))
    ));
}

#[tokio::test(flavor = "current_thread")]
async fn final_handoff_rechecks_ndu_retirement_after_the_blocking_neuron_fence() {
    let (mut value, trust) = signed::signed_fixture();
    value.request.budget = CanonicalBudgetV1 {
        total_micros: 7_000_000,
        objective_micros: 1_000_000,
        utility_micros: 1_000_000,
        neural_micros: 1_000_000,
        prompt_micros: 1_000_000,
        intuition_micros: 1_000_000,
        context_micros: 1_000_000,
        evaluation_micros: 1_000_000,
    };
    let (ndu, _store, _authority) = ndu_owner(&value);
    let current = AgentdCurrentNduEvaluationV1::evaluate(
        &ndu,
        &value.request,
        value.inputs.utility_contributions.clone(),
        deadline(&value.request),
    )
    .expect("actual owner evaluation");
    let digest = current.receipt().expect("live owner").evaluation_digest_v2;
    let (mut files, mut neuron) =
        ModelFixture::create(&value.request, CalibrationFixture::InDomain);
    let input = files.input(&value.request, digest, /*sequence*/ 1, Digest32::ZERO);
    let output = neuron
        .tick_for_canonical(&value.request, input)
        .expect("actual model tick");
    let temp = tempfile::tempdir().expect("authority directory");
    let authority = temp.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        crate::intelligence_authority_test_support::fixture_runner(authority, authority_verifier())
            .expect("runner")
            .with_evaluation_trust(trust)
            .expect("fixture evaluator trust");
    let mut inputs = memory_inputs(
        value.inputs,
        neuron.canonical_source(),
        output.tick.checkpoint_after,
    );
    inputs.utility = AgentdMemoryUtilityInputsV1::CurrentOwner(current);
    let composition = product_test_coordinator().composition().clone();
    let before = files.snapshot();
    let mut blocked = files.block_second_read();
    let preparation = tokio::spawn(async move {
        runner
            .prepare_memory_for_composition(&composition, value.request, inputs)
            .await
    });
    timeout(
        Duration::from_secs(5),
        blocked.entered.take().expect("entry observer"),
    )
    .await
    .expect("actual final witness fence")
    .expect("actual read thread");
    drop(ndu);
    blocked.release();
    let result = timeout(Duration::from_secs(3), preparation)
        .await
        .expect("bounded preparation completion")
        .expect("joined original worker");
    assert!(matches!(
        result,
        Err(AgentdIntelligenceProductError::CurrentUtility(
            AgentdNduOwnerErrorV1::Owner(NduOwnerError::InvalidContext("evaluation owner retired"))
        ))
    ));
    assert_eq!(
        files.snapshot(),
        before,
        "late owner retirement cannot append another tick"
    );
    files.close_probes();
    drop(neuron);
}
