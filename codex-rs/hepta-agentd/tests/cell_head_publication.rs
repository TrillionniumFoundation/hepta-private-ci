//! Real durable owner with explicit fixture keys and synthetic learning rows.
//! No independent user, semantic authority or product activation is asserted.

use codex_hepta_agentd::CellHeadPublicationErrorV1;
use codex_hepta_agentd::CellHeadPublicationSourceV1;
use codex_hepta_agentd::LoadedPublishedCellHeadV1;
use codex_hepta_agentd::PreparedCellHeadPublicationV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;

#[allow(
    dead_code,
    reason = "shared fixture also supports trajectory publication"
)]
#[path = "support/cell_head_publication_fixture.rs"]
mod cell_support;
#[allow(
    dead_code,
    reason = "shared fixture also supports terminal-owner integration tests"
)]
#[path = "support/terminal_publication_owner.rs"]
mod support;
use cell_support::*;
use support::FixtureValue;
use support::PublicationFixture;

#[test]
fn ridge_cold_load_refuses_missing_multi_parent_bodies_after_real_owner_publication() {
    let candidate = candidate();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let original = request(&fixture, &owner, &candidate, &[]);
    let mut sidecar = original.admission.validated_manifest.manifest;
    let parents = vec![
        id("artifact:declared-parent-a"),
        id("artifact:declared-parent-b"),
    ];
    sidecar.predecessor_ids = parents.clone();
    let request = fixture.request_payload(&owner, sidecar, original.payload);
    let manifest = request.admission.validated_manifest.clone();
    let mut restart = fixture.config.clone();
    restart.required_current_head = Some(request.signed_current_head.clone());
    let prepared = PreparedCellHeadPublicationV1::prepare(&candidate, &source(), request).fixture();
    let ack = prepared.publish(&mut owner, /*now*/ 50).fixture();
    // New owner publications retain the full body. These declared parents have
    // no actual owner records/bodies and cannot become a V1 genesis projection.
    assert_eq!(manifest.manifest.predecessor_ids, parents);
    assert_eq!(
        owner
            .registry()
            .manifest(&manifest.manifest.artifact_id)
            .fixture()
            .predecessor_id,
        None
    );
    drop(owner);
    drop(candidate);
    let owner = LearningArtifactOwnerService::open(restart).fixture();
    let (snapshot, payload) = fixture.files_for_payload(
        &owner,
        &manifest.manifest.artifact_id,
        manifest.manifest.bytes_digest,
    );
    assert!(matches!(
        LoadedPublishedCellHeadV1::load(
            &owner,
            snapshot,
            payload,
            manifest,
            &source(),
            /*now*/ 50
        ),
        Err(CellHeadPublicationErrorV1::Owner(
            codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError::Dependency(
                codex_hepta_learning_artifacts::ArtifactDependencyErrorV2::MissingArtifact(_)
            )
        ))
    ));
    assert_eq!(prepared.acknowledged_receipt(&owner).fixture(), Some(ack));
    assert_eq!(owner.registry().records().len(), 1);
}

#[test]
fn cell_head_publication_retries_restart_and_predicts_from_pinned_files() {
    let candidate = candidate();
    let expected_head = candidate.head().clone();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let request = request(&fixture, &owner, &candidate, &[]);
    let manifest = request.admission.validated_manifest.clone();
    let mut restart = fixture.config.clone();
    restart.required_current_head = Some(request.signed_current_head.clone());
    let prepared = PreparedCellHeadPublicationV1::prepare(&candidate, &source(), request).fixture();
    let first = prepared.publish(&mut owner, 50).fixture();
    assert_eq!(prepared.publish(&mut owner, 50).fixture(), first);
    assert_eq!(owner.registry().records().len(), 1);
    drop(owner);
    drop(candidate);
    let owner = LearningArtifactOwnerService::open(restart).fixture();
    assert_eq!(prepared.acknowledged_receipt(&owner).fixture(), Some(first));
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
}

#[test]
fn cell_head_publication_rejects_manifest_source_and_lineage_substitution() {
    let candidate = candidate();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let request = request(&fixture, &owner, &candidate, &[]);
    let wrong_source = CellHeadPublicationSourceV1 {
        dataset_digest: digest("another-dataset"),
        ..source()
    };
    assert!(
        PreparedCellHeadPublicationV1::prepare(&candidate, &wrong_source, request.clone()).is_err()
    );
    let mut manifest = request.admission.validated_manifest.manifest.clone();
    manifest
        .lineage_digests
        .retain(|x| *x != candidate.declaration().semantic_owner_record_digest);
    let altered = fixture.request_payload(&owner, manifest, request.payload);
    assert!(PreparedCellHeadPublicationV1::prepare(&candidate, &source(), altered).is_err());
    assert!(owner.registry().records().is_empty());
}

#[test]
fn cell_head_publication_withdrawal_closes_prediction_but_preserves_ack() {
    let candidate = candidate();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let request = request(&fixture, &owner, &candidate, &[]);
    let manifest = request.admission.validated_manifest.clone();
    let prepared = PreparedCellHeadPublicationV1::prepare(&candidate, &source(), request).fixture();
    let ack = prepared.publish(&mut owner, 50).fixture();
    let (snapshot, payload) = fixture.files_for_payload(
        &owner,
        &manifest.manifest.artifact_id,
        manifest.manifest.bytes_digest,
    );
    let mut loaded =
        LoadedPublishedCellHeadV1::load(&owner, snapshot, payload, manifest.clone(), &source(), 50)
            .fixture();
    withdraw(&mut owner);
    let features = batch(candidate.head());
    assert!(loaded.predict(&owner, &features, 51).is_err());
    assert!(matches!(
        loaded.predict(&owner, &features, 52),
        Err(CellHeadPublicationErrorV1::Pin(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    assert_eq!(prepared.acknowledged_receipt(&owner).fixture(), Some(ack));
    let (snapshot, payload) = fixture.files_for_payload(
        &owner,
        &manifest.manifest.artifact_id,
        manifest.manifest.bytes_digest,
    );
    assert!(
        LoadedPublishedCellHeadV1::load(&owner, snapshot, payload, manifest, &source(), 52)
            .is_err()
    );
}

#[test]
fn cell_head_publication_expiry_and_payload_corruption_fail_closed() {
    let candidate = candidate();
    let fixture = PublicationFixture::new(id("fixture:producer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture();
    let request = request(&fixture, &owner, &candidate, &[]);
    let manifest = request.admission.validated_manifest.clone();
    let bytes = request.payload.clone();
    PreparedCellHeadPublicationV1::prepare(&candidate, &source(), request)
        .fixture()
        .publish(&mut owner, 50)
        .fixture();
    let (snapshot, payload) = fixture.files_for_payload(
        &owner,
        &manifest.manifest.artifact_id,
        manifest.manifest.bytes_digest,
    );
    let mut loaded =
        LoadedPublishedCellHeadV1::load(&owner, snapshot, payload, manifest.clone(), &source(), 50)
            .fixture();
    let features = batch(candidate.head());
    assert!(loaded.predict(&owner, &features, 501).is_err());
    assert!(matches!(
        loaded.predict(&owner, &features, 502),
        Err(CellHeadPublicationErrorV1::Pin(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    let altered = fixture.directory.path().join("corrupted-payload");
    let mut corrupted = bytes;
    corrupted[0] ^= 1;
    std::fs::write(&altered, corrupted).fixture();
    let (snapshot, _) = fixture.files_for_payload(
        &owner,
        &manifest.manifest.artifact_id,
        manifest.manifest.bytes_digest,
    );
    assert!(
        LoadedPublishedCellHeadV1::load(
            &owner,
            snapshot,
            std::fs::File::open(altered).fixture(),
            manifest,
            &source(),
            50
        )
        .is_err()
    );
}

#[path = "support/cell_head_ridge_dependency_tests.rs"]
mod dependency;

#[path = "support/cell_head_snapshot_reuse_tests.rs"]
mod snapshot_reuse;
