//! Actual ridge payloads through the original owner and typed V2 consumer.
//! Two parent records sharing bytes are not independent contribution evidence.
use super::*;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_neuron::AnchoredHeadPriorV1;
use codex_hepta_neuron::CellHeadRidgeCandidateV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_neuron::propose_cell_head_ridge_v1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use support::PublicationAttempt;

const Q: i64 = 1 << 24;

fn next_candidate(parent: &CellHeadRidgeCandidateV1) -> CellHeadRidgeCandidateV1 {
    let head = parent.head();
    let mut declaration = parent.declaration().clone();
    declaration.source_head_digest = head.head_digest();
    declaration.semantic_owner_record_digest = digest("fixture:next-semantic-record");
    declaration.contract.generation = head.generation();
    declaration.contract.prior_digest =
        AnchoredHeadPriorV1::from_cell_head(head, declaration.contract.action_ids.clone(), Q)
            .fixture()
            .digest();
    let statistics = HeadStatisticsV1::from_rows(
        declaration.contract.clone(),
        &[HeadTrainingRowV1 {
            sample_id: digest("fixture:next-training-row"),
            features_q24: vec![Q / 2],
            targets_q24: vec![Q / 4, Q / 3],
        }],
    )
    .fixture();
    propose_cell_head_ridge_v1(head, &declaration, &statistics, Q, 8 * Q as u64).fixture()
}

fn publish(
    fixture: &PublicationFixture,
    owner: &mut LearningArtifactOwnerService,
    value: &CellHeadRidgeCandidateV1,
    artifact: &str,
    parents: Vec<StableId>,
) -> LearningArtifactPublishRequestV1 {
    let original = request(fixture, owner, value, &[]);
    let mut manifest = original.admission.validated_manifest.manifest;
    manifest.artifact_id = id(artifact);
    manifest.predecessor_ids = parents;
    let next = owner.registry().records().len() as u64 + 1;
    let request = fixture.request_payload_at(
        owner,
        manifest,
        original.payload,
        PublicationAttempt {
            operation_id: id(&format!("publish:{artifact}")),
            registry_generation: Generation::new(next).fixture(),
            now: 50,
        },
    );
    PreparedCellHeadPublicationV1::prepare(value, &source(), request.clone())
        .fixture()
        .publish(owner, /*now*/ 50)
        .fixture();
    request
}

#[test]
fn ridge_full_two_parent_body_cold_loads_and_predicts_under_current_owner() {
    let parent = candidate();
    let child = next_candidate(&parent);
    assert_eq!(
        (
            parent.head().generation().get(),
            child.head().generation().get()
        ),
        (8, 9)
    );
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    publish(
        &fixture,
        &mut owner,
        &parent,
        "artifact:ridge-parent-a",
        vec![],
    );
    publish(
        &fixture,
        &mut owner,
        &parent,
        "artifact:ridge-parent-b",
        vec![],
    );
    let request = publish(
        &fixture,
        &mut owner,
        &child,
        "artifact:ridge-child",
        vec![id("artifact:ridge-parent-a"), id("artifact:ridge-parent-b")],
    );
    let manifest = request.admission.validated_manifest.clone();
    let mut config = fixture.config.clone();
    config.required_current_head = Some(request.signed_current_head);
    drop(owner);
    let owner = LearningArtifactOwnerService::open(config).fixture();
    let current = owner
        .current_artifact_view_v2(&manifest.manifest.artifact_id, /*now*/ 50)
        .fixture();
    assert_eq!(current.node_count(), 3);
    let (snapshot, payload) = fixture.files_for_payload(
        &owner,
        &manifest.manifest.artifact_id,
        manifest.manifest.bytes_digest,
    );
    let mut loaded = LoadedPublishedCellHeadV1::load(
        &owner,
        snapshot,
        payload,
        manifest,
        &source(),
        /*now*/ 50,
    )
    .fixture();
    let features = batch(child.head());
    assert_eq!(
        loaded.predict(&owner, &features, /*now*/ 50).fixture(),
        child.head().evaluate(&features).fixture()
    );
}
