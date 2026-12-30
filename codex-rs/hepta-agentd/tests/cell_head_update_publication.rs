//! The concrete numerical update port feeds the actual durable artifact owner.
//! Source permissions and owner keys are explicit test fixtures, not live users.

use codex_hepta_agentd::LoadedPublishedCellHeadV1;
use codex_hepta_agentd::PreparedCellHeadPublicationV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_neuron::CellHeadRidgeUpdatePortV1;
use codex_hepta_neuron::CellHeadUpdateBindingV1;
use codex_hepta_neuron::CellHeadUpdateSolverV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellUpdateBudgetV1;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::CellUpdatePortV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

#[allow(dead_code, reason = "shared publication fixture")]
#[path = "support/cell_head_publication_fixture.rs"]
mod cell_support;
#[allow(dead_code, reason = "shared durable owner fixture")]
#[path = "support/terminal_publication_owner.rs"]
mod support;
use cell_support::*;
use support::FixtureValue;
use support::PublicationFixture;

#[test]
fn concrete_update_payload_publishes_cold_loads_and_obeys_withdrawal() {
    let (source_head, declaration, statistics) = learning_inputs();
    let parameters = vec![
        id("fixture:left-row-with-bias"),
        id("fixture:right-row-with-bias"),
    ];
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    for parameter in &parameters {
        mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
        mask.extend_from_slice(parameter.as_str().as_bytes());
    }
    let scope = CellScopeV1 {
        agent_id: id("fixture:agent"),
        cell_id: source_head.cell_id().clone(),
        run_id: id("fixture:run"),
        principal_digest: digest("fixture:principal"),
    };
    let request_update = CellUpdateRequestV1 {
        proposal_id: id("fixture:update"),
        scope: scope.clone(),
        base_bundle_digest: digest("fixture:bundle"),
        source_frontier: digest("fixture:frontier"),
        dataset_digest: source().dataset_digest,
        dataset_bytes: 96,
        credit_profile_digest: digest("fixture:credit"),
        trainable_mask_digest: Digest32::of_bytes(&mask),
        trainable_parameters: parameters.clone(),
        from_generation: source_head.generation(),
        candidate_generation: Generation::new(8).fixture(),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: 96,
            maximum_steps: 1,
            maximum_elapsed_micros: 10_000_000,
            maximum_working_bytes: 2 * 1024 * 1024,
        },
    };
    let mut port = CellHeadRidgeUpdatePortV1::new(
        &source_head,
        &declaration,
        &statistics,
        CellHeadUpdateBindingV1 {
            scope,
            base_bundle_digest: request_update.base_bundle_digest,
            source_frontier: request_update.source_frontier,
            dataset_digest: request_update.dataset_digest,
            dataset_bytes: request_update.dataset_bytes,
            credit_profile_digest: request_update.credit_profile_digest,
            action_row_parameters: parameters,
        },
        CellHeadUpdateSolverV1 {
            lambda_q24: 1 << 24,
            maximum_delta_l2_q24: 8 * (1 << 24),
        },
    )
    .fixture();
    let receipt = match port.propose(&request_update).fixture() {
        CellUpdateOutcomeV1::Candidate(value) => value,
        CellUpdateOutcomeV1::NoUpdate => panic!("fixture must edit the numerical rows"),
    };
    let retained = port.retained_candidate(&receipt).expect("actual payload");
    let expected_head = retained.candidate().head().clone();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let missing_binding = request(&fixture, &owner, retained.candidate(), &[]);
    assert!(
        PreparedCellHeadPublicationV1::prepare_update(retained, &source(), missing_binding)
            .is_err()
    );
    let publish = request(
        &fixture,
        &owner,
        retained.candidate(),
        &[retained.binding_digest()],
    );
    let mut wrong_source = source();
    wrong_source.dataset_digest = digest("fixture:unrelated-dataset");
    assert!(
        PreparedCellHeadPublicationV1::prepare_update(retained, &wrong_source, publish.clone())
            .is_err()
    );
    assert_eq!(publish.payload.as_slice(), retained.payload());
    assert_eq!(
        publish.admission.validated_manifest.manifest.bytes_digest,
        receipt.candidate_artifact_digest
    );
    let manifest = publish.admission.validated_manifest.clone();
    let mut restart = fixture.config.clone();
    restart.required_current_head = Some(publish.signed_current_head.clone());
    let prepared =
        PreparedCellHeadPublicationV1::prepare_update(retained, &source(), publish).fixture();
    let ack = prepared.publish(&mut owner, 50).fixture();
    drop(port);
    drop(owner);
    let mut owner = LearningArtifactOwnerService::open(restart).fixture();
    assert_eq!(
        prepared.acknowledged_receipt(&owner).fixture(),
        Some(ack.clone())
    );
    let (snapshot, payload) = fixture.files_for_payload(
        &owner,
        &manifest.manifest.artifact_id,
        manifest.manifest.bytes_digest,
    );
    let mut loaded =
        LoadedPublishedCellHeadV1::load(&owner, snapshot, payload, manifest, &source(), 50)
            .fixture();
    let features = batch(&expected_head);
    assert_eq!(
        loaded.predict(&owner, &features, 50).fixture(),
        expected_head.evaluate(&features).fixture()
    );
    withdraw(&mut owner);
    assert!(loaded.predict(&owner, &features, 51).is_err());
    assert_eq!(prepared.acknowledged_receipt(&owner).fixture(), Some(ack));
}
